// Copyright 2026 Avunu LLC (avu.nu)
// License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl.html).

import {registry} from "@web/core/registry";

const row = (type, text) => `.o_payroll_${type}` + (text ? `:contains('${text}')` : "");
const toggle = (type, text) => ({
    trigger: `${row(type, text)} .o_payroll_toggle[aria-expanded='false']`,
    run: "click",
});

registry.category("web_tour.tours").add("payroll_hours_tree", {
    url: "/odoo/action-payroll_hours.hr_attendance_payroll_action",
    steps: () => [
        {
            content: "Opens closed, with the employee's total",
            trigger: `${row("employee", "Pat Payroll")} .o_payroll_clocked:contains('8:00')`,
        },
        toggle("employee", "Pat Payroll"),
        toggle("week", "Week of"),
        toggle("day"),
        {
            content: "The day's break, between its two clocked periods",
            trigger: `${row("break", "Break")}:contains('(1:30)')`,
        },
        {
            content: "Open the first period",
            trigger: ".o_payroll_period:first .o_payroll_open",
            run: "click",
        },
        {
            content: "Correct its clock-out, an hour later",
            trigger: ".modal .o_field_widget[name='check_out'] input",
            // The test dates its data from today: only the hour is known here.
            run: (helpers) =>
                helpers.edit(helpers.anchor.value.replace("12:00", "13:00")),
        },
        {
            trigger: ".modal .o_form_button_save",
            run: "click",
        },
        {
            content: "The totals follow, and the rows are still open",
            trigger: `body:not(:has(.modal)) ${row("employee", "Pat Payroll")} .o_payroll_clocked:contains('9:00')`,
        },
        {
            trigger: ".o_payroll_period:first",
        },
        {
            content: "Group by day",
            trigger: "[data-group-by='day']",
            run: "click",
        },
        {
            trigger: "tbody tr:first.o_payroll_day .o_payroll_clocked:contains('9:00')",
        },
        toggle("day"),
        {
            trigger: row("employee", "Pat Payroll"),
        },
        {
            content: "Over to the pivot and back: still by day, still open",
            trigger: ".o_switch_view.o_pivot",
            run: "click",
        },
        {
            trigger: ".o_pivot_view .o_pivot table",
        },
        {
            trigger: ".o_switch_view.o_list",
            run: "click",
        },
        {
            trigger: row("employee", "Pat Payroll"),
        },
    ],
});
