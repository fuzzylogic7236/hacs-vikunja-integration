"""Define data handling inside home assistant."""
from __future__ import annotations

from datetime import timedelta, timezone

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.update_coordinator import (
    DataUpdateCoordinator,
    UpdateFailed,
)
from homeassistant.exceptions import ConfigEntryAuthFailed
from homeassistant.util import dt as dt_util

from .api import (
    HacsVikunjaIntegrationApiClient,
    HacsVikunjaIntegrationApiClientAuthenticationError,
    HacsVikunjaIntegrationApiClientError,
)
from .const import LOGGER, EVENT_TASK_DUE
from .util import parse_vikunja_date


class VikunjaDataUpdateCoordinator(DataUpdateCoordinator):
    """Class to manage fetching data from the Vikunja API."""

    config_entry: ConfigEntry

    def __init__(
        self,
        hass: HomeAssistant,
        client: HacsVikunjaIntegrationApiClient,
        project_id: str,
        update_interval_minutes: int,
    ) -> None:
        """Initialize."""
        self.client = client
        self._project_id = project_id
        self._notified_due_tasks: set[str] = set()
        super().__init__(
            hass=hass,
            logger=LOGGER,
            name=f"Vikunja Tasks {project_id}",
            update_interval=timedelta(minutes=update_interval_minutes),
        )

    async def _async_update_data(self) -> list[dict[str, any]]:
        """Update data via Vikunja API."""
        try:
            tasks = await self.client.list_tasks(self._project_id)
        except HacsVikunjaIntegrationApiClientAuthenticationError as exception:
            raise ConfigEntryAuthFailed(exception) from exception
        except HacsVikunjaIntegrationApiClientError as exception:
            raise UpdateFailed(exception) from exception
        self._fire_due_events(tasks)
        return tasks

    def _fire_due_events(self, tasks: list[dict[str, any]]) -> None:
        """Fire an event for each open task that has come due.

        Each task only triggers once until its due date moves into the
        future again (or it is completed).
        """
        today = dt_util.now().date()
        for task in tasks:
            task_id = str(task["id"])
            due = parse_vikunja_date(task.get("due_date"))
            if task.get("done", False) or due is None or due.astimezone(timezone.utc).date() > today:
                self._notified_due_tasks.discard(task_id)
                continue
            if task_id in self._notified_due_tasks:
                continue
            self._notified_due_tasks.add(task_id)
            due_date = due.astimezone(timezone.utc).date()
            self.hass.bus.async_fire(
                EVENT_TASK_DUE,
                {
                    "task_id": task_id,
                    "project_id": str(self._project_id),
                    "title": task["title"],
                    "due_date": due_date.isoformat(),
                    "overdue": due_date < today,
                },
            )
