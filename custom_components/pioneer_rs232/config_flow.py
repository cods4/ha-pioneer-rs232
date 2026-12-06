"""Config flow for the Pioneer RS-232 integration."""

from __future__ import annotations

from typing import Any, override

import probatio
from homeassistant.config_entries import ConfigFlow, ConfigFlowResult
from homeassistant.const import CONF_DEVICE, CONF_MODEL
from homeassistant.helpers.selector import (
    SelectOptionDict,
    SelectSelector,
    SelectSelectorConfig,
    SelectSelectorMode,
    SerialPortSelector,
)

from .const import DOMAIN, LOGGER
from .pioneer_avr import PioneerReceiver
from .pioneer_avr.models import MODELS

CONF_MODEL_NAME = "model_name"

# Build a flat list of (model_key, individual_name) pairs by splitting
# grouped names like "AVR-3803 / AVC-3570 / AVR-2803" into separate entries.
# Sorted alphabetically with "Other" at the bottom.
MODEL_OPTIONS: list[tuple[str, str]] = sorted(
    (
        (_key, _name)
        for _key, _model in MODELS.items()
        if _key != "other"
        for _name in _model.name.split(" / ")
    ),
    key=lambda x: x[1],
)
MODEL_OPTIONS.append(("other", "Other"))


async def _async_attempt_connect(port: str, model_key: str) -> str | None:
    """Try to open the receiver. Return an error key, or None on success.

    Returns None on success, error on failure.
    """
    model = MODELS[model_key]
    receiver = PioneerReceiver(port, model=model)

    try:
        await receiver.connect()
    except (ValueError, ConnectionError, OSError, TimeoutError):
        return "cannot_connect"
    except Exception:  # noqa: BLE001
        LOGGER.exception("Unexpected exception")
        return "unknown"
    else:
        await receiver.disconnect()
        return None


class PioneerConfigFlow(ConfigFlow, domain=DOMAIN):
    """Handle a config flow for Pioneer RS-232."""

    VERSION = 1

    @override
    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Handle the initial step."""
        errors: dict[str, str] = {}

        if user_input is not None:
            model_key, _, model_name = user_input[CONF_MODEL].partition(":")
            resolved_name = model_name if model_key != "other" else None

            self._async_abort_entries_match({CONF_DEVICE: user_input[CONF_DEVICE]})
            error = await _async_attempt_connect(user_input[CONF_DEVICE], model_key)
            if not error:
                return self.async_create_entry(
                    title=resolved_name or "Pioneer Receiver",
                    data={
                        CONF_DEVICE: user_input[CONF_DEVICE],
                        CONF_MODEL: model_key,
                        CONF_MODEL_NAME: resolved_name,
                    },
                )
            errors["base"] = error

        return self.async_show_form(
            step_id="user",
            data_schema=self.add_suggested_values_to_schema(
                probatio.Schema(
                    {
                        probatio.Required(CONF_MODEL): SelectSelector(
                            SelectSelectorConfig(
                                options=[
                                    SelectOptionDict(
                                        value=f"{key}:{name}",
                                        label=name,
                                    )
                                    for key, name in MODEL_OPTIONS
                                ],
                                mode=SelectSelectorMode.DROPDOWN,
                                translation_key="model",
                            )
                        ),
                        probatio.Required(CONF_DEVICE): SerialPortSelector(),
                    }
                ),
                user_input or {},
            ),
            errors=errors,
        )

