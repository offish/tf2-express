# Copyright (c) 2026-2027 offish

import json
from pathlib import Path
from typing import Any

from steampie import get_mafile_data

from express.exceptions import ConfigError
from express.logger import get_logger
from express.types import ExpressConfig
from express.utils import PROJECT_DIRECTORY

logger = get_logger()


def read_json_file(filename: str | Path) -> Any:
    path = Path(filename)
    content = path.read_text()
    return json.loads(content)


def get_and_read_json_file(file_name: str, must_exist: bool = False) -> dict | None:
    path = PROJECT_DIRECTORY / file_name

    if not path.exists() and not must_exist:
        logger.info("%s does not exist, using default...", file_name)
        return None

    if not path.exists() and must_exist:
        msg = f"No {file_name=} found at path: {path}"
        raise FileNotFoundError(msg)

    return read_json_file(path)


def get_mafile() -> Path | None:
    for file in PROJECT_DIRECTORY.iterdir():
        if file.suffix == ".maFile":
            logger.debug("Found maFile: %s", file.name)
            return file

    return None


def raise_invalid_config(config: dict) -> None:
    msgs = [key for key in ("username", "identity_secret", "shared_secret") if not config[key]]

    if len(msgs) > 0:
        msg = "and".join(msgs) + "is not set in config!"
        raise ConfigError(msg)


def get_config() -> ExpressConfig:
    config = get_and_read_json_file("config.json", must_exist=True)
    password = config.get("password")

    if not password:
        msg = "Password is not set in config!"
        raise ConfigError(msg)

    username = config.get("username")
    identity_secret = config.get("identity_secret")
    shared_secret = config.get("shared_secret")
    passphrase = config.get("passphrase")
    mafile = get_mafile()

    if mafile is None:
        logger.info("Using config for authentication")
    else:
        logger.info("Using maFile for authentication")
        config = get_mafile_data(mafile, passphrase)
        username = config["username"]
        identity_secret = config["identity_secret"]
        shared_secret = config["shared_secret"]

    raise_invalid_config(config)

    return {
        "username": username,
        "password": password,
        "identity_secret": identity_secret,
        "shared_secret": shared_secret,
    }
