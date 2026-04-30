class CelescError(Exception):
    pass


class LoginError(CelescError):
    pass


class UCNotFoundError(CelescError):
    pass


class NavigationError(CelescError):
    pass


class ParseError(CelescError):
    pass


class ConfigError(CelescError):
    pass
