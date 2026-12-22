# Copyright 2026 Avunu LLC (avu.nu)
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl.html).

from datetime import datetime, time, timedelta

from odoo.tests import HttpCase, new_test_user, tagged

from .common import no_lunch_calendar


@tagged("post_install", "-at_install")
class TestPayrollTreeUi(HttpCase):
    def test_review_and_correct_a_day(self):
        officer = new_test_user(
            self.env,
            login="payroll_tour_officer",
            password="Payroll-Tour-Officer-1!",
            groups="hr_attendance.group_hr_attendance_officer",
            tz="UTC",
        )
        # An officer sees only who they manage: nobody else's rows get in.
        employee = self.env["hr.employee"].create(
            {
                "name": "Pat Payroll",
                "resource_calendar_id": no_lunch_calendar(self.env).id,
                "attendance_manager_id": officer.id,
            }
        )
        Attendance = self.env["hr.attendance"].with_user(officer)
        monday = Attendance._pay_period_dates("last_week")[0]

        def at(hour, minute=0):
            return datetime.combine(monday, time(hour, minute))

        first = Attendance.create(
            {
                "employee_id": employee.id,
                "check_in": at(8),
                "check_out": at(12),
            }
        )
        Attendance.create(
            {
                "employee_id": employee.id,
                "check_in": at(13, 30),
                "check_out": at(17, 30),
            }
        )
        self.start_tour("/odoo", "payroll_hours_tree", login=officer.login)
        self.assertEqual(first.check_out, at(12) + timedelta(hours=1))
