"""DataUpdateCoordinator for KGM Link.

Regular polling uses VehiclesChangeDetail — the same cached read the app shows on open:
no PIN, no wake, no 12 V cost. Fresh door states (CmdEv wake) and location
(LocationFinder) are on-demand only, since both wake the car and need the PIN.

Remote commands (lock, charge, climate, lights) go through `async_command`. Their real
outcome is only ever delivered to the app by Firebase push, which HA cannot receive, so
we mirror the app's own fallback: assume the command took, then re-read the free cached
endpoint a few seconds later to pick up whatever it can actually see.
"""

from __future__ import annotations

import logging
from collections.abc import Awaitable, Callable
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any

from aiohttp import ClientError

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ConfigEntryAuthFailed, HomeAssistantError
from homeassistant.helpers.event import async_call_later
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed
from homeassistant.util import dt as dt_util

from .api import KgmLinkApiError, KgmLinkAuthError, KgmLinkClient, KgmLinkPinError
from .const import (
    COMMAND_SETTLE_DELAYS_S,
    DEFAULT_CLIMATE_DURATION,
    DEFAULT_HVAC_TEMP,
    DEFAULT_HVAC_TEMP_MAX,
    DEFAULT_HVAC_TEMP_MIN,
    DEFAULT_SCAN_INTERVAL,
    DETAIL_INTERVAL,
    DOMAIN,
    F_HVAC_TEMP_MAX,
    F_HVAC_TEMP_MIN,
    F_IS_EV,
    F_MODEL_NAME,
    F_NICKNAME,
    F_VEHL_ID,
    F_VIN,
    SEAT_FIELDS,
)
from .fields import ACCOUNT, DETAIL, FEATURES, HISTORY, SCHEDULE, STATUS, VEHICLE, adopt_wake

_LOGGER = logging.getLogger(__name__)


@dataclass
class ClimateSettings:
    """What the next climate start will ask for.

    RemoteEngineStartEv is a one-shot: it carries the temperature, how long to run, and
    every seat/defrost option in a single call. HA has no single entity shaped like
    that, so the companion number/switch/select entities write their values here and
    the climate entity reads them when it fires.
    """

    temperature: float = DEFAULT_HVAC_TEMP
    duration: int = DEFAULT_CLIMATE_DURATION
    defrost: bool = False
    rear_window_heat: bool = False
    seats: dict[str, int] = field(
        default_factory=lambda: dict.fromkeys(SEAT_FIELDS, 0)
    )


