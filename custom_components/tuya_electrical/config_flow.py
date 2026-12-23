"""Sign in using the Home Assistant Tuya QR flow."""

import re

import probatio
from homeassistant.components.tuya.const import TUYA_CLIENT_ID, TUYA_SCHEMA
from homeassistant.config_entries import SOURCE_REAUTH, ConfigFlow
from homeassistant.helpers import selector
from requests import RequestException
from tuya_sharing import LoginControl

from .const import DOMAIN


class ElectricalFlow(ConfigFlow, domain=DOMAIN):
    """Issue a temporary pairing code. Never persist the QR challenge."""

    def __init__(self):
        self.login = LoginControl()
        self.challenge = None
        self.user_code = ""

    async def async_step_user(self, user_input=None):
        errors = {}
        if user_input is not None:
            self.user_code = user_input["user_code"].strip()
            if not re.fullmatch(r"[A-Za-z0-9_-]{1,128}", self.user_code):
                errors["base"] = "invalid_code"
            else:
                try:
                    reply = await self.hass.async_add_executor_job(
                        self.login.qr_code, TUYA_CLIENT_ID, TUYA_SCHEMA, self.user_code
                    )
                    if reply.get("success") and (reply.get("result") or {}).get(
                        "qrcode"
                    ):
                        self.challenge = reply["result"]["qrcode"]
                        return await self.async_step_scan()
                    errors["base"] = "invalid_code"
                except (RequestException, ValueError, AttributeError):
                    errors["base"] = "cannot_connect"
        return self.async_show_form(
            step_id="user",
            data_schema=probatio.Schema({probatio.Required("user_code"): str}),
            errors=errors,
        )

    async def async_step_scan(self, user_input=None):
        errors = {}
        if user_input is not None:
            try:
                ok, info = await self.hass.async_add_executor_job(
                    self.login.login_result,
                    self.challenge,
                    TUYA_CLIENT_ID,
                    self.user_code,
                )
                if ok:
                    data = {
                        "user_code": self.user_code,
                        "endpoint": info["endpoint"],
                        "terminal_id": info["terminal_id"],
                        "token_info": {
                            k: info[k]
                            for k in (
                                "t",
                                "uid",
                                "expire_time",
                                "access_token",
                                "refresh_token",
                            )
                        },
                    }
                    await self.async_set_unique_id(info["uid"])
                    if self.source == SOURCE_REAUTH:
                        self._abort_if_unique_id_mismatch()
                        return self.async_update_reload_and_abort(
                            self._get_reauth_entry(), data=data
                        )
                    self._abort_if_unique_id_configured()
                    return self.async_create_entry(title="Tuya Electrical", data=data)
                errors["base"] = "not_confirmed"
            except (RequestException, KeyError, TypeError, ValueError):
                errors["base"] = "cannot_connect"
        return self.async_show_form(
            step_id="scan",
            data_schema=probatio.Schema(
                {
                    probatio.Optional("QR"): selector.QrCodeSelector(
                        config=selector.QrCodeSelectorConfig(
                            data=f"tuyaSmart--qrLogin?token={self.challenge}", scale=5
                        )
                    )
                }
            ),
            errors=errors,
            last_step=True,
        )

    async def async_step_reauth(self, entry_data):
        return await self.async_step_user()
