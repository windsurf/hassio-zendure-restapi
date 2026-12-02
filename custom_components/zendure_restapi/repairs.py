"""Repairs that can be fixed from Home Assistant (v1.8.7).

A limit left behind in standby: the repair explains where the limit comes
from and, when submitted, is ignored on this Home Assistant while the battery
stays in standby; it writes nothing (v1.8.10). To stop the battery, the user
chooses standby again or another operation mode. Every other repair of this
integration explains and clears by itself.
"""

from __future__ import annotations

from typing import Any

from homeassistant import data_entry_flow
from homeassistant.components.repairs import ConfirmRepairFlow, RepairsFlow
from homeassistant.core import HomeAssistant

from .const import DOMAIN

RUNTIME_SUFFIX = "_runtime"


class IgnoreLimitFlow(ConfirmRepairFlow):
    """One screen that explains; submitting ignores the repair (v1.8.10)."""

    def __init__(self, entry_id: str | None) -> None:
        super().__init__()
        self._entry_id = entry_id

    def _controller(self) -> Any:
        runtime = self.hass.data.get(DOMAIN, {}).get(f"{self._entry_id}{RUNTIME_SUFFIX}") or {}
        return runtime.get("controller") if isinstance(runtime, dict) else None

    async def async_step_confirm(
        self, user_input: dict[str, str] | None = None
    ) -> data_entry_flow.FlowResult:
        """Keep the repair away while the battery stays in standby; writes nothing."""
        if user_input is not None:
            controller = self._controller()
            if controller is not None:
                controller.ignore_stale()
            return self.async_create_entry(data={})
        return await super().async_step_confirm(user_input)


async def async_create_fix_flow(
    hass: HomeAssistant, issue_id: str, data: dict[str, Any] | None
) -> RepairsFlow:
    """The fix flow of a repair of this integration."""
    return IgnoreLimitFlow((data or {}).get("entry_id"))
