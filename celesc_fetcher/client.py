import logging
import time
from typing import Dict, List, Optional, Union

import undetected_chromedriver as uc
from selenium.common.exceptions import (
    StaleElementReferenceException,
    TimeoutException,
)
from selenium.webdriver.common.keys import Keys
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.support.ui import WebDriverWait

from pathlib import Path

from . import selectors as S
from .config import CelescConfig, CredentialEntry, load_config, save_config
from .exceptions import (
    LoginError,
    NavigationError,
    UCNotFoundError,
)
from .models import UC, Bill
from .parsers import parse_bill_table, parse_uc_cards

logger = logging.getLogger(__name__)


class CelescFetcher:
    def __init__(
        self,
        headless: bool = True,
        timeout: int = 30,
        chrome_version: int = 147,
    ):
        self.headless = headless
        self.timeout = timeout
        self.chrome_version = chrome_version
        self.driver: Optional[uc.Chrome] = None
        self.wait: Optional[WebDriverWait] = None
        self._config: Optional[CelescConfig] = None
        self._config_path: Optional[Path] = None

    # ---------- lifecycle ----------

    def __enter__(self) -> "CelescFetcher":
        self.start()
        return self

    def __exit__(self, exc_type, exc, tb) -> None:
        self.quit()

    def start(self) -> None:
        if self.driver is not None:
            return
        opts = uc.ChromeOptions()
        if self.headless:
            opts.add_argument("--headless=new")
        opts.add_argument("--window-size=1366,900")
        opts.add_argument("--lang=pt-BR")
        opts.add_argument("--no-sandbox")
        opts.add_argument("--disable-dev-shm-usage")
        self.driver = uc.Chrome(options=opts, version_main=self.chrome_version)
        self.wait = WebDriverWait(self.driver, self.timeout)

    def quit(self) -> None:
        if self.driver is not None:
            try:
                self.driver.quit()
            except Exception:
                pass
            self.driver = None
            self.wait = None

    def _require_started(self) -> None:
        if self.driver is None or self.wait is None:
            raise RuntimeError("CelescFetcher.start() must be called before use")

    # ---------- flow ----------

    def login(self, username: str, password: str) -> None:
        self._require_started()
        assert self.driver is not None and self.wait is not None
        # Start at the public home page so the SPA establishes its cookies/session,
        # then click "Minha Celesc" which routes us to the login page.
        self.driver.get(S.PUBLIC_HOME_URL)
        try:
            btn = WebDriverWait(self.driver, self.timeout).until(
                EC.element_to_be_clickable(S.MINHA_CELESC_BTN)
            )
            try:
                btn.click()
            except Exception:
                self.driver.execute_script("arguments[0].click();", btn)
        except TimeoutException:
            # Fallback: navigate directly to the login URL
            self.driver.get(S.LOGIN_URL)

        # Some sessions show a "Já tenho o novo cadastro" link before the login form.
        # Click it if it appears within a short window; otherwise proceed.
        try:
            link = WebDriverWait(self.driver, 5).until(
                EC.element_to_be_clickable(S.VERIFIED_USER_LINK)
            )
            try:
                link.click()
            except Exception:
                self.driver.execute_script("arguments[0].click();", link)
            time.sleep(1.5)
        except TimeoutException:
            pass

        try:
            email = self.wait.until(EC.visibility_of_element_located(S.EMAIL_INPUT))
            pwd = self.wait.until(EC.visibility_of_element_located(S.PASSWORD_INPUT))
        except TimeoutException as e:
            raise LoginError(f"Login form did not load: {e}") from e

        email.clear()
        email.send_keys(username)
        pwd.clear()
        pwd.send_keys(password)

        time.sleep(1.0)

        try:
            btn = self.wait.until(EC.element_to_be_clickable(S.LOGIN_SUBMIT))
        except TimeoutException as e:
            raise LoginError(f"Login submit button not clickable: {e}") from e
        btn.click()

        try:
            WebDriverWait(self.driver, self.timeout).until(
                lambda d: "/autenticacao/login" not in d.current_url
            )
        except TimeoutException as e:
            try:
                url = self.driver.current_url
                title = self.driver.title
                # save what we see for inspection
                Path = __import__("pathlib").Path
                Path("/tmp/celesc_login_debug.html").write_text(
                    self.driver.page_source, encoding="utf-8"
                )
                self.driver.save_screenshot("/tmp/celesc_login_debug.png")
                logger.error(
                    "Login did not redirect. url=%s title=%r — saved /tmp/celesc_login_debug.{html,png}",
                    url,
                    title,
                )
            except Exception:
                pass
            raise LoginError(
                "Login did not redirect away from login page (bad credentials or captcha)"
            ) from e

    def list_ucs(self) -> List[UC]:
        self._require_started()
        assert self.driver is not None and self.wait is not None
        if "/contrato/selecao" not in self.driver.current_url:
            self.driver.get(S.UC_SELECTION_URL)
        try:
            self.wait.until(EC.presence_of_all_elements_located(S.UC_CARDS))
        except TimeoutException as e:
            raise NavigationError(f"UC selection cards did not appear: {e}") from e
        return parse_uc_cards(self.driver.page_source)

    def select_uc(self, uc_number: int) -> None:
        self._require_started()
        assert self.driver is not None and self.wait is not None

        ucs = self.list_ucs()
        if not any(u.uc_number == uc_number for u in ucs):
            raise UCNotFoundError(
                f"UC {uc_number} not found. Available: {[u.uc_number for u in ucs]}"
            )

        cards = self.driver.find_elements(*S.UC_CARDS)
        target = None
        for card in cards:
            try:
                texts = card.find_elements(*S.UC_CARD_TEXT)
                if len(texts) < 2:
                    continue
                uc_text = texts[1].text.strip()
                digits = "".join(ch for ch in uc_text if ch.isdigit())
                if digits and int(digits) == uc_number:
                    target = card
                    break
            except StaleElementReferenceException:
                continue

        if target is None:
            raise UCNotFoundError(f"UC {uc_number} card disappeared during selection")

        try:
            btn = target.find_element(*S.UC_SELECT_BTN)
        except Exception as e:
            raise NavigationError(f"selection_trigger button not found on UC card: {e}") from e

        try:
            btn.click()
        except Exception:
            self.driver.execute_script("arguments[0].click();", btn)

        try:
            WebDriverWait(self.driver, self.timeout).until(
                lambda d: "/contrato/selecao" not in d.current_url
            )
        except TimeoutException as e:
            raise NavigationError(
                f"Selecting UC {uc_number} did not navigate away from /contrato/selecao"
            ) from e

        # An optional "Agora não" interstitial sometimes appears after UC selection.
        # Dismiss it if present so the flow can continue.
        self._dismiss_agora_nao()

    def _dismiss_agora_nao(self) -> None:
        assert self.driver is not None
        try:
            link = WebDriverWait(self.driver, 5).until(
                EC.element_to_be_clickable(S.AGORA_NAO_LINK)
            )
            try:
                link.click()
            except Exception:
                self.driver.execute_script("arguments[0].click();", link)
            time.sleep(1.0)
        except TimeoutException:
            return

    def get_bills(self, uc: Optional[int] = None) -> List[Bill]:
        if self._config is not None and uc is not None:
            return self._get_bills_via_config(uc)
        return self._fetch_bills_for(uc)

    def _fetch_bills_for(self, uc: Optional[int] = None) -> List[Bill]:
        self._require_started()
        assert self.driver is not None and self.wait is not None

        if uc is not None:
            if "/contrato/selecao" in self.driver.current_url or (
                "/fatura/" not in self.driver.current_url
                and "/pagina-inicial/" not in self.driver.current_url
            ):
                self.select_uc(uc)

        if "/fatura/historico" not in self.driver.current_url:
            if "/pagina-inicial/" not in self.driver.current_url:
                self.driver.get(S.HOME_URL)
            self._dismiss_agora_nao()
            try:
                btn = self.wait.until(EC.element_to_be_clickable(S.HISTORICO_BTN))
                try:
                    btn.click()
                except Exception:
                    self.driver.execute_script("arguments[0].click();", btn)
            except TimeoutException:
                # fallback: navigate directly
                self.driver.get(S.BILL_HISTORY_URL)

            try:
                WebDriverWait(self.driver, self.timeout).until(
                    lambda d: "/fatura/historico" in d.current_url
                )
            except TimeoutException as e:
                try:
                    url = self.driver.current_url
                    from pathlib import Path as _P
                    _P("/tmp/celesc_history_debug.html").write_text(
                        self.driver.page_source, encoding="utf-8"
                    )
                    self.driver.save_screenshot("/tmp/celesc_history_debug.png")
                    logger.error(
                        "Did not reach /fatura/historico. url=%s — saved /tmp/celesc_history_debug.{html,png}",
                        url,
                    )
                except Exception:
                    pass
                raise NavigationError(f"Did not reach bill history page: {e}") from e

        try:
            self.wait.until(EC.presence_of_element_located(S.BILL_ROW))
        except TimeoutException as e:
            raise NavigationError(f"Bill table rows did not appear: {e}") from e

        # small settle for Angular to render all rows
        time.sleep(0.5)
        return parse_bill_table(self.driver.page_source)

    def fetch_all(self, username: str, password: str) -> Dict[int, List[Bill]]:
        self.login(username, password)
        ucs = self.list_ucs()
        out: Dict[int, List[Bill]] = {}
        for u in ucs:
            self.driver.get(S.UC_SELECTION_URL)  # type: ignore[union-attr]
            self.select_uc(u.uc_number)
            out[u.uc_number] = self._fetch_bills_for()
        return out

    # ---------- config-driven mode ----------

    @classmethod
    def from_config(
        cls,
        config_path: Union[str, Path] = "celesc_config.yaml",
        **overrides,
    ) -> "CelescFetcher":
        cfg = load_config(config_path)
        kwargs: Dict[str, object] = {
            "headless": True,
            "timeout": 30,
            "chrome_version": 147,
        }
        if cfg.defaults:
            kwargs.update({k: v for k, v in cfg.defaults.items() if k in kwargs})
        kwargs.update(overrides)
        inst = cls(**kwargs)  # type: ignore[arg-type]
        inst._config = cfg
        inst._config_path = Path(config_path)
        return inst

    def list_known_ucs(self) -> Dict[str, List[int]]:
        if self._config is None:
            raise RuntimeError("list_known_ucs() requires a config-mode instance (use from_config)")
        return {c.label: list(c.ucs) for c in self._config.credentials}

    def refresh_credential(self, name_or_username: str) -> List[int]:
        if self._config is None or self._config_path is None:
            raise RuntimeError(
                "refresh_credential() requires a config-mode instance (use from_config)"
            )
        cred = self._find_credential(name_or_username)
        if cred is None:
            raise ValueError(f"credential not found: {name_or_username!r}")
        discovered = self._discover_ucs(cred)
        cred.ucs = discovered
        save_config(self._config, self._config_path)
        return list(discovered)

    def _find_credential(self, name_or_username: str) -> Optional[CredentialEntry]:
        if self._config is None:
            return None
        for c in self._config.credentials:
            if c.name == name_or_username or c.username == name_or_username:
                return c
        return None

    def _discover_ucs(self, cred: CredentialEntry) -> List[int]:
        """Open a fresh driver, log in with `cred`, list UCs, quit. Returns UC numbers."""
        was_running = self.driver is not None
        if was_running:
            self.quit()
        try:
            self.start()
            self.login(cred.username, cred.password)
            ucs = [u.uc_number for u in self.list_ucs()]
            return ucs
        finally:
            self.quit()

    def _get_bills_via_config(self, uc: int) -> List[Bill]:
        assert self._config is not None and self._config_path is not None

        # 1. Match step: any credential whose stored ucs contains the requested uc.
        match = next((c for c in self._config.credentials if uc in c.ucs), None)
        if match is not None:
            logger.info("UC %s matches credential %s; fetching directly", uc, match.label)
            if self.driver is not None:
                self.quit()
            self.start()
            try:
                self.login(match.username, match.password)
                return self._fetch_bills_for(uc)
            finally:
                self.quit()

        # 2. Discovery step: try unpopulated credentials in order.
        unpopulated = [c for c in self._config.credentials if not c.is_populated]
        if not unpopulated:
            raise UCNotFoundError(
                f"UC {uc} not found in any populated credential and no unpopulated "
                f"credentials remain to probe ({len(self._config.credentials)} total)"
            )

        for cred in unpopulated:
            logger.info("Probing credential %s for UC %s", cred.label, uc)
            if self.driver is not None:
                self.quit()
            self.start()
            try:
                self.login(cred.username, cred.password)
                discovered = [u.uc_number for u in self.list_ucs()]
                cred.ucs = discovered
                save_config(self._config, self._config_path)

                if uc in discovered:
                    return self._fetch_bills_for(uc)
            except Exception:
                self.quit()
                raise
            else:
                self.quit()

        raise UCNotFoundError(
            f"UC {uc} not found in any credential ({len(self._config.credentials)} tried)"
        )
