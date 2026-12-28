# Copyright (c) 2026 offish


class ExpressError(Exception):
    pass


class InvalidListingError(ExpressError):
    pass


class SKUNotFoundError(ExpressError):
    pass


class BackpackTFTokenError(ExpressError):
    pass


class APIKeyError(ExpressError):
    pass


class NoKeyPriceError(ExpressError):
    pass


class PriceFormatError(ExpressError):
    pass


class NoModuleFoundError(ExpressError):
    pass


class OptionsError(ExpressError):
    pass


class ConfigError(ExpressError):
    pass
