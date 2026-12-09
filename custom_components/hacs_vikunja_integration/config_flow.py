"""Adds config flow for Vikunja integration."""
from __future__ import annotations

import voluptuous as vol
from homeassistant import config_entries
from homeassistant.core import callback
from homeassistant.helpers import selector
from homeassistant.helpers.aiohttp_client import async_create_clientsession

from .api import (
    HacsVikunjaIntegrationApiClient,
    HacsVikunjaIntegrationApiClientAuthenticationError,
    HacsVikunjaIntegrationApiClientCommunicationError,
    HacsVikunjaIntegrationApiClientError,
)
from .const import (
    DOMAIN,
    LOGGER,
    CONF_API_URL,
    CONF_API_KEY,
    CONF_TODO_PROJECTS,
    CONF_CALENDAR_PROJECTS,
    CONF_UPDATE_INTERVAL,
    DEFAULT_UPDATE_INTERVAL,
    MIN_UPDATE_INTERVAL,
    MAX_UPDATE_INTERVAL,
)


class VikunjaFlowHandler(config_entries.ConfigFlow, domain=DOMAIN):
    """Config flow for Vikunja."""

    VERSION = 1

    @staticmethod
    @callback
    def async_get_options_flow(
        config_entry: config_entries.ConfigEntry,
    ) -> VikunjaOptionsFlowHandler:
        """Get the options flow for this handler."""
        return VikunjaOptionsFlowHandler(config_entry)

    async def async_step_user(
        self,
        user_input: dict | None = None,
    ) -> config_entries.FlowResult:
        """Handle a flow initialized by the user."""
        _errors = {}
        if user_input is not None:
            try:
                await self._test_credentials(
                    api_url=user_input[CONF_API_URL],
                    api_key=user_input[CONF_API_KEY],
                )
            except HacsVikunjaIntegrationApiClientAuthenticationError as exception:
                LOGGER.warning(exception)
                _errors["base"] = "auth"
            except HacsVikunjaIntegrationApiClientCommunicationError as exception:
                LOGGER.error(exception)
                _errors["base"] = "connection"
            except HacsVikunjaIntegrationApiClientError as exception:
                LOGGER.exception(exception)
                _errors["base"] = "unknown"
            else:
                return self.async_create_entry(
                    title=user_input[CONF_API_URL],
                    data=user_input,
                )

        return self.async_show_form(
            step_id="user",
            data_schema=vol.Schema(
                {
                    vol.Required(
                        CONF_API_URL,
                        default=(user_input or {}).get(CONF_API_URL),
                    ): selector.TextSelector(
                        selector.TextSelectorConfig(
                            type=selector.TextSelectorType.TEXT
                        ),
                    ),
                    vol.Required(CONF_API_KEY): selector.TextSelector(
                        selector.TextSelectorConfig(
                            type=selector.TextSelectorType.PASSWORD
                        ),
                    ),
                }
            ),
            description_placeholders={
                "url": "https://github.com/craftoncu/hacs-vikunja-integration"
            },
            errors=_errors,
        )

    async def _test_credentials(self, api_url: str, api_key: str) -> None:
        """Validate credentials."""
        client = HacsVikunjaIntegrationApiClient(
            api_url=api_url,
            api_key=api_key,
            session=async_create_clientsession(self.hass),
        )
        await client.list_projects()


class VikunjaOptionsFlowHandler(config_entries.OptionsFlow):
    """Options flow to select which projects are synced."""

    def __init__(self, config_entry: config_entries.ConfigEntry) -> None:
        """Initialize options flow."""
        self._config_entry = config_entry

    async def async_step_init(
        self,
        user_input: dict | None = None,
    ) -> config_entries.FlowResult:
        """Manage project sync options."""
        _errors = {}
        client = HacsVikunjaIntegrationApiClient(
            api_url=self._config_entry.data[CONF_API_URL],
            api_key=self._config_entry.data[CONF_API_KEY],
            session=async_create_clientsession(self.hass),
        )
        try:
            projects = await client.list_projects()
        except HacsVikunjaIntegrationApiClientError as exception:
            LOGGER.error(exception)
            _errors["base"] = "connection"
            projects = []

        if user_input is not None and not _errors:
            return self.async_create_entry(title="", data=user_input)

        project_options = [
            selector.SelectOptionDict(
                value=str(project["id"]),
                label=project["title"],
            )
            for project in projects
        ]
        all_project_ids = [option["value"] for option in project_options]

        # Projects that no longer exist are dropped from the stored selection
        current_todo = [
            project_id
            for project_id in self._config_entry.options.get(
                CONF_TODO_PROJECTS, all_project_ids
            )
            if project_id in all_project_ids
        ]
        current_calendar = [
            project_id
            for project_id in self._config_entry.options.get(
                CONF_CALENDAR_PROJECTS, all_project_ids
            )
            if project_id in all_project_ids
        ]

        return self.async_show_form(
            step_id="init",
            data_schema=vol.Schema(
                {
                    vol.Required(
                        CONF_TODO_PROJECTS,
                        default=current_todo,
                    ): selector.SelectSelector(
                        selector.SelectSelectorConfig(
                            options=project_options,
                            multiple=True,
                            mode=selector.SelectSelectorMode.DROPDOWN,
                        ),
                    ),
                    vol.Required(
                        CONF_CALENDAR_PROJECTS,
                        default=current_calendar,
                    ): selector.SelectSelector(
                        selector.SelectSelectorConfig(
                            options=project_options,
                            multiple=True,
                            mode=selector.SelectSelectorMode.DROPDOWN,
                        ),
                    ),
                    vol.Required(
                        CONF_UPDATE_INTERVAL,
                        default=self._config_entry.options.get(
                            CONF_UPDATE_INTERVAL, DEFAULT_UPDATE_INTERVAL
                        ),
                    ): selector.NumberSelector(
                        selector.NumberSelectorConfig(
                            min=MIN_UPDATE_INTERVAL,
                            max=MAX_UPDATE_INTERVAL,
                            unit_of_measurement="min",
                            mode=selector.NumberSelectorMode.SLIDER,
                        ),
                    ),
                }
            ),
            errors=_errors,
        )
