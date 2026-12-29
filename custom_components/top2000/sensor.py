"""The one sensor this integration exposes: the Top 2000's current chart
position (as the native_value, so HA's history/statistics draw a free
graph of the countdown over the broadcast week), with everything else
(title/artist/cover/trend/previous+next songs) carried as attributes for
the companion card to render."""
from __future__ import annotations

from typing import Any

from homeassistant.components.sensor import SensorEntity, SensorStateClass
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DOMAIN
from .coordinator import SongInfo, Top2000Coordinator, Top2000Data
from .device import device_info


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry, async_add_entities: AddEntitiesCallback) -> None:
    async_add_entities([Top2000Sensor(entry)])


def _song_dict(song: SongInfo) -> dict[str, Any]:
    return {
        "position": song.position,
        "title": song.title,
        "artist": song.artist,
        "year": song.year,
        "last_position": song.last_position,
        "trend": song.trend,
        "trend_delta": song.trend_delta,
        "new_hour": song.new_hour,
    }


class Top2000Sensor(CoordinatorEntity[Top2000Coordinator], SensorEntity):
    _attr_has_entity_name = True
    _attr_translation_key = "position"
    _attr_native_unit_of_measurement = "positie"
    _attr_state_class = SensorStateClass.MEASUREMENT
    _attr_icon = "mdi:music-box-multiple"

    def __init__(self, entry: ConfigEntry) -> None:
        # entry.runtime_data is the coordinator itself: a single-instance
        # integration with exactly one entity doesn't need the multi-field
        # runtime_data dataclass ha-update-manager uses for its many entities.
        super().__init__(entry.runtime_data)
        self._attr_unique_id = f"{DOMAIN}_position"
        self._attr_device_info = device_info(entry)

    @property
    def available(self) -> bool:
        # Plain CoordinatorEntity.available only checks last_update_success;
        # data is None whenever Top 2000 simply isn't airing right now (the
        # normal state 51 weeks a year), which should also read as
        # unavailable rather than keep showing a stale value.
        return super().available and self.coordinator.data is not None

    @property
    def native_value(self) -> int | None:
        data = self.coordinator.data
        return data.position if data else None

    @property
    def entity_picture(self) -> str | None:
        data = self.coordinator.data
        return data.cover_url if data else None

    @property
    def extra_state_attributes(self) -> dict[str, Any] | None:
        data: Top2000Data | None = self.coordinator.data
        if data is None:
            return None
        return {
            "title": data.title,
            "artist": data.artist,
            "year": data.year,
            "last_position": data.last_position or None,
            "trend": data.trend,
            "trend_delta": data.trend_delta,
            "from": data.from_dt.isoformat(),
            "until": data.until_dt.isoformat(),
            "previous_songs": [_song_dict(s) for s in data.previous_songs],
            "next_songs": [_song_dict(s) for s in data.next_songs],
            "songs_remaining": data.songs_remaining,
            "total_songs": data.total_songs or None,
            "presenter": data.presenter,
            "new_hour": data.new_hour,
            "dj_blocks": [
                {
                    "presenter": span.block.presenter,
                    "start": span.block.start.isoformat(),
                    "end": span.block.end.isoformat(),
                    "first": span.first,
                    "last": span.last,
                }
                for span in data.dj_blocks
            ],
        }
