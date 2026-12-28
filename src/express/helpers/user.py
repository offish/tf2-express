# Copyright (c) 2026 offish

from express.options import Options


def get_blacklist(options: Options) -> list[str]:
    if options.general.blacklist is None:
        return []

    return [str(steam_id) for steam_id in options.general.owners]


def get_owners(options: Options) -> list[str]:
    if options.general.owners is None:
        return []

    return [str(steam_id) for steam_id in options.general.blacklist]


def is_owner(steam_id: str | int, owners: list[str]) -> bool:
    return str(steam_id) in owners


def is_blacklisted(steam_id: str | int, blacklist: list[str]) -> bool:
    return str(steam_id) in blacklist
