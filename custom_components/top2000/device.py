"""Shared DeviceInfo for the Top 2000 integration's single entity.

Single-instance integration (config_flow enforces it), so entry.entry_id
alone is already a stable, unique identifier, same convention as
ha-update-manager's device.py."""
from __future__ import annotations

from homeassistant.config_entries import ConfigEntry
from homeassistant.helpers.device_registry import DeviceEntryType, DeviceInfo

from .const import DOMAIN


def device_info(entry: ConfigEntry) -> DeviceInfo:
    return DeviceInfo(
        identifiers={(DOMAIN, entry.entry_id)},
        name="Top 2000",
        entry_type=DeviceEntryType.SERVICE,
        manufacturer="Top 2000",
    )
