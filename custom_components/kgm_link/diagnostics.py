"""Download diagnostics: every raw response, with personal data and secrets removed."""

from __future__ import annotations

from typing import Any

from homeassistant.components.diagnostics import async_redact_data
from homeassistant.core import HomeAssistant

from . import KgmLinkConfigEntry
from .fields import ACCOUNT, DETAIL, FEATURES, HISTORY, SCHEDULE, STATUS, VEHICLE

TO_REDACT = {
    "vin", "vehlId", "ownerId", "userId", "sbctPurMnId", "rctlMnId",
    "ownerNm", "nickNm", "eml", "dlrNm", "dibNm",
    "token", "refreshToken", "pin",
    "dkuSralNo", "bleMac", "nfc",
    "pcktGpsLae", "pcktGpsLoe", "carDist",
}


async def async_get_config_entry_diagnostics(
    hass: HomeAssistant, entry: KgmLinkConfigEntry
) -> dict[str, Any]:
    return {
        "vehicles": [
            {
                name: async_redact_data(coordinator.source(name), TO_REDACT)
                for name in (STATUS, DETAIL, VEHICLE, FEATURES, HISTORY, SCHEDULE, ACCOUNT)
            }
            for coordinator in entry.runtime_data
        ]
    }
