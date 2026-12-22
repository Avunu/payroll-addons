# Copyright 2026 Avunu LLC (avu.nu)
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl.html).

from datetime import datetime

from odoo.exceptions import AccessError
from odoo.tests import TransactionCase, freeze_time, new_test_user
from odoo.tools.misc import get_lang

from ..models.hr_attendance import PAY_PERIODS
from .common import no_lunch_calendar, of_type


# A Wednesday, mid-afternoon in New York.
@freeze_time("2026-01-14 20:00:00")
class TestPayrollTree(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.env = cls.env(context=dict(cls.env.context, tz="America/New_York"))
        cls.calendar = no_lunch_calendar(cls.env)
        cls.pat, cls.sam = cls.env["hr.employee"].create(
            [
                {"name": "Pat Payroll", "resource_calendar_id": cls.calendar.id},
                {"name": "Sam Shop", "resource_calendar_id": cls.calendar.id},
            ]
        )
        cls.Attendance = cls.env["hr.attendance"]

    def _clock(self, check_in, check_out, employee=None):
        """A period between two naive UTC times, five hours ahead of the shop."""
        return self.Attendance.create(
            {
                "employee_id": (employee or self.pat).id,
                "check_in": check_in,
                "check_out": check_out,
            }
        )

    def _tree(self, *domain, group_by="employee", employees=None):
        employees = employees or self.pat | self.sam
        return self.Attendance.get_payroll_hours(
            [["employee_id", "in", employees.ids], *domain], group_by
        )

    def test_totals_are_the_pivots(self):
        get_lang(self.env).week_start = "1"
        for day in (2, 5, 6, 12, 13):
            self._clock(datetime(2026, 1, day, 13), datetime(2026, 1, day, 17, 20))
            self._clock(
                datetime(2026, 1, day, 14), datetime(2026, 1, day, 21, 7), self.sam
            )
        self._clock(datetime(2025, 12, 20, 13), datetime(2025, 12, 20, 17))
        for period, _label in PAY_PERIODS:
            leaf = ["pay_period", "=", period]
            [[hours]] = self.Attendance._read_group(
                [("employee_id", "in", (self.pat | self.sam).ids), tuple(leaf)],
                [],
                ["worked_hours:sum"],
            )
            self.assertTrue(hours, period)
            for group_by in ("employee", "day"):
                tree = self._tree(leaf, group_by=group_by)
                self.assertAlmostEqual(tree["total"]["clocked_hours"], hours)

    def test_nesting(self):
        get_lang(self.env).week_start = "1"
        # Sunday Jan 4, 22:00 in New York, already Monday in UTC.
        self._clock(datetime(2026, 1, 5, 3), datetime(2026, 1, 5, 4))
        self._clock(datetime(2026, 1, 5, 13), datetime(2026, 1, 5, 15), self.sam)
        self._clock(datetime(2026, 1, 5, 13), datetime(2026, 1, 5, 16))
        tree = self._tree()
        self.assertEqual(tree["tz"], "America/New_York")
        self.assertEqual(
            [row["label"] for row in tree["rows"]], ["Pat Payroll", "Sam Shop"]
        )
        weeks = tree["rows"][0]["children"]
        self.assertEqual([week["clocked_hours"] for week in weeks], [1, 3])
        self.assertEqual(
            [day["label"] for week in weeks for day in week["children"]],
            ["Sun, Jan 4", "Mon, Jan 5"],
        )
        get_lang(self.env).week_start = "7"
        self.assertEqual(len(self._tree()["rows"][0]["children"]), 1)

        by_day = self._tree(group_by="day")["rows"]
        self.assertEqual(
            [row["label"] for row in by_day], ["Sunday, January 4", "Monday, January 5"]
        )
        self.assertEqual(
            [(row["label"], row["clocked_hours"]) for row in by_day[1]["children"]],
            [("Pat Payroll", 3), ("Sam Shop", 2)],
        )

    def test_break_between_periods(self):
        self._clock(datetime(2026, 1, 5, 13), datetime(2026, 1, 5, 17))
        self._clock(datetime(2026, 1, 5, 17, 30), datetime(2026, 1, 5, 21, 30))
        self._clock(datetime(2026, 1, 6, 13), datetime(2026, 1, 6, 17))
        tree = self._tree()
        first, second = of_type(tree, "day")
        self.assertEqual(
            [row["type"] for row in first["children"]], ["period", "break", "period"]
        )
        pause = first["children"][1]
        self.assertEqual(pause["start"], datetime(2026, 1, 5, 17))
        self.assertEqual(pause["end"], datetime(2026, 1, 5, 17, 30))
        self.assertEqual(pause["hours"], 0.5)
        self.assertEqual(first["clocked_hours"], 8)
        # Overnight is not a break.
        self.assertEqual([row["type"] for row in second["children"]], ["period"])

    def test_filter_makes_no_break_of_a_hidden_period(self):
        for start, end in ((13, 15), (16, 18), (19, 21)):
            self._clock(datetime(2026, 1, 5, start), datetime(2026, 1, 5, end))
        tree = self._tree(["check_in", "!=", "2026-01-05 16:00:00"])
        self.assertEqual(len(of_type(tree, "period")), 2)
        self.assertEqual([row["hours"] for row in of_type(tree, "break")], [1, 1])
        self.assertEqual(tree["total"]["clocked_hours"], 4)

    def test_scheduled_lunch(self):
        self.calendar.write(
            {
                "flexible_hours": False,
                "attendance_ids": [
                    (5, 0, 0),
                    *(
                        (
                            0,
                            0,
                            {
                                "name": part,
                                "dayofweek": "0",
                                "day_period": part,
                                "hour_from": start,
                                "hour_to": end,
                            },
                        )
                        for part, start, end in (
                            ("morning", 13, 17),
                            ("lunch", 17, 18),
                            ("afternoon", 18, 22),
                        )
                    ),
                ],
            }
        )
        self._clock(datetime(2026, 1, 5, 13), datetime(2026, 1, 5, 22))
        tree = self._tree()
        [lunch] = of_type(tree, "lunch")
        self.assertAlmostEqual(lunch["hours"], 1)
        self.assertAlmostEqual(tree["total"]["clocked_hours"], 8)

    def test_still_clocked_in(self):
        self._clock(datetime(2026, 1, 14, 13), False)
        tree = self._tree()
        for row_type in ("employee", "week", "day", "period"):
            [row] = of_type(tree, row_type)
            self.assertEqual(row["flags"], ["open"])
            self.assertEqual(row["clocked_hours"], 0)

    def test_nothing_found(self):
        tree = self._tree()
        self.assertEqual(tree["rows"], [])
        self.assertEqual(tree["total"]["clocked_hours"], 0)

    def test_access(self):
        self._clock(datetime(2026, 1, 5, 13), datetime(2026, 1, 5, 17))
        self._clock(datetime(2026, 1, 5, 13), datetime(2026, 1, 5, 17), self.sam)
        user = new_test_user(self.env, "payroll_user", groups="base.group_user")
        with self.assertRaises(AccessError):
            self.Attendance.with_user(user).get_payroll_hours([])
        officer = new_test_user(
            self.env,
            "payroll_officer",
            groups="hr_attendance.group_hr_attendance_officer",
        )
        self.pat.attendance_manager_id = officer
        tree = self.Attendance.with_user(officer).get_payroll_hours([])
        self.assertEqual([row["label"] for row in tree["rows"]], ["Pat Payroll"])
