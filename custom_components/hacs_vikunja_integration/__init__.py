"""Initalization file."""
from __future__ import annotations

import voluptuous as vol

from homeassistant.components.todo import DOMAIN as TODO_DOMAIN
from homeassistant.config_entries import ConfigEntry, ConfigEntryState
from homeassistant.const import ATTR_ENTITY_ID, Platform
from homeassistant.core import HomeAssistant, ServiceCall
from homeassistant.exceptions import HomeAssistantError, ServiceValidationError
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.util import dt as dt_util

from .api import (
    HacsVikunjaIntegrationApiClient,
    HacsVikunjaIntegrationApiClientError,
)
from .const import (
    DOMAIN,
    CONF_API_URL,
    CONF_API_KEY,
    CONF_TODO_PROJECTS,
    CONF_CALENDAR_PROJECTS,
    CONF_UPDATE_INTERVAL,
    DEFAULT_UPDATE_INTERVAL,
    SERVICE_CREATE_TASK,
)
from .coordinator import VikunjaDataUpdateCoordinator

PLATFORMS: list[Platform] = [Platform.CALENDAR, Platform.SENSOR, Platform.TODO]

CREATE_TASK_SCHEMA = vol.Schema(
    {
        vol.Required(ATTR_ENTITY_ID): cv.entity_ids,
        vol.Required("title"): cv.string,
        vol.Optional("description"): cv.string,
        vol.Optional("due_date"): cv.date,
        vol.Optional("priority"): vol.All(vol.Coerce(int), vol.Range(min=0, max=5)),
        vol.Optional("labels"): cv.string,
    }
)


def selected_project_ids(entry: ConfigEntry, conf_key: str, projects: list[dict]) -> set[str]:
    """Return the project ids enabled for a platform.

    Falls back to all projects when the option has never been set.
    """
    all_ids = {str(project["id"]) for project in projects}
    selected = entry.options.get(conf_key)
    if selected is None:
        return all_ids
    # Ignore ids of projects that no longer exist
    return {str(project_id) for project_id in selected} & all_ids


async def _async_create_task(hass: HomeAssistant, call: ServiceCall) -> None:
    """Handle the create_task service call."""
    component = hass.data.get(TODO_DOMAIN)
    for entity_id in call.data[ATTR_ENTITY_ID]:
        entity = component.get_entity(entity_id) if component else None
        project_id = getattr(entity, "project_id", None)
        if entity is None or project_id is None:
            raise ServiceValidationError(
                f"{entity_id} is not a Vikunja to-do list entity"
            )

        task: dict[str, any] = {"title": call.data["title"], "done": False}
        if description := call.data.get("description"):
            task["description"] = description
        if due_date := call.data.get("due_date"):
            # The due API field is a timestamp with only date resolution
            task["due_date"] = dt_util.start_of_local_day(due_date).isoformat()
        if (priority := call.data.get("priority")) is not None:
            task["priority"] = priority

        client: HacsVikunjaIntegrationApiClient = entity.coordinator.client
        try:
            created = await client.create_task(project_id, task)
            if labels := call.data.get("labels"):
                await _async_attach_labels(client, created["id"], labels)
        except HacsVikunjaIntegrationApiClientError as exception:
            raise HomeAssistantError(
                f"Error creating task in project {project_id}: {exception}"
            ) from exception
        await entity.coordinator.async_refresh()


async def _async_attach_labels(
    client: HacsVikunjaIntegrationApiClient, task_id: int, labels: str
) -> None:
    """Attach comma-separated labels to a task, creating unknown labels."""
    existing = await client.list_labels()
    by_title = {label["title"].lower(): label["id"] for label in existing}
    for title in {title.strip() for title in labels.split(",") if title.strip()}:
        label_id = by_title.get(title.lower())
        if label_id is None:
            label_id = (await client.create_label(title))["id"]
            by_title[title.lower()] = label_id
        await client.add_label_to_task(task_id, label_id)


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Set up this integration using UI."""
    hass.data.setdefault(DOMAIN, {})
    client = HacsVikunjaIntegrationApiClient(
        api_url=entry.data[CONF_API_URL],
        api_key=entry.data[CONF_API_KEY],
        session=async_get_clientsession(hass),
    )

    # Fetch all projects from Vikunja
    projects = await client.list_projects()

    update_interval = entry.options.get(CONF_UPDATE_INTERVAL, DEFAULT_UPDATE_INTERVAL)

    # Create a coordinator for each project used by at least one platform
    synced_ids = selected_project_ids(
        entry, CONF_TODO_PROJECTS, projects
    ) | selected_project_ids(entry, CONF_CALENDAR_PROJECTS, projects)
    for project in projects:
        if str(project["id"]) not in synced_ids:
            continue
        coordinator = VikunjaDataUpdateCoordinator(
            hass=hass,
            client=client,
            project_id=project['id'],
            update_interval_minutes=update_interval,
        )
        await coordinator.async_config_entry_first_refresh()
        hass.data[DOMAIN][f"project_{project['id']}"] = coordinator


    hass.data[DOMAIN][entry.entry_id] = client

    if not hass.services.has_service(DOMAIN, SERVICE_CREATE_TASK):

        async def async_handle_create_task(call: ServiceCall) -> None:
            await _async_create_task(hass, call)

        hass.services.async_register(
            DOMAIN,
            SERVICE_CREATE_TASK,
            async_handle_create_task,
            schema=CREATE_TASK_SCHEMA,
        )

    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    entry.async_on_unload(entry.add_update_listener(async_reload_entry))

    return True


async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Handle removal of an entry."""
    if unloaded := await hass.config_entries.async_unload_platforms(entry, PLATFORMS):
        hass.data[DOMAIN].pop(entry.entry_id, None)
        for key in [key for key in hass.data[DOMAIN] if key.startswith("project_")]:
            hass.data[DOMAIN].pop(key)
        remaining = [
            config_entry
            for config_entry in hass.config_entries.async_entries(DOMAIN)
            if config_entry.state is ConfigEntryState.LOADED
            and config_entry.entry_id != entry.entry_id
        ]
        if not remaining:
            hass.services.async_remove(DOMAIN, SERVICE_CREATE_TASK)
    return unloaded


async def async_reload_entry(hass: HomeAssistant, entry: ConfigEntry) -> None:
    """Reload config entry."""
    await async_unload_entry(hass, entry)
    await async_setup_entry(hass, entry)
