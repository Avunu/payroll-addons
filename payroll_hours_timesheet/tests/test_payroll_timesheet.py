# Copyright 2026 Avunu LLC (avu.nu)
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl.html).

from datetime import datetime

from odoo.tests import TransactionCase, freeze_time, new_test_user
from odoo.tools.misc import get_lang

from odoo.addons.payroll_hours.tests.common import no_lunch_calendar, of_type


# A Wednesday. Times are UTC, as is the shop's day here.
@freeze_time("2026-01-14 20:00:00")
class TestPayrollTimesheet(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.env = cls.env(context=dict(cls.env.context, tz="UTC"))
        cls.employee = cls.env["hr.employee"].create(
            {
                "name": "Pat Payroll",
                "resource_calendar_id": no_lunch_calendar(cls.env).id,
            }
        )
        cls.project = cls.env["project.project"].create(
            {"name": "Shop Labor", "allow_timesheets": True}
        )
        cls.task = cls.env["project.task"].create(
            {"name": "Brakes", "project_id": cls.project.id}
        )
        cls.Attendance = cls.env["hr.attendance"]

    def _clock(self, start, end, day=5):
        return self.Attendance.create(
            {
                "employee_id": self.employee.id,
                "check_in": datetime(2026, 1, day, start),
                "check_out": end and datetime(2026, 1, day, end),
            }
        )

    def _work(self, start, hours, day=5, **values):
        return self.env["account.analytic.line"].create(
            {
                "name": "Pads",
                "project_id": self.project.id,
                "task_id": self.task.id,
                "employee_id": self.employee.id,
                "date_time": datetime(2026, 1, day, start),
                "unit_amount": hours,
                **values,
            }
        )

    def _tree(self, *domain, user=None):
        return self.Attendance.with_user(user or self.env.user).get_payroll_hours(
            [["employee_id", "=", self.employee.id], *domain]
        )

    def test_entry_inside_a_period(self):
        self._clock(8, 12)
        line = self._work(9, 2)
        tree = self._tree()
        self.assertTrue(tree["has_entries"])
        [period] = of_type(tree, "period")
        [entry] = period["children"]
        self.assertEqual(entry["label"], "Shop Labor · Brakes · Pads")
        self.assertEqual((entry["start"].hour, entry["end"].hour), (9, 11))
        self.assertEqual(entry["res_id"], line.id)
        self.assertEqual(entry["flags"], [])
        for row in (period, tree["rows"][0], tree["total"]):
            self.assertAlmostEqual(row["clocked_hours"], 4)
            self.assertAlmostEqual(row["job_hours"], 2)
            self.assertAlmostEqual(row["off_job_hours"], 2)

    def test_entry_across_a_break(self):
        self._clock(8, 12)
        self._clock(13, 17)
        self._work(11, 4)
        tree = self._tree()
        [day] = of_type(tree, "day")
        self.assertEqual(
            [(row["type"], row["flags"]) for row in day["children"]],
            [("period", []), ("break", []), ("entry", ["outside"]), ("period", [])],
        )
        self.assertEqual(
            [round(row["job_hours"], 2) for row in of_type(tree, "entry")], [1, 1, 2]
        )
        self.assertAlmostEqual(day["job_hours"], 4)
        self.assertEqual(tree["rows"][0]["flags"], ["outside"])

    def test_a_few_seconds_are_not_outside(self):
        self._clock(8, 12)
        self._work(8, 4, date_time=datetime(2026, 1, 5, 7, 59, 30))
        tree = self._tree()
        self.assertEqual(len(of_type(tree, "entry")), 1)
        self.assertEqual(tree["total"]["flags"], [])

    def test_overlap_counts_once(self):
        self._clock(8, 12)
        self._work(8, 2)
        self._work(9, 2)
        [period] = of_type(self._tree(), "period")
        self.assertEqual(len(period["children"]), 2)
        self.assertAlmostEqual(period["job_hours"], 3)
        self.assertAlmostEqual(period["off_job_hours"], 1)

    def test_day_without_a_clock_in(self):
        get_lang(self.env).week_start = "1"
        self._clock(8, 12, day=6)
        # Before the only day clocked, inside the pay period.
        self._work(9, 2)
        # Outside the pay period.
        self._work(9, 2, day=13)
        tree = self._tree(["pay_period", "=", "last_week"])
        days = of_type(tree, "day")
        self.assertEqual([day["flags"] for day in days], [["unclocked"], []])
        self.assertAlmostEqual(days[0]["job_hours"], 2)
        self.assertEqual(days[0]["clocked_hours"], 0)
        self.assertEqual(days[0]["children"][0]["flags"], [])

    def test_day_filtered_out_is_not_unclocked(self):
        for day in (5, 6, 7):
            self._clock(8, 12, day=day)
            self._work(9, 2, day=day)
        tree = self._tree(["check_in", "!=", "2026-01-06 08:00:00"])
        self.assertEqual(len(of_type(tree, "day")), 2)
        self.assertEqual(tree["total"]["flags"], [])

    def test_running_timer(self):
        self._clock(8, None, day=14)
        self._work(9, 0, day=14)
        [period] = of_type(self._tree(), "period")
        [entry] = period["children"]
        self.assertEqual(entry["flags"], ["running"])
        self.assertFalse(entry["end"])
        self.assertEqual(period["job_hours"], 0)

    def test_entry_without_times(self):
        self._clock(8, 12)
        line = self._work(9, 1.5)
        line.date_time = False
        [day] = of_type(self._tree(), "day")
        self.assertEqual([row["type"] for row in day["children"]], ["period", "entry"])
        self.assertEqual(day["children"][1]["flags"], ["no_times"])
        self.assertAlmostEqual(day["job_hours"], 1.5)

    def test_officer_without_timesheet_rights(self):
        officer = new_test_user(
            self.env,
            "payroll_officer",
            groups="hr_attendance.group_hr_attendance_officer",
        )
        self.employee.attendance_manager_id = officer
        self._clock(8, 12)
        self._work(9, 2)
        [entry] = of_type(self._tree(user=officer), "entry")
        self.assertIn("Brakes", entry["label"])
        self.assertFalse(entry["res_id"])

    def test_queries_do_not_grow_with_days(self):
        def count():
            self.env.flush_all()
            self.env.invalidate_all()
            before = self.env.cr.sql_log_count
            self._tree()
            return self.env.cr.sql_log_count - before

        self._clock(8, 12)
        self._work(9, 2)
        self._tree()
        one_day = count()
        for day in (6, 7, 8, 9):
            self._clock(8, 12, day=day)
            self._work(9, 2, day=day)
        self.assertLessEqual(count(), one_day)
