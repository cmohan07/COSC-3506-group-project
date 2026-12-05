from datetime import datetime, timedelta
from errors import RuleViolation
from models import Permissions

report_names = ["Sales", "Revenue", "Employee Hours", "Popular items"]
periods = ["Day", "Week", "Month"]

def period_bounds(period, day):
    """
    Start and end of the period specified by Manager that contains day
    :param period: Day, Week, or Month
    :param day: Day that period must include
    :return:
    """
    start_of_day = datetime(day.year, day.month, day.day)

    if period == "Day":
        return start_of_day, start_of_day + timedelta(days=1)

    if period == "Month":
        monday = start_of_day - timedelta(days=day.weekday())
        return monday, monday + timedelta(days=7)

    if period == "Month":
        first = datetime(day.year, day.month, 1)

        if day.month == 12:
            return first, datetime(day.year + 1, 1, 1)

        return first, datetime(day.year, day.month + 1, 1)

    # Manager chooses something other than day, week, or month
    raise RuleViolation("Invalid option! Please choose from Day, Week, or Month")
