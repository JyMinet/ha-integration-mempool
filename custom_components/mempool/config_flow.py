"""Validate and reconfigure Mempool instances without changing entity IDs."""

from __future__ import annotations

from typing import Any

import voluptuous as vol
from homeassistant.config_entries import ConfigEntry, ConfigFlow, ConfigFlowResult

from .api import MempoolApiError, MempoolApiResponseError
from .client import get_client
from .const import (
    CONF_ALLOW_HTTP,
    CONF_BASE_URL,
    CONF_UPDATE_INTERVAL,
    DEFAULT_BASE_URL,
    DEFAULT_UPDATE_INTERVAL,
    DOMAIN,
)
from .validation import HttpNotAllowed, InvalidData, InvalidUrl, normalize_url


def data_schema(defaults: dict[str, Any]) -> vol.Schema:
    """Build the setup/reconfigure form with explicit HTTP consent."""
    return vol.Schema(
        {
            vol.Required(CONF_BASE_URL, default=defaults.get(CONF_BASE_URL, DEFAULT_BASE_URL)): str,
            vol.Optional(CONF_ALLOW_HTTP, default=defaults.get(CONF_ALLOW_HTTP, False)): bool,
            vol.Required(
                CONF_UPDATE_INTERVAL,
                default=defaults.get(CONF_UPDATE_INTERVAL, DEFAULT_UPDATE_INTERVAL),
            ): vol.All(vol.Coerce(int), vol.Range(min=60, max=3600)),
        }
    )


class MempoolFlowHandler(ConfigFlow, domain=DOMAIN):
    """Handle setup and changes to an instance's connection settings."""

    VERSION = 2

    async def async_step_user(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Configure a new instance."""
        return await self._async_configure("user", user_input)

    async def async_step_reconfigure(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Change a URL or interval while keeping the existing entry."""
        return await self._async_configure("reconfigure", user_input, self._get_reconfigure_entry())

    async def _async_configure(
        self,
        step_id: str,
        user_input: dict[str, Any] | None,
        entry: ConfigEntry | None = None,
    ) -> ConfigFlowResult:
        """Validate input without logging user URLs or low-level exceptions."""
        errors: dict[str, str] = {}
        defaults = dict(entry.data) if entry else {}
        if user_input is not None:
            defaults.update(user_input)
            try:
                settings = data_schema(defaults)(user_input)
                base_url = normalize_url(
                    settings[CONF_BASE_URL], allow_http=settings.get(CONF_ALLOW_HTTP, False)
                )
                settings[CONF_BASE_URL] = base_url
                for existing in self._async_current_entries():
                    if entry and existing.entry_id == entry.entry_id:
                        continue
                    try:
                        existing_url = normalize_url(existing.data[CONF_BASE_URL], allow_http=True)
                    except InvalidUrl:
                        continue
                    if existing_url == base_url:
                        return self.async_abort(reason="already_configured")
                await self.async_set_unique_id(base_url)
                client = get_client(
                    self.hass, base_url, allow_http=settings.get(CONF_ALLOW_HTTP, False)
                )
                await client.async_get_backend_info()
            except HttpNotAllowed:
                errors["base"] = "http_not_allowed"
            except InvalidUrl:
                errors["base"] = "invalid_url"
            except InvalidData:
                errors["base"] = "invalid_response"
            except vol.Invalid:
                errors["base"] = "invalid_settings"
            except MempoolApiResponseError as error:
                errors["base"] = (
                    "rate_limited"
                    if error.status == 429
                    else "redirect_not_allowed"
                    if 300 <= error.status < 400
                    else "cannot_connect"
                )
            except MempoolApiError:
                errors["base"] = "cannot_connect"
            else:
                title = base_url.split("://", 1)[1]
                if entry:
                    return self.async_update_reload_and_abort(
                        entry, data_updates=settings, unique_id=base_url, title=title
                    )
                return self.async_create_entry(title=title, data=settings)
        return self.async_show_form(
            step_id=step_id, data_schema=data_schema(defaults), errors=errors
        )