class KgmLinkCoordinator(DataUpdateCoordinator[dict[str, Any]]):
    """Coordinates one vehicle's telemetry."""

    def __init__(
        self,
        hass: HomeAssistant,
        entry: ConfigEntry,
        client: KgmLinkClient,
        vehicle: dict[str, Any],
    ) -> None:
        self.vehicle = vehicle
        self.vehicle_id: int = vehicle[F_VEHL_ID]
        self.detail: dict[str, Any] = {}
        self.features: dict[str, Any] = {}
        self.history: dict[str, Any] = {}
        self.schedule: dict[str, Any] = {}
        self._detail_read: datetime | None = None
        self.climate_settings = ClimateSettings()
        self._location: dict[str, Any] | None = None
        # Door/lock/hood states exist only in the wake payload, so they must survive
        # the cached polls that follow — otherwise every 15-minute poll would blank them.
        self._wake: dict[str, Any] = {}
        super().__init__(
            hass, _LOGGER, name=f"{DOMAIN}:{self.vehicle_id}",
            update_interval=DEFAULT_SCAN_INTERVAL,
        )
        self.entry = entry
        self.client = client

    @property
    def device_name(self) -> str:
        return self.vehicle.get(F_NICKNAME) or self.vehicle.get(F_MODEL_NAME) or "KGM vehicle"

    @property
    def model(self) -> str | None:
        return self.vehicle.get(F_MODEL_NAME)

    @property
    def vin(self) -> str | None:
        return self.vehicle.get(F_VIN)

    @property
    def is_ev(self) -> bool:
        return bool(self.vehicle.get(F_IS_EV))

    @property
    def min_temp(self) -> float:
        """Cabin temperature floor, as the vehicle reports it."""
        return float(self.detail.get(F_HVAC_TEMP_MIN) or DEFAULT_HVAC_TEMP_MIN)

    @property
    def max_temp(self) -> float:
        return float(self.detail.get(F_HVAC_TEMP_MAX) or DEFAULT_HVAC_TEMP_MAX)

    def source(self, name: str) -> dict[str, Any]:
        """The latest response behind a `fields.Field`."""
        return {
            STATUS: self.data,
            DETAIL: self.detail,
            VEHICLE: self.vehicle,
            FEATURES: self.features,
            HISTORY: self.history,
            SCHEDULE: self.schedule,
            ACCOUNT: self.client.account,
        }[name] or {}

    async def _async_refresh_detail(self) -> None:
        """Re-read what rarely changes, now and then. All free: no PIN, no wake.

        Nothing here is worth failing a status update over, so each read keeps its
        previous answer when it goes wrong.
        """
        now = dt_util.utcnow()
        # Without a detail there is nothing to keep, so try again at the next poll.
        if self.detail and self._detail_read and now - self._detail_read < DETAIL_INTERVAL:
            return
        self._detail_read = now

        async def attempt(name: str, read: Awaitable[Any], keep: Any) -> Any:
            try:
                return await read
            except (KgmLinkApiError, KgmLinkAuthError, ClientError, TimeoutError) as err:
                _LOGGER.debug("%s unavailable: %s", name, err)
                return keep

        client, vehicle_id = self.client, self.vehicle_id
        self.detail = await attempt(
            "Vehicle detail", client.async_get_vehicle_detail(vehicle_id), self.detail
        )
        self.features = await attempt(
            "Remote features", client.async_get_remote_features(vehicle_id), self.features
        )
        self.history = await attempt(
            "Remote history", client.async_get_history_count(vehicle_id), self.history
        )
        vehicles = await attempt("Vehicle list", client.async_get_vehicles(), [])
        self.vehicle = next(
            (v for v in vehicles if v.get(F_VEHL_ID) == vehicle_id), self.vehicle
        )

    async def _async_update_data(self) -> dict[str, Any]:
        """Free cached read (SoC/range/charging). Keeps wake-only state and location."""
        try:
            cached = await self.client.async_read_cached(self.vehicle_id)
        except KgmLinkAuthError as err:
            raise ConfigEntryAuthFailed(str(err)) from err
        except KgmLinkApiError as err:
            raise UpdateFailed(str(err)) from err
        await self._async_refresh_detail()
        return {**self._wake, **cached, "location": self._location}

    async def async_locate(self) -> None:
        """On-demand: wake the car and fetch its GPS position. Needs the PIN."""
        self._location = await self.client.async_refresh_location(self.vehicle_id)
        self.async_set_updated_data({**(self.data or {}), "location": self._location})

    async def async_wake_refresh(self) -> None:
        """On-demand: wake the car for fresh door/lock + SoC. Needs the PIN."""
        self._wake = adopt_wake(await self.client.async_refresh_status(self.vehicle_id))
        self.async_set_updated_data(
            {**(self.data or {}), **self._wake, "location": self._location}
        )

    async def async_read_schedule(self) -> None:
        """On-demand: ask the car for its charge schedule. Needs the PIN."""
        try:
            self.schedule = await self.client.async_read_charge_schedule(self.vehicle_id)
        except KgmLinkApiError as err:
            raise HomeAssistantError(f"KGM Link charge schedule failed: {err}") from err
        self.async_update_listeners()

    async def async_command(
        self,
        action: Callable[[], Awaitable[Any]],
        *,
        optimistic: dict[str, Any] | None = None,
        persist: bool = False,
    ) -> None:
        """Fire a remote command, assume it worked, then re-read what we can for free.

        `optimistic` is shown immediately so the UI does not snap back under the user.
        Set `persist` only for fields the cached poll cannot see (door locks) — those
        have to be remembered, whereas anything the poll returns should be allowed to
        correct itself.

        Raises HomeAssistantError so the failure surfaces in the UI on the entity the
        user just pressed, rather than only in the log.
        """
        try:
            await action()
        except KgmLinkPinError as err:
            raise HomeAssistantError(f"KGM Link remote PIN problem: {err}") from err
        except KgmLinkApiError as err:
            raise HomeAssistantError(f"KGM Link command failed: {err}") from err

        if optimistic:
            if persist:
                self._wake.update(optimistic)
            self.async_set_updated_data({**(self.data or {}), **optimistic})

        for delay in COMMAND_SETTLE_DELAYS_S:
            async_call_later(self.hass, delay, self._async_settle)

    async def _async_settle(self, _now: Any) -> None:
        await self.async_request_refresh()
