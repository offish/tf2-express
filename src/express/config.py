# Copyright (c) 2026 offish

import json
from pathlib import Path
from typing import Any

from steampie import get_mafile_data

from express.exceptions import ConfigError
from express.logger import get_logger
from express.types import ExpressConfig

logger = get_logger()


def read_json_file(filename: str | Path) -> Any:
    path = Path(filename)
    content = path.read_text()
    return json.loads(content)


def get_and_read_json_file(file_name: str, must_exist: bool = False) -> dict | None:
    path = Path(__file__).parent.parent / file_name

    if not path.exists() and not must_exist:
        logger.info("%s does not exist, using default...", file_name)
        return None

    if not path.exists() and must_exist:
        msg = f"No {file_name=} found at path: {path}"
        raise FileNotFoundError(msg)

    return read_json_file(path)


def get_mafile() -> Path | None:
    path = Path(__file__).parent.parent

    for file in path.iterdir():
        if file.suffix == ".maFile":
            logger.debug("Found maFile: %s", file.name)
            return file

    return None


def get_config() -> ExpressConfig:
    config = get_and_read_json_file("config.json", must_exist=True)

    if not config.get("password"):
        msg = "Password is not set in config!"
        raise ConfigError(msg)

    username = config.get("username")
    identity_secret = config.get("identity_secret")
    shared_secret = config.get("shared_secret")
    passkey = config.get("passkey")
    mafile = get_mafile()

    if mafile is None:
        logger.info("Using config for authentication")
    else:
        logger.info("Using maFile for authentication")
        data = get_mafile_data(mafile, passkey)
        username = data["username"]
        identity_secret = data["identity_secret"]
        shared_secret = data["shared_secret"]

    assert username, "username is missing"
    assert identity_secret, "identity_secret is missing"
    assert shared_secret, "shared_secret is missing"

    return {
        "username": username,
        "password": config["password"],
        "identity_secret": identity_secret,
        "shared_secret": shared_secret,
    }
