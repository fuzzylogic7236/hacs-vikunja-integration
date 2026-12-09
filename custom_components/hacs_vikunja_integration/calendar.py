"""Vikunja calendar platform."""
from __future__ import annotations

from datetime import datetime, timedelta, timezone

from homeassistant.components.calendar import CalendarEntity, CalendarEvent
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity
from homeassistant.util import dt as dt_util

from .api import HacsVikunjaIntegrationApiClient
from .const import DOMAIN, CONF_CALENDAR_PROJECTS
from .coordinator import VikunjaDataUpdateCoordinator
from . import selected_project_ids

# Vikunja returns this value when a date field is not set
ZERO_DATE_PREFIX = "0001-01-01"


def _parse_vikunja_date(value: str | None) -> datetime | None:
    """Parse a Vikunja date string, treating unset (zero) dates as None."""
    if not value or value.startswith(ZERO_DATE_PREFIX):
        return None
    try:
        return datetime.fromisoformat(value)
    except ValueError:
        return None


def _convert_api_item(item: dict[str, any]) -> CalendarEvent | None:
    """Convert a task API item into an all-day CalendarEvent.

    Tasks without any start/due/end date have no calendar representation.
    A task with a start date spans from its start to its due (or end) date,
    otherwise it appears as a single all-day event on its due (or end) date.
    """
    start = (
        _parse_vikunja_date(item.get("start_date"))
        or _parse_vikunja_date(item.get("due_date"))
        or _parse_vikunja_date(item.get("end_date"))
    )
    if start is None:
        return None
    end = (
        _parse_vikunja_date(item.get("due_date"))
        or _parse_vikunja_date(item.get("end_date"))
        or start
    )

    # Vikunja date fields have date resolution and are stored at midnight UTC;
    # take the UTC date so the event lands on the same day in every timezone
    start_date = start.astimezone(timezone.utc).date()
    end_date = end.astimezone(timezone.utc).date()
    if end_date < start_date:
        end_date = start_date

    summary = item["title"]
    if item.get("done", False):
        summary = f"✓ {summary}"

    return CalendarEvent(
        summary=summary,
        start=start_date,
        # All-day event end dates are exclusive
        end=end_date + timedelta(days=1),
        description=item.get("description") or None,
        uid=str(item["id"]),
    )


async def async_setup_entry(
    hass: HomeAssistant, entry: ConfigEntry, async_add_entities: AddEntitiesCallback
) -> None:
    """Set up the Vikunja calendar platform."""
    api: HacsVikunjaIntegrationApiClient = hass.data[DOMAIN][entry.entry_id]
    projects = await api.list_projects()
    calendar_ids = selected_project_ids(entry, CONF_CALENDAR_PROJECTS, projects)
    async_add_entities(
        VikunjaTaskCalendarEntity(
            hass.data[DOMAIN][f"project_{project['id']}"],
            project["title"],
            entry.entry_id,
            project["id"],
        )
        for project in projects
        if str(project["id"]) in calendar_ids
    )


class VikunjaTaskCalendarEntity(
    CoordinatorEntity[VikunjaDataUpdateCoordinator], CalendarEntity
):
    """A calendar showing the dated tasks of one Vikunja project."""

    _attr_has_entity_name = True

    def __init__(
        self,
        coordinator: VikunjaDataUpdateCoordinator,
        name: str,
        config_entry_id: str,
        project_id: str,
    ) -> None:
        """Initialize the calendar entity."""
        super().__init__(coordinator)
        self._attr_name = name.capitalize()
        self._attr_unique_id = f"{config_entry_id}-{project_id}-calendar"

    @property
    def event(self) -> CalendarEvent | None:
        """Return the current or next upcoming event."""
        today = dt_util.now().date()
        events = self._events()
        for event in events:
            if event.start <= today < event.end:
                return event
        for event in events:
            if event.start >= today:
                return event
        return None

    async def async_get_events(
        self,
        hass: HomeAssistant,
        start_date: datetime,
        end_date: datetime,
    ) -> list[CalendarEvent]:
        """Return calendar events within a datetime range."""
        start = dt_util.as_local(start_date).date()
        end = dt_util.as_local(end_date).date()
        return [
            event
            for event in self._events()
            if event.start <= end and event.end > start
        ]

    def _events(self) -> list[CalendarEvent]:
        """Convert all coordinator tasks into sorted calendar events."""
        if self.coordinator.data is None:
            return []
        events = [
            event
            for item in self.coordinator.data
            if (event := _convert_api_item(item)) is not None
        ]
        events.sort(key=lambda event: event.start)
        return events
