# Payroll Hours: Timesheets

Puts timesheet entries in the **Attendances › Payroll Hours** tree. Each entry sits
inside the clocked period it was worked in, split where a break interrupts it, and every
row gains its hours _On jobs_ and _Off jobs_. Time on two jobs at once counts once.

- **Outside clocked time**: job time no clocked period covers.
- **Not clocked**: a day with job time and no clock-in, for the employees on screen. An
  employee with no clock-in at all in the period isn't listed.
- **Running**: a timer still going. It counts no hours until it stops.
- **No times**: an entry whose start and end aren't known. Its hours count as job time.

An entry typed in with only a date is given a start time by
`project_timesheet_time_control`, so it can read as outside clocked time.

Attendances officers see the entries of the employees they manage even without
Timesheets rights, but open only those their own rights let them read. Installs itself
when Payroll Hours and `project_timesheet_time_control` both are.
