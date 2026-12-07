from restaurant.auth import close_abandoned_shifts, hash_password
from restaurant.errors import RuleViolation
from restaurant.models import Permissions, restricted_waiter_activities, Role, make_employee

activities = ["Working", "On break"]

class StaffService:
    def __init__(self, db, clock, events):
        self.db = db
        self.clock = clock
        self.events = events

    @staticmethod
    def _valid_hours(value):
        try:
            hours = float(value)
        except (TypeError, ValueError):
            raise RuleViolation("Required hours must be a number.")
        if hours < 0 or hours != hours:
            raise RuleViolation("Required hours cannot be negative.")
        return hours

    def add_profile(self, manager, role, name, username, password, contact="", required_hours=0.0):
        """
        Allows managers to create profiles for employees.
        :param manager: Manager to create profile
        :param role: Role to assign new profile
        :param name: Name to give new profile
        :param username: Username of new profile
        :param password: Password of new profile
        :param contact: Contact of new profile
        :param required_hours: Required hours for new employee, based on position
        :return: Newly created profile in the DB
        """
        manager.require_permission(Permissions.manage_profiles, "Create profiles")
        name = name.strip()
        username = username.strip()

        if name == "" or username == "":
            raise RuleViolation("Profiles need a name and username!")

        if len(password) < 6:
            raise RuleViolation("Please enter a password with more than 6 characters.")

        if self.db.find_employee(username) is not None:
            raise RuleViolation(f"Username {username} is already in use!")

        required_hours = self._valid_hours(required_hours)
        employee = make_employee(role,
                                 name=name,
                                 username=username,
                                 password_hash=hash_password(password),
                                 contact=contact.strip(),
                                 required_hours=required_hours
                                )

        return self.db.add_employee(employee)

    def update_profile(self, manager, employee_id, name=None, contact=None, required_hours=None, password=None, active=None):
        """
        Allows managers to update information on an existing profile. Args left as None remain unchanged.
        :param manager: Manager to perform operation
        :param employee_id: Employee ID of profile to update
        :param name: Name of profile to update
        :param contact: Contact of profile to update
        :param required_hours: Required hours of profile to update
        :param password: Password of profile to update
        :param active: Status of profile to update
        :return: Updated existing profile in DB
        """
        manager.require_permission(Permissions.manage_profiles, "change profiles")
        employee = self.db.get_employee(employee_id)

        if name is not None:
            if name.strip() == "":
                raise RuleViolation("The name cannot be empty.")
            employee.name = name.strip()

        if contact is not None:
            employee.contact = contact.strip()

        if required_hours is not None:
            employee.required_hours = self._valid_hours(required_hours)

        if password:
            if len(password) < 6:
                raise RuleViolation("The password must be at least 6 characters.")
            employee.password_hash = hash_password(password)

        if active is not None:
            if not active and employee.id == manager.id:
                raise RuleViolation("You cannot deactivate your own account.")
            employee.active = active

        self.db.save_employee(employee)
        return employee

    def list_employees(self, manager):
        """
        Provides the manager with a current list of employees from the DB.
        :param manager: Manager to perform operation
        :return: List of employees who are registered in the DB
        """
        manager.require_permission(Permissions.manage_profiles, "see profiles")
        return self.db.list_employees()

    def employee_activities(self, manager):
        """
        Allows managers to see who is currently logged in and their activity
        :param manager: Manager to perform operation
        :return:
        """
        manager.require_permission(Permissions.view_activities, "track employee activities")
        close_abandoned_shifts(self.db, self.clock)
        rows = []

        for employee in self.db.list_employees(active_only=True):
            logged_in = self.db.is_clocked_in(employee.id)
            rows.append({"Employee": employee.name, "Role": employee.role.value,
                         "Logged in": "Yes" if logged_in else "No",
                         "Activity": employee.activity if logged_in else "Away"})
        return rows

    def activity_log(self, manager, limit=50):
        """
        Provides manager with a log of activities performed in the system
        :param manager: Manager to perform operation
        :param limit: Max amount of logs to show
        :return: Employees activity log
        """
        manager.require_permission(Permissions.view_activities, "track employee activities")
        return [{"When": row["at"].replace("T", " ")[:16], "Employee": row["name"], "Activity": row["activity"]}
                for row in self.db.recent_activity(limit)]

    def set_my_activity(self, employee, activity):
        """
        Allows employees to update their status for other employees to see
        :param employee: Employee to perform operation
        :param activity: Employee Status. Either "Working" or "On break."
        :return: Updated activity
        """
        if activity not in activities:
            raise RuleViolation("Please choose Working or On break")

        self.db.set_activity(employee.id, activity)
        employee.activity = activity

        self.db.log_activity(employee.id, activity, self.clock.now())

    def set_waiter_activities(self, manager, waiter_id, allowed):
        """
        Allows the manager to update restricted activities for waiters by dictating what they are allowed to do.
        :param manager: Manager to perform operation
        :param waiter_id: Waiter to affect
        :param allowed: List of permissions available
        :return: Updated permitted activities for waiters
        """
        manager.require_permission(Permissions.manage_profiles, "authorise waiter activities")
        waiter = self.db.get_employee(waiter_id)

        if waiter.role is not Role.waiter:
            raise RuleViolation("That employee is not a waiter.")

        revoked = [p for p in restricted_waiter_activities if p not in allowed]
        self.db.set_revoked(waiter_id, revoked)

        waiter.revoked = revoked
        self.events.notify("Your allowed activities were updated by the manager.", employee_id=waiter_id)

        return waiter
