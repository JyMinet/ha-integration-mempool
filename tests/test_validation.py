"""Reject unsafe configuration and malformed API data before entity evaluation."""

import pytest

from custom_components.mempool.validation import (
    HttpNotAllowed,
    InvalidData,
    InvalidUrl,
    normalize_url,
    number,
    validate_backend,
    validate_block,
    validate_fees,
    validate_hashrate,
    validate_prices,
    validate_rewards,
    validate_tip_hash,
)

from .conftest import FEES


@pytest.mark.parametrize(
    "value",
    [
        "http://[",
        "ftp://example.com",
        "https://user:dummy-secret@example.com",
        "https://example.com?token=secret",
        "https://example.com#fragment",
        "https://example.com:99999",
        "https://",
        "https://example.com\n",
    ],
)
def test_invalid_urls(value):
    with pytest.raises(InvalidUrl) as error:
        normalize_url(value)
    assert "secret" not in str(error.value)
    assert error.value.__suppress_context__


def test_canonical_urls_and_http_consent():
    assert normalize_url(" HTTPS://EXAMPLE.COM:443/bitcoin/ ") == "https://example.com/bitcoin"
    assert normalize_url("https://example.com/a%2Fb") == "https://example.com/a%2Fb"
    with pytest.raises(HttpNotAllowed):
        normalize_url("http://example.com")
    assert normalize_url("http://example.com:8080/", allow_http=True) == "http://example.com:8080"


@pytest.mark.parametrize("value", [True, float("nan"), float("inf"), -1, "3", 10**400])
def test_bad_numbers(value):
    with pytest.raises(InvalidData):
        number(value)


def test_schema_and_whitelisting():
    for value in ([], {}, {"version": ""}):
        with pytest.raises(InvalidData):
            validate_backend(value)
    assert validate_backend({"version": "3.2.1", "secret": "ignored"}) == {"version": "3.2.1"}
    assert validate_fees(FEES) == FEES
    with pytest.raises(InvalidData):
        validate_fees({**FEES, "fastestFee": -1})
    with pytest.raises(InvalidData):
        validate_rewards({"totalReward": "bad", "totalFee": "1", "totalTx": 1})
    assert validate_rewards({"totalReward": "5", "totalFee": "1", "totalTx": 2})["totalReward"] == 5
    with pytest.raises(InvalidData):
        validate_hashrate({"currentHashrate": 0, "currentDifficulty": 0})
    assert validate_prices(
        {"USD": 90000, "EUR": 85000, "EXTRA": {"bad": 1}, "AUD": float("nan")}
    ) == {"USD": 90000, "EUR": 85000}
    assert validate_block({"height": 900000, "extras": {"pool": {"name": "x" * 256}}}) == {
        "height": 900000
    }


@pytest.mark.parametrize("value", ["../prices", "a" * 63, "a" * 65, [], "https://example.com"])
def test_block_hash_cannot_be_a_path(value):
    with pytest.raises(InvalidData):
        validate_tip_hash(value)
