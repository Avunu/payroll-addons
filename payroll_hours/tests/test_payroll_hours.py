# Copyright 2026 Avunu LLC (avu.nu)
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl.html).

from datetime import datetime

from odoo.tests import TransactionCase, freeze_time
from odoo.tools.misc import get_lang


# A Wednesday, mid-afternoon in New York.
@freeze_time("2026-01-14 20:00:00")
class TestPayrollHours(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.env = cls.env(context=dict(cls.env.context, tz="America/New_York"))
        cls.employee = cls.env["hr.employee"].create({"name": "Pat Payroll"})
        cls.Attendance = cls.env["hr.attendance"]

    def _clocked(self, check_in):
        """Two hours from check_in, a naive UTC time as Odoo stores it."""
        return self.Attendance.create(
            {
                "employee_id": self.employee.id,
                "check_in": check_in,
                "check_out": check_in.replace(hour=check_in.hour + 2),
            }
        )

    def _in(self, period):
        return self.Attendance.search(
            [("employee_id", "=", self.employee.id), ("pay_period", "=", period)]
        )

    def test_weeks_follow_the_language_week_start(self):
        # Sunday Jan 11, 10:00 in New York.
        sunday = self._clocked(datetime(2026, 1, 11, 15))
        get_lang(self.env).week_start = "1"
        self.assertEqual(self._in("last_week"), sunday)
        self.assertFalse(self._in("this_week"))
        get_lang(self.env).week_start = "7"
        self.assertEqual(self._in("this_week"), sunday)
        self.assertFalse(self._in("last_week"))

    def test_bounds_are_local_days(self):
        get_lang(self.env).week_start = "1"
        # Sunday Jan 4, 22:00 in New York: already Monday Jan 5 in UTC, but
        # the week before last for the shop.
        late_sunday = self._clocked(datetime(2026, 1, 5, 3))
        monday = self._clocked(datetime(2026, 1, 5, 14))
        self.assertEqual(self._in("last_week"), monday)
        self.assertEqual(self._in("last_two_weeks"), late_sunday | monday)

    def test_months(self):
        december = self._clocked(datetime(2025, 12, 20, 14))
        early_december = self._clocked(datetime(2025, 12, 10, 14))
        january = self._clocked(datetime(2026, 1, 2, 14))
        # On the 14th, the last finished half is December 16th to 31st.
        self.assertEqual(self._in("last_half_month"), december)
        self.assertEqual(self._in("last_month"), december | early_december)
        self.assertEqual(self._in("this_month"), january)

    def test_screen_opens_on_last_week(self):
        action = self.env.ref("payroll_hours.hr_attendance_payroll_action")
        self.assertIn("search_default_pay_last_week", action.context)
        for view in ("pivot", "list"):
            self.Attendance.get_view(
                self.env.ref(f"payroll_hours.hr_attendance_payroll_view_{view}").id,
                view,
            )
