"""Vikunja platform."""
from __future__ import annotations

from datetime import date, datetime, timedelta
from typing import cast

from homeassistant.components.todo import (
    TodoItem,
    TodoItemStatus,
    TodoListEntity,
    TodoListEntityFeature,
)
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity
from homeassistant.util import dt as dt_util

from .api import HacsVikunjaIntegrationApiClient
from .const import DOMAIN, CONF_TODO_PROJECTS
from .coordinator import VikunjaDataUpdateCoordinator
from . import selected_project_ids

SCAN_INTERVAL = timedelta(minutes=15)


def _convert_todo_item(item: TodoItem) -> dict[str, any]:
    """Convert a TodoItem into a Vikunja task payload."""
    result: dict[str, any] = {
        "title": item.summary,
        "done": item.status == TodoItemStatus.COMPLETED,
    }
    if item.description is not None:
        result["description"] = item.description
    if (due := item.due) is not None:
        # due API field is a timestamp string, but with only date resolution
        if isinstance(due, datetime):
            result["due_date"] = due.isoformat()
        else:
            result["due_date"] = dt_util.start_of_local_day(due).isoformat()
    return result


def _convert_api_item(item: dict[str, str]) -> TodoItem:
    """Convert tasks API items into a TodoItem."""


    due: date | datetime | None = None
    due_str = item.get("due_date")
    if due_str and due_str != "0001-01-01T00:00:00Z": # due to vikunja response if no due date is set
        try:
            due = datetime.fromisoformat(due_str)
        except ValueError:
            due = None

    status = TodoItemStatus.COMPLETED if item.get("done", False) else TodoItemStatus.NEEDS_ACTION

    return TodoItem(
        summary=item["title"],
        uid=str(item["id"]),
        status=status,
        due=due,
        description=item.get("description"),
    )



async def async_setup_entry(
    hass: HomeAssistant, entry: ConfigEntry, async_add_entities: AddEntitiesCallback
) -> None:
    """Set up the Tasks todo platform."""
    api: HacsVikunjaIntegrationApiClient = hass.data[DOMAIN][entry.entry_id]
    projects = await api.list_projects()
    todo_ids = selected_project_ids(entry, CONF_TODO_PROJECTS, projects)
    async_add_entities(
        VikunjaTaskTodoListEntity(
            hass.data[DOMAIN][f"project_{project['id']}"],
            project["title"],
            entry.entry_id,
            project["id"],
        )
        for project in projects
        if str(project["id"]) in todo_ids
    )


class VikunjaTaskTodoListEntity(
    CoordinatorEntity[VikunjaDataUpdateCoordinator], TodoListEntity
):
    """A To-do List representation of the Shopping List."""

    _attr_has_entity_name = True
    _attr_supported_features = (
        TodoListEntityFeature.CREATE_TODO_ITEM
        | TodoListEntityFeature.UPDATE_TODO_ITEM
        | TodoListEntityFeature.DELETE_TODO_ITEM
        | TodoListEntityFeature.SET_DUE_DATE_ON_ITEM
        | TodoListEntityFeature.SET_DESCRIPTION_ON_ITEM
    )

    def __init__(
        self,
        coordinator: VikunjaDataUpdateCoordinator,
        name: str,
        config_entry_id: str,
        project_id: str,
    ) -> None:
        """Initialize LocalTodoListEntity."""
        super().__init__(coordinator)
        self._attr_name = name.capitalize()
        self._attr_unique_id = f"{config_entry_id}-{project_id}"
        self._project_id = project_id

    @property
    def project_id(self) -> str:
        """Return the Vikunja project id of this list."""
        return self._project_id

    @property
    def todo_items(self) -> list[TodoItem] | None:
        """Get the current set of To-do items."""
        if self.coordinator.data is None:
            return None
        return [_convert_api_item(item) for item in self.coordinator.data]

    async def async_update_todo_item(self, item: TodoItem) -> None:
        """Update a To-do item."""
        uid: str = cast(str, item.uid)
        payload = _convert_todo_item(item)
        # Vikunja's POST /tasks only updates fields present in the payload;
        # explicitly clear fields the user removed in Home Assistant.
        payload.setdefault("description", "")
        if "due_date" not in payload:
            payload["due_date"] = "0001-01-01T00:00:00Z"
        await self.coordinator.client.update_task(uid, payload)
        await self.coordinator.async_refresh()

    async def async_create_todo_item(self, item: TodoItem) -> None:
        """Add an item to the To-do list."""
        await self.coordinator.client.create_task(
            self._project_id,
            _convert_todo_item(item),
        )
        await self.coordinator.async_refresh()

    async def async_delete_todo_items(self, uids: list[str]) -> None:
        """Delete To-do items."""
        try:
            for uid in uids:
                await self.coordinator.client.delete_task(uid)
        finally:
            # Refresh even on partial failure so successful deletions
            # don't keep showing as current items.
            await self.coordinator.async_refresh()
