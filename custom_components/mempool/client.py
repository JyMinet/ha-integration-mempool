"""Create clients sharing an instance's rate limit across Home Assistant reloads."""

from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from yarl import URL

from .api import MempoolApiClient, RateLimitState
from .const import DOMAIN
from .validation import normalize_url


@callback
def get_client(hass: HomeAssistant, base_url: str, *, allow_http: bool = False) -> MempoolApiClient:
    """Return a client without discarding a server-requested quiet period."""
    normalized = normalize_url(base_url, allow_http=allow_http)
    states = hass.data.setdefault(DOMAIN, {})
    state = states.setdefault(str(URL(normalized).origin()), RateLimitState())
    return MempoolApiClient(
        normalized,
        async_get_clientsession(hass),
        allow_http=allow_http,
        rate_limit=state,
    )
