# Copyright 2026 Avunu LLC (avu.nu)
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl.html).
{
    "name": "Payroll Hours",
    "summary": "Attendances > Payroll Hours: each employee's clocked hours by week "
    "and pay period, down to each day's clock-ins and breaks",
    "version": "18.0.1.0.0",
    "category": "Human Resources/Attendances",
    "author": "Avunu LLC",
    "website": "https://github.com/Avunu/payroll-addons",
    "license": "AGPL-3",
    "depends": ["hr_attendance"],
    "data": [
        "views/hr_attendance_views.xml",
    ],
    "assets": {
        "web.assets_backend": [
            "payroll_hours/static/src/views/payroll_hours/*",
        ],
        "web.assets_tests": [
            "payroll_hours/static/tests/tours/*.js",
        ],
    },
    "installable": True,
}
