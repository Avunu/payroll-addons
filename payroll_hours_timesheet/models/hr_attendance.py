# Copyright 2026 Avunu LLC (avu.nu)
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl.html).

from collections import defaultdict
from datetime import timedelta

from odoo import api, models

from odoo.addons.payroll_hours.models.hr_attendance_payroll import PayrollEntry


class HrAttendance(models.Model):
    _inherit = "hr.attendance"

    @api.model
    def _payroll_entries(self, employees, start, end):
        AAL = self.env["account.analytic.line"]
        # sudo: an Attendances officer often has no Timesheets rights. The
        # employees come from the attendances they were allowed to find, and
        # that is the boundary.
        lines = AAL.sudo().search(
            [
                ("employee_id", "in", employees.ids),
                ("company_id", "in", self.env.companies.ids),
                ("project_id", "!=", False),
                "|",
                "&",
                # date_time_end isn't usefully searchable: look a day further
                # back, and compare the ends below.
                ("date_time", ">", start - timedelta(days=1)),
                ("date_time", "<", end),
                "&",
                ("date_time", "=", False),
                "&",
                ("date", ">=", self._payroll_day(start)),
                ("date", "<", self._payroll_day(end)),
            ],
            order="date_time, id",
        )
        openable = set()
        if AAL.has_access("read"):
            openable = set(lines.sudo(False)._filtered_access("read").ids)
        view = self.env.ref("hr_timesheet.timesheet_view_form_user")
        entries = defaultdict(list)
        for line in lines:
            line_start, line_end = line.date_time, line.date_time_end
            running = line_start and not line.unit_amount
            if not running and not (line_start and line_end and line_end > line_start):
                line_start = line_end = None
            elif line_end and line_end <= start:
                continue
            entries[line.employee_id.id].append(
                PayrollEntry(
                    id=line.id,
                    label=self._payroll_entry_label(line),
                    hours=line.unit_amount,
                    date=line.date,
                    start=line_start or None,
                    end=None if running else line_end,
                    res_model=line._name,
                    res_id=line.id if line.id in openable else None,
                    view_id=view.id,
                )
            )
        return entries

    @api.model
    def _payroll_entry_label(self, line):
        """What an entry was worked on. ``line`` is in sudo."""
        # "/" is what hr_timesheet writes for no description.
        description = line.name if line.name != "/" else ""
        parts = (line.project_id.name, line.task_id.name, description)
        return " · ".join(part for part in parts if part)
