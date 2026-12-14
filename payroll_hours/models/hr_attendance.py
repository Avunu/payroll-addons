# Copyright 2026 Avunu LLC (avu.nu)
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl.html).

from datetime import datetime, time, timedelta

import pytz
from dateutil.relativedelta import relativedelta

from odoo import api, fields, models
from odoo.tools.misc import get_lang

PAY_PERIODS = [
    ("this_week", "This Week"),
    ("last_week", "Last Week"),
    ("last_two_weeks", "Last 2 Weeks"),
    ("last_half_month", "Last Half-Month"),
    ("this_month", "This Month"),
    ("last_month", "Last Month"),
]


class HrAttendance(models.Model):
    _inherit = "hr.attendance"

    pay_period = fields.Selection(
        PAY_PERIODS,
        compute="_compute_pay_period",
        search="_search_pay_period",
        help="Filters the Payroll Hours screen. The bounds are computed on "
        "the server so they follow the user's time zone and the first day "
        "of the week of their language, as the weekly columns do.",
    )

    def _compute_pay_period(self):
        # Only searched, never shown: a period is relative to today.
        self.pay_period = False

    @api.model
    def _search_pay_period(self, operator, value):
        if operator != "=" or value not in dict(PAY_PERIODS):
            raise NotImplementedError(f"pay_period {operator} {value!r}")
        start, end = self._pay_period_dates(value)
        tz = pytz.timezone(self.env.context.get("tz") or self.env.user.tz or "UTC")

        def to_utc(day):
            local = tz.localize(datetime.combine(day, time.min))
            return local.astimezone(pytz.UTC).replace(tzinfo=None)

        return [("check_in", ">=", to_utc(start)), ("check_in", "<", to_utc(end))]

    @api.model
    def _pay_period_dates(self, period):
        """The period's first day and the day after its last, local dates."""
        today = fields.Date.context_today(self)
        # week_start is "1" for Monday through "7" for Sunday.
        first_weekday = int(get_lang(self.env).week_start) - 1
        week = today - timedelta(days=(today.weekday() - first_weekday) % 7)
        month = today.replace(day=1)
        if period == "this_week":
            return week, week + timedelta(days=7)
        if period == "last_week":
            return week - timedelta(days=7), week
        if period == "last_two_weeks":
            return week - timedelta(days=14), week
        if period == "this_month":
            return month, month + relativedelta(months=1)
        if period == "last_month":
            return month - relativedelta(months=1), month
        # last_half_month: the most recent finished 1st-15th or 16th-end.
        if today.day > 15:
            return month, month.replace(day=16)
        return (month - relativedelta(months=1)).replace(day=16), month
