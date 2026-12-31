"""Validate configuration and retain only bounded, useful API fields."""

from __future__ import annotations

import math
import re
from typing import Any

from yarl import URL

MAX_SATOSHIS = 2_100_000_000_000_000
CURRENCIES = frozenset(
    "USD EUR GBP CAD CHF AUD JPY CNY RUB SEK NOK DKK NZD KRW INR BRL MXN "
    "ZAR HKD SGD TRY PLN CZK HUF RON BGN ILS AED ARS CLP COP IDR ISK "
    "MYR PHP SAR THB TWD UAH VND".split()
)


class InvalidData(ValueError):
    """The server returned an invalid response."""


class InvalidUrl(ValueError):
    """The configured URL is invalid."""


class HttpNotAllowed(InvalidUrl):
    """HTTP requires an explicit opt-in."""


def normalize_url(value: str, *, allow_http: bool = False) -> str:
    """Return a canonical base URL without credentials or parameters."""
    try:
        if not isinstance(value, str) or any(ord(char) < 32 for char in value):
            raise InvalidUrl
        url = URL(value.strip())
        if (
            url.scheme not in {"http", "https"}
            or not url.host
            or url.user is not None
            or url.password is not None
            or url.query_string
            or url.fragment
            or "\\" in value
            or url.port is None
            or not 1 <= url.port <= 65535
        ):
            raise InvalidUrl
        if url.scheme == "http" and not allow_http:
            raise HttpNotAllowed
        return str(url.with_path(url.raw_path.rstrip("/"), encoded=True)).rstrip("/")
    except HttpNotAllowed:
        raise HttpNotAllowed("HTTP must be explicitly enabled") from None
    except (ValueError, TypeError, UnicodeError):
        raise InvalidUrl("Invalid instance URL") from None


def mapping(value: Any) -> dict[str, Any]:
    """Require a JSON object."""
    if not isinstance(value, dict):
        raise InvalidData("Expected a JSON object")
    return value


def number(value: Any, *, minimum: float = 0, maximum: float = 1e30) -> float | int:
    """Require finite bounded JSON numbers, excluding booleans."""
    if isinstance(value, bool) or not isinstance(value, (float, int)):
        raise InvalidData("Expected a number")
    if not minimum <= value <= maximum or not math.isfinite(value):
        raise InvalidData("Number outside the accepted range")
    return value


def integer(value: Any, *, maximum: int = MAX_SATOSHIS) -> int:
    """Accept nonnegative integers, including API decimal integer strings."""
    if isinstance(value, str):
        if not re.fullmatch(r"[0-9]{1,16}", value):
            raise InvalidData("Expected an integer")
        value = int(value)
    checked = number(value, maximum=maximum)
    if int(checked) != checked:
        raise InvalidData("Expected an integer")
    return int(checked)


def text(value: Any, *, limit: int = 128) -> str:
    """Require short text suitable for entity states and attributes."""
    if (
        not isinstance(value, str)
        or not value.strip()
        or len(value) > limit
        or any(ord(char) < 32 or ord(char) == 127 for char in value)
    ):
        raise InvalidData("Expected short text")
    return value.strip()


def validate_backend(value: Any) -> dict[str, str]:
    """Check Mempool's backend-info response."""
    return {"version": text(mapping(value).get("version"), limit=64)}


def validate_fees(value: Any) -> dict[str, float | int]:
    """Validate the five fee estimates."""
    data = mapping(value)
    return {
        key: number(data.get(key), maximum=1e9)
        for key in (
            "fastestFee",
            "halfHourFee",
            "hourFee",
            "economyFee",
            "minimumFee",
        )
    }


def validate_mempool(value: Any) -> dict[str, int]:
    """Retain current mempool size and transaction count."""
    data = mapping(value)
    return {key: integer(data.get(key)) for key in ("count", "vsize")}


def validate_tip_hash(value: Any) -> str:
    """Require an exact hexadecimal identifier before building a request path."""
    if not isinstance(value, str) or not re.fullmatch(r"[a-fA-F0-9]{64}\s?", value):
        raise InvalidData("Invalid block hash")
    return value.strip().lower()


def validate_block(value: Any) -> dict[str, Any]:
    """Retain height and optional, bounded mining pool information."""
    data = mapping(value)
    result: dict[str, Any] = {"height": integer(data.get("height"), maximum=100_000_000)}
    extras = data.get("extras")
    pool = extras.get("pool") if isinstance(extras, dict) else None
    if isinstance(pool, dict):
        try:
            clean: dict[str, Any] = {"name": text(pool.get("name"))}
        except InvalidData:
            return result
        if isinstance(pool.get("slug"), str):
            try:
                clean["slug"] = text(pool["slug"], limit=64)
            except InvalidData:
                pass
        if isinstance(pool.get("minerNames"), list):
            names = []
            for name in pool["minerNames"][:32]:
                try:
                    names.append(text(name))
                except InvalidData:
                    pass
            clean["minerNames"] = names
        result["extras"] = {"pool": clean}
    return result


def validate_difficulty(value: Any) -> dict[str, float | int]:
    """Validate difficulty estimates and remaining blocks."""
    data = mapping(value)
    return {
        "progressPercent": number(data.get("progressPercent"), maximum=100),
        "difficultyChange": number(data.get("difficultyChange"), minimum=-100, maximum=1e9),
        "remainingBlocks": integer(data.get("remainingBlocks"), maximum=2016),
    }


def validate_hashrate(value: Any) -> dict[str, float | int]:
    """Retain current figures rather than entire historical time series."""
    data = mapping(value)
    return {
        key: number(data.get(key), minimum=1, maximum=1e30)
        for key in ("currentHashrate", "currentDifficulty")
    }


def validate_rewards(value: Any) -> dict[str, int]:
    """Normalize integer strings before sensor evaluation."""
    data = mapping(value)
    return {key: integer(data.get(key)) for key in ("totalReward", "totalFee", "totalTx")}


def validate_prices(value: Any) -> dict[str, float | int]:
    """Retain a fixed set of fiat currencies with positive, finite prices."""
    data = mapping(value)
    result = {"USD": number(data.get("USD"), minimum=0.00000001, maximum=1e18)}
    for key in sorted(CURRENCIES - {"USD"}):
        if key in data:
            try:
                result[key] = number(data[key], minimum=0.00000001, maximum=1e18)
            except InvalidData:
                pass
    return result
