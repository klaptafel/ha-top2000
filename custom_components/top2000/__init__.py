"""Top 2000 integration: sets up the coordinator + sensor platform, serves
the companion Lovelace card's JS as a static path, and registers that JS as
a dashboard resource automatically so there's no manual "add resource" step."""
from __future__ import annotations

import hashlib
from pathlib import Path

from homeassistant.components import frontend
from homeassistant.components.http import StaticPathConfig
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import EVENT_HOMEASSISTANT_STARTED
from homeassistant.core import Event, HomeAssistant

from .const import DOMAIN
from .coordinator import Top2000Coordinator

PLATFORMS = ["sensor"]

_FRONTEND_DIR = Path(__file__).parent / "frontend"
_STATIC_URL_PATH = "/top2000_static"
_CARD_JS_PATH = _FRONTEND_DIR / "top2000-card.js"
_STATIC_PATH_REGISTERED = f"{DOMAIN}_static_path_registered"


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    coordinator = Top2000Coordinator(hass)
    await coordinator.async_config_entry_first_refresh()
    entry.runtime_data = coordinator

    if not hass.data.get(_STATIC_PATH_REGISTERED):
        hass.data[_STATIC_PATH_REGISTERED] = True
        # cache_headers=False, same reasoning as ha-update-manager's own
        # panel.py: there's no HACS-managed version-busting query string
        # here (just a plain "add this URL as a dashboard resource"), so an
        # aggressively-cached stale copy would otherwise survive every
        # update until a hard browser refresh.
        await hass.http.async_register_static_paths(
            [StaticPathConfig(_STATIC_URL_PATH, str(_FRONTEND_DIR), False)]
        )

        # Wait until HA is fully started: hass.data["lovelace"] (the storage
        # resources collection) sometimes doesn't exist yet otherwise.
        async def _register_resource(_event: Event | None = None) -> None:
            await _async_register_lovelace_resource(hass)

        if hass.is_running:
            hass.async_create_task(_register_resource())
        else:
            hass.bus.async_listen_once(EVENT_HOMEASSISTANT_STARTED, _register_resource)

    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    return True


async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)


def _frontend_content_hash(path: Path) -> str:
    """A short hash of the card's own JS content, used as the cache buster
    below instead of a fixed version string, so a browser (or service
    worker) can never keep serving stale JS after an update."""
    return hashlib.sha256(path.read_bytes()).hexdigest()[:12]


async def _async_register_lovelace_resource(hass: HomeAssistant) -> None:
    """Register the card as a real Lovelace resource (storage mode), so the
    user never has to add it manually under Settings > Dashboards >
    Resources.

    NOTE: there is an open core bug (home-assistant/core#165767): calling
    resources.async_create_item() before the existing resources have been
    loaded overwrites the entire stored resource list with just the new
    item, wiping the user's other resources. Calling async_load() first
    (as suggested in that issue) avoids it.
    """
    content_hash = await hass.async_add_executor_job(_frontend_content_hash, _CARD_JS_PATH)
    base_path = f"{_STATIC_URL_PATH}/top2000-card.js"
    url = f"{base_path}?v={content_hash}"

    lovelace_data = hass.data.get("lovelace")
    if not lovelace_data or getattr(lovelace_data, "resource_mode", None) != "storage":
        # YAML-mode dashboards don't have a storage resources collection:
        # add_extra_js_url remains the only option there.
        frontend.add_extra_js_url(hass, url)
        return

    resources = lovelace_data.resources
    await resources.async_load()  # safety net against core#165767

    existing = next(
        (item for item in resources.async_items() if item["url"].split("?")[0] == base_path),
        None,
    )
    if existing is None:
        await resources.async_create_item({"res_type": "module", "url": url})
    elif existing["url"] != url:
        await resources.async_update_item(existing["id"], {"res_type": "module", "url": url})
