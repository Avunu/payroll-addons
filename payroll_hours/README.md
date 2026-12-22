# Payroll Hours

**Attendances › Payroll Hours** totals each employee's clocked hours, for payroll, and
opens down to what happened in them. The menu is for Attendances officers, who see the
employees they manage.

The tree reads _By Employee_ (employee, week, day) or _By Day_ (day, employee). A day
opens to its clocked periods and the breaks between them:

- Click a clocked period to correct it in its own form; the totals follow.
- **Scheduled lunch, not paid** is the lunch in the employee's working schedule, which
  Odoo takes out of the hours worked when they didn't clock out for it.
- **Still clocked in**, in red up to the employee's row, is a period still open. It
  counts no hours until it is closed, so check _At Work_ before running payroll.

The filters pick the pay period: This Week, Last Week (the default), Last 2 Weeks, Last
Half-Month (the 1st to the 15th or the 16th to the end, whichever ended last), This
Month and Last Month, or any dates through _Date_. Weeks start on the first day of the
week of the user's language, and days are the user's time zone. A shift past midnight
belongs to the day it started.

The pivot has the same hours by employee and week, and exports to Excel. **Attendances**
has the plain list.

`payroll_hours_timesheet` adds the jobs worked on in each clocked period. Another source
of job time can do the same by extending `hr.attendance._payroll_entries`.
