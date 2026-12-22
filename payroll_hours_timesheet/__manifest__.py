# Copyright 2026 Avunu LLC (avu.nu)
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl.html).
{
    "name": "Payroll Hours: Timesheets",
    "summary": "The jobs worked on, in the Payroll Hours tree: each timesheet entry "
    "inside the clocked period it was worked in, and time outside the clock flagged",
    "version": "18.0.1.0.0",
    "category": "Human Resources/Attendances",
    "author": "Avunu LLC",
    "website": "https://github.com/Avunu/payroll-addons",
    "license": "AGPL-3",
    "depends": [
        "payroll_hours",
        # account.analytic.line.date_time and date_time_end
        "project_timesheet_time_control",
    ],
    "installable": True,
    "auto_install": True,
}
