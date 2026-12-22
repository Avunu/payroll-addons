# Copyright 2026 Avunu LLC (avu.nu)
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl.html).

from collections import defaultdict
from dataclasses import dataclass
from datetime import date, datetime, timedelta

from odoo import api, fields, models
from odoo.exceptions import AccessError
from odoo.tools.misc import format_date

from odoo.addons.resource.models.utils import Intervals, sum_intervals

# Clocking in and starting a job are two taps: less than this between them is
# not time outside the clock, nor off a job.
SLIVER = timedelta(minutes=1)

# What a row's ancestors show too, so a collapsed row still says look inside.
ROLLED_UP_FLAGS = {"open", "outside", "unclocked"}


@dataclass(frozen=True)
class PayrollEntry:
    """Time an employee recorded on a job, for the tree to place in their day.

    ``start`` and ``end`` are naive UTC. A running timer has a start and no
    end; an entry whose times aren't known has neither, only its ``date``.
    """

    id: int
    label: str
    hours: float
    date: date
    start: datetime | None = None
    end: datetime | None = None
    res_model: str | None = None
    # Only when the user may open it.
    res_id: int | None = None
    view_id: int | None = None

    @property
    def running(self):
        return bool(self.start and not self.end)


class HrAttendance(models.Model):
    """The Payroll Hours tree: employees, weeks and days down to each day's
    timeline of clocked periods, the breaks between them and, with an addon
    that knows of any, the jobs worked on."""

    _inherit = "hr.attendance"  # pylint: disable=consider-merging-classes-inherited

    @api.model
    def get_payroll_hours(self, domain, group_by="employee"):
        """The tree for the attendances a search finds.

        ``group_by`` is "employee" (employee, week, day) or "day" (day,
        employee). Hours are the attendances' own ``worked_hours``, so the
        totals are those of the pivot. The attendances are searched with the
        user's rights: an officer sees the employees they manage.
        """
        if not self.env.user.has_group("hr_attendance.group_hr_attendance_officer"):
            raise AccessError(
                self.env._("Payroll Hours is for Attendances officers only.")
            )
        shown = self.search(domain, order="check_in, id")
        days, has_entries = self._payroll_days(shown, domain)
        if group_by == "day":
            rows = self._payroll_rows_by_day(days)
        else:
            rows = self._payroll_rows_by_employee(days)
        return {
            "tz": self._payroll_tz().zone,
            "has_entries": has_entries,
            "rows": rows,
            "total": self._payroll_row("total", "total", "", children=rows),
        }

    # ------------------------------------------------------------------
    # Hook
    # ------------------------------------------------------------------

    @api.model
    def _payroll_entries(self, employees, start, end):
        """The time these employees recorded on jobs between two naive UTC
        moments, as ``{employee id: [PayrollEntry]}``. None when nothing
        installed records any: the tree then has no job columns."""
        return None

    # ------------------------------------------------------------------
    # Days
    # ------------------------------------------------------------------

    @api.model
    def _payroll_days(self, shown, domain):
        """``{(employee, date): day row}`` for the attendances shown, and
        whether anything installed records job time."""
        if not shown:
            return {}, False
        shown_days = defaultdict(self.browse)
        for attendance in shown:
            key = (attendance.employee_id, self._payroll_day(attendance.check_in))
            shown_days[key] |= attendance
        first, last = self._payroll_range(domain, [day for _emp, day in shown_days])
        start = self._payroll_day_start(first)
        end = self._payroll_day_start(last + timedelta(days=1))
        # Every period of these employees, not only those the search found: a
        # filter that hides one must not make a break of it, or have its jobs
        # read as time outside the clock.
        clocked = shown | self.search(
            [
                ("employee_id", "in", shown.employee_id.ids),
                ("check_in", "<", end),
                "|",
                ("check_out", "=", False),
                ("check_out", ">", start),
            ]
        )
        clocked = clocked.sorted(lambda att: (att.check_in, att.id))
        entries = self._payroll_entries(shown.employee_id, start, end)
        days = {}
        for employee in shown.employee_id:
            periods = clocked.filtered(lambda att, emp=employee: att.employee_id == emp)
            placed, loose = self._payroll_place_entries(
                periods, (entries or {}).get(employee.id, [])
            )
            by_day = defaultdict(self.browse)
            for period in periods:
                by_day[self._payroll_day(period.check_in)] |= period
            for day, day_periods in by_day.items():
                if (employee, day) in shown_days:
                    days[employee, day] = self._payroll_day_row(
                        employee,
                        day,
                        day_periods,
                        shown_days[employee, day],
                        placed,
                        loose.get(day, []),
                    )
            for day, segments in loose.items():
                # Nothing clocked at all, rather than clocked and filtered out.
                if day not in by_day and first <= day <= last:
                    days[employee, day] = self._payroll_day_row(
                        employee, day, self.browse(), self.browse(), {}, segments
                    )
        return days, entries is not None

    @api.model
    def _payroll_range(self, domain, days):
        """The first and last day to look for job time on. The pay period's,
        when that is the one thing choosing the dates, so a day nobody clocked
        in at its edge is found too; otherwise those of the days shown."""
        first, last = min(days), max(days)
        leaves = [leaf for leaf in domain if isinstance(leaf, list | tuple)]
        periods = [leaf[2] for leaf in leaves if leaf[0] == "pay_period"]
        if len(periods) == 1 and not any(
            leaf[0] in ("check_in", "check_out") for leaf in leaves
        ):
            start, end = self._pay_period_dates(periods[0])
            first, last = min(first, start), max(last, end - timedelta(days=1))
        return first, last

    @api.model
    def _payroll_place_entries(self, periods, entries):
        """Split entries over the clocked periods they were worked in.

        Returns ``{period: segments}`` and, for what no period covers,
        ``{date: segments}``. A segment is ``(entry, start, end)``.
        """
        now = fields.Datetime.now()
        placed, loose = defaultdict(list), defaultdict(list)
        clock = [
            (period, period.check_in, period.check_out or max(now, period.check_in))
            for period in periods
        ]
        nobody = self.browse()
        covered = Intervals([(start, end, nobody) for _p, start, end in clock])
        for entry in entries:
            if not entry.start:
                loose[entry.date].append((entry, None, None))
                continue
            if entry.running:
                # Whole, where it was started: its end isn't known yet.
                period = next(
                    (p for p, start, end in clock if start <= entry.start <= end),
                    None,
                )
                segment = (entry, entry.start, None)
                if period:
                    placed[period].append(segment)
                else:
                    loose[self._payroll_day(entry.start)].append(segment)
                continue
            pieces = [
                (placed[period], max(entry.start, start), min(entry.end, end))
                for period, start, end in clock
                if start < entry.end and end > entry.start
            ]
            outside = Intervals([(entry.start, entry.end, nobody)]) - covered
            pieces += [
                (loose[self._payroll_day(start)], start, end)
                for start, end, _rec in outside
            ]
            # An entry under a minute long still shows, once.
            longest = max(end - start for _target, start, end in pieces)
            for target, start, end in pieces:
                if end - start >= min(SLIVER, longest):
                    target.append((entry, start, end))
        return placed, {day: segments for day, segments in loose.items() if segments}

    # ------------------------------------------------------------------
    # Rows
    # ------------------------------------------------------------------

    @api.model
    def _payroll_row(self, row_type, key, label, children=(), **values):
        """A row of the tree; one with children totals them, unless told."""
        children = list(children)
        flags = set(values.pop("flags", ()))
        for child in children:
            flags |= ROLLED_UP_FLAGS & set(child["flags"])
        row = {
            "type": row_type,
            "key": key,
            "label": label,
            "start": False,
            "end": False,
            # A break's or lunch's length; not worked, so in no total.
            "hours": False,
            "clocked_hours": sum(child["clocked_hours"] or 0 for child in children),
            "job_hours": sum(child["job_hours"] or 0 for child in children),
            "off_job_hours": sum(child["off_job_hours"] or 0 for child in children),
            "res_model": False,
            "res_id": False,
            "view_id": False,
            "children": children,
        }
        row.update(values)
        row["flags"] = sorted(flags)
        return row

    @api.model
    def _payroll_rows_by_employee(self, days):
        by_employee = defaultdict(lambda: defaultdict(list))
        for (employee, day), row in sorted(days.items(), key=lambda item: item[0][1]):
            by_employee[employee][self._payroll_week(day)].append(
                {**row, "label": self._payroll_date_label(day, "EEE, MMM d")}
            )
        return [
            self._payroll_row(
                "employee",
                f"employee-{employee.id}",
                employee.sudo().name,
                children=[
                    self._payroll_row(
                        "week",
                        f"employee-{employee.id}/{week}",
                        self.env._(
                            "Week of %s", self._payroll_date_label(week, "MMM d")
                        ),
                        children=rows,
                    )
                    for week, rows in weeks.items()
                ],
            )
            for employee, weeks in sorted(
                by_employee.items(), key=lambda item: self._payroll_name_key(item[0])
            )
        ]

    @api.model
    def _payroll_rows_by_day(self, days):
        by_day = defaultdict(list)
        for (employee, day), row in sorted(
            days.items(), key=lambda item: self._payroll_name_key(item[0][0])
        ):
            by_day[day].append(
                {**row, "type": "employee", "label": employee.sudo().name}
            )
        return [
            self._payroll_row(
                "day",
                f"day-{day}",
                self._payroll_date_label(day, "EEEE, MMMM d"),
                children=rows,
            )
            for day, rows in sorted(by_day.items())
        ]

    @api.model
    def _payroll_name_key(self, employee):
        return (employee.sudo().name or "").casefold(), employee.id

    @api.model
    def _payroll_date_label(self, day, date_format):
        if day.year != fields.Date.context_today(self).year:
            date_format += ", y"
        return format_date(self.env, day, date_format=date_format)

    @api.model
    def _payroll_day_row(self, employee, day, periods, shown, placed, loose):
        """One employee's day, its children in the order the day went."""
        key = f"day-{day}/{employee.id}"
        children = []
        previous = self.browse()
        for period in periods:
            if (
                previous.check_out
                and period.check_in > previous.check_out
                and (previous | period) & shown
            ):
                children.append(
                    self._payroll_row(
                        "break",
                        f"{key}/break-{previous.id}",
                        self.env._("Break"),
                        start=previous.check_out,
                        end=period.check_in,
                        hours=_hours(period.check_in - previous.check_out),
                        clocked_hours=False,
                        job_hours=False,
                        off_job_hours=False,
                    )
                )
            previous = period
            if period in shown:
                children.append(
                    self._payroll_period_row(key, period, placed.get(period, []))
                )
        for entry, start, end in loose:
            flags = ["outside"] if periods and start else []
            children.append(self._payroll_entry_row(key, entry, start, end, flags))
        # What has no time goes last.
        children.sort(key=lambda row: (not row["start"], row["start"] or datetime.min))
        row = self._payroll_row(
            "day", key, "", children=children, flags=[] if periods else ["unclocked"]
        )
        # Two entries at once are one stretch of work.
        row["job_hours"] = sum(
            child["job_hours"] for child in children if child["type"] == "period"
        ) + self._payroll_job_hours(loose)
        return row

    @api.model
    def _payroll_period_row(self, day_key, period, segments):
        key = f"{day_key}/period-{period.id}"
        segments = sorted(segments, key=lambda seg: seg[1])
        children = [self._payroll_entry_row(key, *segment) for segment in segments]
        if period.check_out:
            unpaid = (period.check_out - period.check_in) - timedelta(
                hours=period.worked_hours
            )
            if unpaid >= SLIVER:
                # hr.attendance takes the lunch in the employee's working
                # schedule out of the hours; say so, or they look wrong.
                children.append(
                    self._payroll_row(
                        "lunch",
                        f"{key}/lunch",
                        self.env._("Scheduled lunch, not paid"),
                        hours=_hours(unpaid),
                        clocked_hours=False,
                        job_hours=False,
                        off_job_hours=False,
                    )
                )
        job_hours = self._payroll_job_hours(segments)
        return self._payroll_row(
            "period",
            key,
            self.env._("Clocked in"),
            children=children,
            start=period.check_in,
            end=period.check_out,
            clocked_hours=period.worked_hours,
            job_hours=job_hours,
            off_job_hours=max(period.worked_hours - job_hours, 0.0),
            flags=[] if period.check_out else ["open"],
            res_model=self._name,
            res_id=period.id,
        )

    @api.model
    def _payroll_entry_row(self, parent_key, entry, start, end, flags=()):
        flags = list(flags)
        if entry.running:
            flags.append("running")
        if not entry.start:
            flags.append("no_times")
        return self._payroll_row(
            "entry",
            # A part of an entry outside the clock can come twice in a day.
            f"{parent_key}/entry-{entry.id}-{start or ''}",
            entry.label,
            start=start or False,
            end=end or False,
            clocked_hours=False,
            job_hours=self._payroll_segment_hours(entry, start, end),
            off_job_hours=False,
            flags=flags,
            res_model=entry.res_model or False,
            res_id=entry.res_id or False,
            view_id=entry.view_id or False,
        )

    @api.model
    def _payroll_segment_hours(self, entry, start, end):
        if entry.running:
            return 0.0
        return _hours(end - start) if start else entry.hours

    @api.model
    def _payroll_job_hours(self, segments):
        """Hours on jobs, time on two at once counted once. A running timer
        counts when it stops, as an open clocked period does."""
        nobody = self.browse()
        timed = Intervals([(start, end, nobody) for _e, start, end in segments if end])
        untimed = sum(entry.hours for entry, start, _end in segments if not start)
        return sum_intervals(timed) + untimed


def _hours(delta):
    return delta.total_seconds() / 3600
