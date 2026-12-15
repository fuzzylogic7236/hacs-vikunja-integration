![Logo](logo.png)

# Vikunja

A [Home Assistant](https://www.home-assistant.io) integration for [Vikunja](https://vikunja.io), distributed via HACS.

[![GitHub Release][releases-shield]][releases]
[![GitHub Activity][commits-shield]][commits]
[![License][license-shield]](LICENSE)


**This integration will set up the following platforms.**

Platform | Description
-- | --
`todo-List` | One list for every project in Vikunja the user has access to. Tasks can be created, edited, completed and deleted from Home Assistant.
`calendar` | One calendar for every project in Vikunja the user has access to. Tasks with a due date show up as all-day events on that date; tasks with a start date span from their start date to their due (or end) date. Completed tasks are prefixed with a checkmark.
`sensor` | Per project: an "open tasks" sensor and an "overdue tasks" sensor, each listing the matching tasks (with due date, priority and labels) as attributes.


## Installation

### Manual Installation

To manually install this integration, follow these steps:

1. Copy the contents of this repository into your custom components folder.

### Installation with HACS

To install this integration using HACS, follow these steps:

1. In the HACS UI, search for the project named "hacs-vikunja-integration" or install it via its Git URL.

## Configuration

Configuration for this integration is done through the user interface (UI).

1. Insert the URL of your Vikunja API instance into the API URL field. For example, `https://vikunja.tbd/api/v1`.

2. Generate an API key inside the Vikunja portal to authenticate the integration.

### Choosing which projects are synced

By default every project is synced both as a to-do list and as a calendar. To change this, open the integration's options (Settings > Devices & Services > Vikunja > Configure):

- **Projects synced as to-do lists** — the selected projects each get a to-do list entity.
- **Projects shown in the calendar** — the selected projects each get a calendar entity.

A project deselected in both lists is not synced at all.

The options dialog also lets you set the **update interval** (1–60 minutes, default 5) controlling how often tasks are polled from Vikunja.

## Actions

### `hacs_vikunja_integration.create_task`

Creates a task in the project of the targeted to-do list. Fields: `title` (required), `description`, `due_date`, `priority` (0–5), and `labels` (comma-separated; missing labels are created in Vikunja). Because it targets a to-do list entity, it works in automations, scripts, and voice assistants (expose a script to Assist).

```yaml
action: hacs_vikunja_integration.create_task
target:
  entity_id: todo.household
data:
  title: "Take out the trash"
  due_date: "{{ now().date() }}"
  priority: 3
  labels: "chores, home"
```

## Events

When an open task reaches its due date, the integration fires a `hacs_vikunja_integration_task_due` event (once per task, until it is completed or rescheduled). Event data: `task_id`, `project_id`, `title`, `due_date`, `overdue`.

Example notification automation:

```yaml
triggers:
  - trigger: event
    event_type: hacs_vikunja_integration_task_due
actions:
  - action: notify.notify
    data:
      title: "Task due: {{ trigger.event.data.title }}"
      message: "Due {{ trigger.event.data.due_date }}"
```


## Contributions are welcome!

If you want to contribute to this please read the [Contribution guidelines](CONTRIBUTING.md)

***

[commits-shield]: https://img.shields.io/github/commit-activity/y/craftoncu/hacs-vikunja-integration.svg?style=for-the-badge
[commits]: https://github.com/craftoncu/hacs-vikunja-integration/commits/main
[license-shield]: https://img.shields.io/github/license/craftoncu/hacs-vikunja-integration.svg?style=for-the-badge
[releases-shield]: https://img.shields.io/github/release/craftoncu/hacs-vikunja-integration.svg?style=for-the-badge
[releases]: https://github.com/craftoncu/hacs-vikunja-integration/releases
