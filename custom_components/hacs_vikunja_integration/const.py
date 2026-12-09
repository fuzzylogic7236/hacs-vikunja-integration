"""Define constants."""
from logging import Logger, getLogger

LOGGER: Logger = getLogger(__package__)

NAME = "HACS Vikunja Integration"
DOMAIN = "hacs_vikunja_integration"
VERSION = "0.0.1"
CONF_API_URL = "api_url"
CONF_API_KEY = "api_key"
CONF_TODO_PROJECTS = "todo_projects"
CONF_CALENDAR_PROJECTS = "calendar_projects"
CONF_UPDATE_INTERVAL = "update_interval"

DEFAULT_UPDATE_INTERVAL = 5
MIN_UPDATE_INTERVAL = 1
MAX_UPDATE_INTERVAL = 60

SERVICE_CREATE_TASK = "create_task"
EVENT_TASK_DUE = f"{DOMAIN}_task_due"
