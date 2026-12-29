<!-- odoo-nix:begin header -->

<div align="center">

<img src="payroll_hours/static/description/icon.png" width="80" alt="">

# Avunu payroll addons

Clocked hours and job time by pay period in Odoo Attendances

[![CI](https://github.com/Avunu/payroll-addons/actions/workflows/ci.yml/badge.svg?branch=18.0)](https://github.com/Avunu/payroll-addons/actions/workflows/ci.yml)
[![License: AGPL-3](https://img.shields.io/badge/license-AGPL--3-blue)](LICENSE)
[![Odoo 18.0](https://img.shields.io/badge/Odoo-18.0-blue)](https://github.com/odoo/odoo/tree/18.0)

</div>

<!-- odoo-nix:end header -->

## Overview

These addons add a **Payroll Hours** report to Odoo's Attendances app, for checking a pay period before running payroll.

<!-- odoo-nix:begin addons -->

## Addons

### [Payroll Hours](payroll_hours/README.md)

`payroll_hours`

**Attendances › Payroll Hours** totals each employee's clocked hours, for payroll, and
opens down to what happened in them. The menu is for Attendances officers, who see the
employees they manage.

### [Payroll Hours: Timesheets](payroll_hours_timesheet/README.md)

`payroll_hours_timesheet`

Puts timesheet entries in the **Attendances › Payroll Hours** tree. Each entry sits
inside the clocked period it was worked in, split where a break interrupts it, and every
row gains its hours _On jobs_ and _Off jobs_. Time on two jobs at once counts once.

<!-- odoo-nix:end addons -->

<!-- odoo-nix:begin installation -->

## Installation

In a project built with [odoo-nix](https://github.com/Avunu/odoo-nix):

```sh
odoo module add Avunu/payroll-addons 18.0-release
```

Anywhere else, clone the repository and add it to your `addons_path`:

```sh
git clone --branch 18.0-release https://github.com/Avunu/payroll-addons.git
```

Each addon is also a zip and a wheel on the [releases page](https://github.com/Avunu/payroll-addons/releases).

The addons build on others from [OCA/project](https://github.com/OCA/project). Each addon's `__manifest__.py` lists what it needs.

<!-- odoo-nix:end installation -->

<!-- odoo-nix:begin support -->

## Support

- Bug reports and questions: [GitHub issues](https://github.com/Avunu/payroll-addons/issues)
- E-mail: <mail@avu.nu>

<!-- odoo-nix:end support -->

<!-- odoo-nix:begin development -->

## Development

```sh
direnv allow         # or: nix develop --no-pure-eval
devenv up            # PostgreSQL, Odoo and Mailpit
odoo db provision    # a database with every addon here installed
odoo test payroll_hours
```

Pull requests go to `18.0`. The managed files, checks and release flow are described in the [standards documentation](https://docs.avunu.net/odoo-nix/docs/standards/).

<!-- odoo-nix:end development -->

<!-- odoo-nix:begin license -->

## License

AGPL-3, Copyright (c) Avunu LLC → [LICENSE](LICENSE)

<!-- odoo-nix:end license -->
