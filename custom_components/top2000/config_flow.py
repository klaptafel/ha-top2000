"""Minimal, zero-field config flow, no settings to collect, same single
confirm-step shape as ha-update-manager's own config_flow.py."""
from __future__ import annotations

from typing import Any

from homeassistant import config_entries

from .const import DOMAIN


class Top2000ConfigFlow(config_entries.ConfigFlow, domain=DOMAIN):  # type: ignore[call-arg]
    VERSION = 1

    async def async_step_user(self, user_input: dict[str, Any] | None = None) -> config_entries.FlowResult:
        if self._async_current_entries():
            return self.async_abort(reason="single_instance_allowed")

        if user_input is not None:
            return self.async_create_entry(title="Top 2000", data={})

        return self.async_show_form(step_id="user")
