"""KGM Link images: the pictures of your car, in its own colour, that the app shows."""

from __future__ import annotations

from datetime import datetime
from typing import Any

from homeassistant.components.image import ImageEntity
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.util import dt as dt_util

from . import KgmLinkConfigEntry
from .api import KgmLinkApiError, KgmLinkAuthError
from .const import F_IMAGES
from .coordinator import KgmLinkCoordinator
from .entity import KgmLinkEntity

# imgUseType -> entity key. Each use type can appear twice (imgtype 1 and 2) with
# byte-identical pictures, so there is one entity per use.
IMAGE_KEYS = {"1": "picture", "5": "picture_top"}


async def async_setup_entry(
    hass: HomeAssistant,
    entry: KgmLinkConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    entities: list[KgmLinkImage] = []
    for coordinator in entry.runtime_data:
        by_key: dict[str, dict[str, Any]] = {}
        for image in coordinator.vehicle.get(F_IMAGES) or []:
            key = IMAGE_KEYS.get(str(image.get("imgUseType")))
            if key and image.get("vehlImgId"):
                by_key.setdefault(key, image)
        entities.extend(KgmLinkImage(hass, coordinator, key, image) for key, image in by_key.items())
    async_add_entities(entities)


def _stored_at(image: dict[str, Any]) -> datetime | None:
    """The stored file name starts with when it was uploaded: 20260417080702716..."""
    try:
        uploaded = datetime.strptime(str(image.get("imgStgNm"))[:14], "%Y%m%d%H%M%S")
    except ValueError:
        return None
    return uploaded.replace(tzinfo=dt_util.UTC)


class KgmLinkImage(KgmLinkEntity, ImageEntity):
    _attr_content_type = "image/png"

    def __init__(
        self, hass: HomeAssistant, coordinator: KgmLinkCoordinator, key: str, image: dict[str, Any]
    ) -> None:
        KgmLinkEntity.__init__(self, coordinator, key)
        ImageEntity.__init__(self, hass)
        self._attr_translation_key = key
        self._attr_image_last_updated = _stored_at(image) or dt_util.utcnow()
        self._image_id = int(image["vehlImgId"])
        self._content: bytes | None = None

    async def async_image(self) -> bytes | None:
        """Fetched the first time somebody looks at it, then kept: it never changes."""
        if self._content is None:
            try:
                content = await self.coordinator.client.async_get_image(self._image_id)
            except (KgmLinkApiError, KgmLinkAuthError) as err:
                raise HomeAssistantError(f"KGM Link picture unavailable: {err}") from err
            if content.startswith(b"\xff\xd8"):
                self._attr_content_type = "image/jpeg"
            self._content = content or None
        return self._content
