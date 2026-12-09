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
