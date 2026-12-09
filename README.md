![Logo](logo.png)

# Hacs Vikunja Integration

[![GitHub Release][releases-shield]][releases]
[![GitHub Activity][commits-shield]][commits]
[![License][license-shield]](LICENSE)


**This integration will set up the following platforms.**

Platform | Description
-- | --
`todo-List` | One list for every project in Vikunja the user has access to. Tasks can be created, edited, completed and deleted from Home Assistant.
`calendar` | One calendar for every project in Vikunja the user has access to. Tasks with a due date show up as all-day events on that date; tasks with a start date span from their start date to their due (or end) date. Completed tasks are prefixed with a checkmark.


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

## Contributions are welcome!

If you want to contribute to this please read the [Contribution guidelines](CONTRIBUTING.md)

***

[commits-shield]: https://img.shields.io/github/commit-activity/y/craftoncu/hacs-vikunja-integration.svg?style=for-the-badge
[commits]: https://github.com/craftoncu/hacs-vikunja-integration/commits/main
[license-shield]: https://img.shields.io/github/license/craftoncu/hacs-vikunja-integration.svg?style=for-the-badge
[releases-shield]: https://img.shields.io/github/release/craftoncu/hacs-vikunja-integration.svg?style=for-the-badge
[releases]: https://github.com/craftoncu/hacs-vikunja-integration/releases
