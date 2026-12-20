"""Polling and actions for Charge Amps Luna."""

import asyncio
import logging
from datetime import timedelta

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant, callback
from homeassistant.exceptions import ConfigEntryAuthFailed, HomeAssistantError
from homeassistant.helpers.debounce import Debouncer
from homeassistant.helpers.update_coordinator import TimestampDataUpdateCoordinator, UpdateFailed
from homeassistant.util import dt as dt_util

from .api import AuthenticationError, ChargeAmpsClient, ChargeAmpsError, Charger
from .const import CONF_REFRESH_INTERVAL, DEFAULT_REFRESH_INTERVAL, DOMAIN

LOGGER = logging.getLogger(__name__)
type ChargeAmpsConfigEntry = ConfigEntry[ChargeAmpsCoordinator]


class ChargeAmpsCoordinator(TimestampDataUpdateCoordinator[dict[str, Charger]]):
    """One poll for all devices on an account."""

    def __init__(self, hass: HomeAssistant, entry: ChargeAmpsConfigEntry, client: ChargeAmpsClient):
        super().__init__(
            hass,
            LOGGER,
            config_entry=entry,
            name=DOMAIN,
            update_interval=timedelta(
                minutes=entry.data.get(CONF_REFRESH_INTERVAL, DEFAULT_REFRESH_INTERVAL)
            ),
            request_refresh_debouncer=Debouncer(hass, LOGGER, cooldown=0, immediate=True),
        )
        self.client = client
        self._normal_interval = self.update_interval
        self._backoff = self._normal_interval
        self._manual_lock = asyncio.Lock()
        self._next_manual = None

    def _set_poll_interval(self, *, failed: bool) -> None:
        if failed:
            limit = max(self._normal_interval, timedelta(hours=2))
            self._backoff = min(self._backoff * 2, limit)
        else:
            self._backoff = self._normal_interval
        # HA rounds scheduled refreshes to a second boundary.
        delay = self.client.cooldown.remaining()
        self.update_interval = max(self._backoff, timedelta(seconds=delay + 1))

    @property
    def refresh_error(self) -> str | None:
        """Expose safe errors only while the last poll is unsuccessful."""
        if self.last_update_success or self.last_exception is None:
            return None
        if isinstance(self.last_exception, (UpdateFailed, ConfigEntryAuthFailed)):
            return str(self.last_exception)
        return "Unexpected error refreshing charger status."

    @callback
    def async_set_updated_data(self, data: dict[str, Charger]) -> None:
        """Mode verification also supplies a fresh cloud snapshot."""
        self.last_update_success_time = dt_util.utcnow()
        self._set_poll_interval(failed=False)
        super().async_set_updated_data(data)

    async def _async_update_data(self) -> dict[str, Charger]:
        try:
            data = await self.client.async_get_chargers()
        except AuthenticationError as err:
            raise ConfigEntryAuthFailed(str(err)) from err
        except ChargeAmpsError as err:
            self._set_poll_interval(failed=True)
            raise UpdateFailed(str(err)) from err
        self._set_poll_interval(failed=False)
        return data

    async def async_refresh_status(self) -> None:
        """Refresh now and expose failures to the action caller."""
        async with self._manual_lock:
            try:
                self.client.cooldown.check()
            except ChargeAmpsError as err:
                raise HomeAssistantError(str(err)) from err
            if self._next_manual is None or dt_util.utcnow() >= self._next_manual:
                await self.async_refresh()
                self._next_manual = dt_util.utcnow() + timedelta(seconds=30)
            if not self.last_update_success:
                raise HomeAssistantError(
                    self.refresh_error or "Could not refresh Charge Amps charger status."
                )

    async def async_set_mode(self, charger_id: str, connector_id: int, mode: str) -> None:
        try:
            data = await self.client.async_set_mode(charger_id, connector_id, mode)
        except AuthenticationError as err:
            self.async_set_update_error(ConfigEntryAuthFailed(str(err)))
            if self.config_entry:
                self.config_entry.async_start_reauth(self.hass)
            raise HomeAssistantError(str(err)) from err
        except ChargeAmpsError as err:
            # A failed write may have reached the cloud; request its current state.
            if not self.client.cooldown.remaining():
                await self.async_refresh()
            raise HomeAssistantError(str(err)) from err
        self.async_set_updated_data(data)
