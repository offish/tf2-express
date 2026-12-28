# Copyright (c) 2026 offish

from express.types import Intent


def swap_intent(intent: Intent) -> Intent:
    return "buy" if intent.lower() == "sell" else "sell"
