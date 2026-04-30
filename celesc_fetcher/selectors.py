from selenium.webdriver.common.by import By

PUBLIC_HOME_URL = "https://conecte.celesc.com.br/pagina-inicial/area-publica"
LOGIN_URL = "https://conecte.celesc.com.br/autenticacao/login"

MINHA_CELESC_BTN = (By.CSS_SELECTOR, "ui-celesc-button#loginButton")
UC_SELECTION_URL = "https://conecte.celesc.com.br/contrato/selecao"
HOME_URL = "https://conecte.celesc.com.br/pagina-inicial/area-privada"
BILL_HISTORY_URL = "https://conecte.celesc.com.br/fatura/historico"

VERIFIED_USER_LINK = (
    By.CSS_SELECTOR,
    "ui-celesc-link.verified-user-link, ui-celesc-link[label=\"Já tenho o novo cadastro\"]",
)

EMAIL_INPUT = (By.CSS_SELECTOR, "input[type='email']")
PASSWORD_INPUT = (By.CSS_SELECTOR, "input[type='password']")
LOGIN_SUBMIT = (By.CSS_SELECTOR, "ui-celesc-button.submit")

UC_CARDS = (By.CSS_SELECTOR, "ui-celesc-edit-item-card")
UC_CARD_TEXT = (By.CSS_SELECTOR, "ui-celesc-body-text")
UC_SELECT_BTN = (By.CSS_SELECTOR, "ui-celesc-button.selection-trigger")

AGORA_NAO_LINK = (
    By.XPATH,
    "//ui-celesc-link[.//span[normalize-space()='Agora não']] | "
    "//ui-celesc-link//span[normalize-space()='Agora não']",
)

HISTORICO_BTN = (
    By.XPATH,
    "//ui-celesc-button[@label='Histórico de contas']//button",
)

BILL_TABLE = (By.CSS_SELECTOR, "celesc-bill-mode-table")
BILL_ROW = (By.CSS_SELECTOR, "celesc-bill-mode-table ui-celesc-table-row")
