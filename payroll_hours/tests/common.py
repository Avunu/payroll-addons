# Copyright 2026 Avunu LLC (avu.nu)
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl.html).


def walk(rows):
    """Every row of a tree, parents before their children."""
    for row in rows:
        yield row
        yield from walk(row["children"])


def of_type(tree, row_type):
    return [row for row in walk(tree["rows"]) if row["type"] == row_type]


def no_lunch_calendar(env):
    """Working hours that take no lunch out of the hours clocked."""
    return env["resource.calendar"].create(
        {"name": "Flexible", "tz": "UTC", "flexible_hours": True}
    )
