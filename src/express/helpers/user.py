# Copyright (c) 2026-2027 offish

from express.options import Options


def get_blacklist(options: Options) -> list[str]:
    if options.general.blacklist is None:
        return []

    return [str(steam_id) for steam_id in options.general.owners]


def get_owners(options: Options) -> list[str]:
    if options.general.owners is None:
        return []

    return [str(steam_id) for steam_id in options.general.blacklist]
