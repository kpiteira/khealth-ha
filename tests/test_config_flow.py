"""Tests for the kHealth config flow."""

from __future__ import annotations

from unittest.mock import AsyncMock, patch

from homeassistant.config_entries import SOURCE_USER
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType

from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.khealth.config_flow import CannotConnect, InvalidAuth
from custom_components.khealth.const import (
    CONF_API_TOKEN,
    CONF_URL,
    DOMAIN,
)

VALID_USER_INPUT = {
    CONF_URL: "http://khealth.example.com",
    CONF_API_TOKEN: "test-token-123",
}

ME_RESPONSE = {"id": 1, "email": "karl@example.com", "display_name": "Karl", "external_id": "ext-1", "role": "admin"}


async def _register_notify_script(hass: HomeAssistant) -> None:
    """Register a mock script.notify_karl, the service kHealth pushes through."""
    hass.services.async_register("script", "notify_karl", AsyncMock())


# --- Step 1: User input (URL + token) ---


async def test_step_user_shows_form(hass: HomeAssistant) -> None:
    """Test that step 1 shows a form for URL + token."""
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": SOURCE_USER}
    )
    assert result["type"] is FlowResultType.FORM
    assert result["step_id"] == "user"
    assert result["errors"] == {}


async def test_step_user_valid_credentials_creates_entry(
    hass: HomeAssistant,
    mock_setup_entry: AsyncMock,
) -> None:
    """Test: valid URL + token → entry created; no phone is chosen (notify_karl names it)."""
    await _register_notify_script(hass)

    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": SOURCE_USER}
    )

    with patch(
        "custom_components.khealth.config_flow.KhealthConfigFlow._validate_credentials",
        return_value=ME_RESPONSE,
    ):
        result = await hass.config_entries.flow.async_configure(
            result["flow_id"],
            user_input=VALID_USER_INPUT,
        )

    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["title"] == "kHealth"
    assert result["data"] == {
        CONF_URL: "http://khealth.example.com",
        CONF_API_TOKEN: "test-token-123",
    }


async def test_step_user_invalid_token_shows_error(
    hass: HomeAssistant,
    mock_setup_entry: AsyncMock,
) -> None:
    """Test: invalid token → shows 'invalid_auth' error."""
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": SOURCE_USER}
    )

    with patch(
        "custom_components.khealth.config_flow.KhealthConfigFlow._validate_credentials",
        side_effect=InvalidAuth,
    ):
        result = await hass.config_entries.flow.async_configure(
            result["flow_id"],
            user_input=VALID_USER_INPUT,
        )

    assert result["type"] is FlowResultType.FORM
    assert result["step_id"] == "user"
    assert result["errors"] == {"base": "invalid_auth"}


async def test_step_user_unreachable_url_shows_error(
    hass: HomeAssistant,
    mock_setup_entry: AsyncMock,
) -> None:
    """Test: unreachable URL → shows 'cannot_connect' error."""
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": SOURCE_USER}
    )

    with patch(
        "custom_components.khealth.config_flow.KhealthConfigFlow._validate_credentials",
        side_effect=CannotConnect,
    ):
        result = await hass.config_entries.flow.async_configure(
            result["flow_id"],
            user_input=VALID_USER_INPUT,
        )

    assert result["type"] is FlowResultType.FORM
    assert result["step_id"] == "user"
    assert result["errors"] == {"base": "cannot_connect"}


# --- The notify script must exist ---


async def test_step_user_without_notify_script_shows_error(
    hass: HomeAssistant,
    mock_setup_entry: AsyncMock,
) -> None:
    """Test: no script.notify_karl → 'no_notify_script', even with phones present."""
    hass.services.async_register("notify", "mobile_app_karls_iphone", AsyncMock())

    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": SOURCE_USER}
    )

    with patch(
        "custom_components.khealth.config_flow.KhealthConfigFlow._validate_credentials",
        return_value=ME_RESPONSE,
    ):
        result = await hass.config_entries.flow.async_configure(
            result["flow_id"],
            user_input=VALID_USER_INPUT,
        )

    assert result["type"] is FlowResultType.FORM
    assert result["step_id"] == "user"
    assert result["errors"] == {"base": "no_notify_script"}


async def test_duplicate_account_aborts(
    hass: HomeAssistant,
    mock_setup_entry: AsyncMock,
) -> None:
    """Test: same khealth user_id → abort with 'already_configured'."""
    MockConfigEntry(
        domain=DOMAIN,
        title="kHealth",
        data=VALID_USER_INPUT,
        unique_id="khealth_1",
    ).add_to_hass(hass)

    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": SOURCE_USER}
    )

    with patch(
        "custom_components.khealth.config_flow.KhealthConfigFlow._validate_credentials",
        return_value=ME_RESPONSE,
    ):
        result = await hass.config_entries.flow.async_configure(
            result["flow_id"],
            user_input=VALID_USER_INPUT,
        )

    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "already_configured"
