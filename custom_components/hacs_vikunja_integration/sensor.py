"""Vikunja sensor platform."""
from __future__ import annotations

from datetime import timezone

from homeassistant.components.sensor import SensorEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity
from homeassistant.util import dt as dt_util

from .api import HacsVikunjaIntegrationApiClient
from .const import DOMAIN, CONF_TODO_PROJECTS
from .coordinator import VikunjaDataUpdateCoordinator
from .util import parse_vikunja_date
from . import selected_project_ids

PRIORITY_NAMES = {
    1: "low",
    2: "medium",
    3: "high",
    4: "urgent",
    5: "do now",
}


def _open_tasks(coordinator: VikunjaDataUpdateCoordinator) -> list[dict[str, any]]:
    """Return the project's open tasks."""
    if coordinator.data is None:
        return []
    return [task for task in coordinator.data if not task.get("done", False)]


def _task_attribute(task: dict[str, any]) -> dict[str, any]:
    """Build the attribute dict describing one task."""
    due = parse_vikunja_date(task.get("due_date"))
    result: dict[str, any] = {
        "task_id": str(task["id"]),
        "title": task["title"],
    }
    if due is not None:
        result["due_date"] = due.astimezone(timezone.utc).date().isoformat()
    if (priority := task.get("priority", 0)) > 0:
        result["priority"] = PRIORITY_NAMES.get(priority, priority)
    if labels := [label["title"] for label in task.get("labels", [])]:
        result["labels"] = labels
    return result


def _overdue_tasks(tasks: list[dict[str, any]]) -> list[dict[str, any]]:
    """Return the open tasks whose due date is in the past."""
    today = dt_util.now().date()
    overdue = []
    for task in tasks:
        due = parse_vikunja_date(task.get("due_date"))
        if due is not None and due.astimezone(timezone.utc).date() < today:
            overdue.append(task)
    return overdue


async def async_setup_entry(
    hass: HomeAssistant, entry: ConfigEntry, async_add_entities: AddEntitiesCallback
) -> None:
    """Set up the Vikunja sensor platform."""
    api: HacsVikunjaIntegrationApiClient = hass.data[DOMAIN][entry.entry_id]
    projects = await api.list_projects()
    todo_ids = selected_project_ids(entry, CONF_TODO_PROJECTS, projects)
    entities = []
    for project in projects:
        if str(project["id"]) not in todo_ids:
            continue
        coordinator = hass.data[DOMAIN][f"project_{project['id']}"]
        entities.append(
            VikunjaOpenTasksSensor(coordinator, project["title"], entry.entry_id, project["id"])
        )
        entities.append(
            VikunjaOverdueTasksSensor(coordinator, project["title"], entry.entry_id, project["id"])
        )
    async_add_entities(entities)


class VikunjaProjectSensor(
    CoordinatorEntity[VikunjaDataUpdateCoordinator], SensorEntity
):
    """Base class for per-project task count sensors."""

    _attr_has_entity_name = True

    def __init__(
        self,
        coordinator: VikunjaDataUpdateCoordinator,
        name: str,
        config_entry_id: str,
        project_id: str,
        suffix: str,
    ) -> None:
        """Initialize the sensor."""
        super().__init__(coordinator)
        self._attr_name = f"{name.capitalize()} {suffix}"
        self._attr_unique_id = f"{config_entry_id}-{project_id}-{suffix.replace(' ', '-')}"


class VikunjaOpenTasksSensor(VikunjaProjectSensor):
    """Number of open tasks in a Vikunja project."""

    _attr_icon = "mdi:format-list-checks"

    def __init__(self, *args, **kwargs) -> None:
        """Initialize the sensor."""
        super().__init__(*args, "open tasks", **kwargs)

    @property
    def native_value(self) -> int:
        """Return the number of open tasks."""
        return len(_open_tasks(self.coordinator))

    @property
    def extra_state_attributes(self) -> dict[str, any]:
        """Return details of the open tasks."""
        tasks = _open_tasks(self.coordinator)
        return {
            "due_today": sum(
                1
                for task in tasks
                if (due := parse_vikunja_date(task.get("due_date"))) is not None
                and due.astimezone(timezone.utc).date() == dt_util.now().date()
            ),
            "overdue": len(_overdue_tasks(tasks)),
            "tasks": [_task_attribute(task) for task in tasks],
        }


class VikunjaOverdueTasksSensor(VikunjaProjectSensor):
    """Number of overdue tasks in a Vikunja project."""

    _attr_icon = "mdi:clipboard-alert-outline"

    def __init__(self, *args, **kwargs) -> None:
        """Initialize the sensor."""
        super().__init__(*args, "overdue tasks", **kwargs)

    @property
    def native_value(self) -> int:
        """Return the number of overdue tasks."""
        return len(_overdue_tasks(_open_tasks(self.coordinator)))

    @property
    def extra_state_attributes(self) -> dict[str, any]:
        """Return details of the overdue tasks."""
        return {
            "tasks": [
                _task_attribute(task)
                for task in _overdue_tasks(_open_tasks(self.coordinator))
            ],
        }
