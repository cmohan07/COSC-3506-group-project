from dataclasses import dataclass
from errors import RuleViolation
from models import Permissions, Role, TableStatus

@dataclass
class FloorEntry:
    table: object
    waiter: object = None
    busboy: object = None

class FloorService:
    def __init__(self, db, clock, events):
        self.db = db
        self.clock = clock
        self.events = events

    def floor_status(self, viewer):
        """
        View every table with its status and assigned staff
        :param viewer: Employee who performs the operation
        :return: List of tables
        """
        viewer.require(Permissions.view_floor, "view the floor")
        entries = []

        for table in self.db.list.tables():
            entry = FloorEntry(table)
            waiter_id = self.db.waiter_of_table(table.id)
            busboy_id = self.db.busboy_of_table(table.id)

            if waiter_id:
                entry.waiter = self.db.get_employee(waiter_id)
            if busboy_id:
                entry.busboy = self.db.get_employee(busboy_id)

            entries.append(entry)

        return entries


    def my_table(self, waiter):
        """
        The table a waiter is serving at a point in time
        :param waiter: Waiter who is assigned to a table
        :return:
        """
        table_id = self.db.table_of_waiter(waiter.id)

        if table_id:
            return self.db.get_table(table_id)
        else:
            return None

    def my_cleaning(self, busboy):
        """
        The table a busboy is assigned to clean at a point in time
        :param busboy: Busboy who is assigned to clean a table
        :return:
        """
        table_id = self.db.table_of_busboy(busboy.id)

        if table_id:
            return self.db.get_table(table_id)
        else:
            return None

    def available_waiters(self):
        """
        View waiters who are available to serve a table
        :return:
        """
        free = []

        for waiter in self.db.list_employee(Role.waiter, active_only=True)
            if self.db.is_clocked_in(waiter.id) and self.db.table_of_waiter(waiter.id) is None:
                free.append(waiter)


        return free

    def available_busboys(self):
        """
        View busboys available to clean a table
        :return:
        """
        free = []

        for busboy in self.db.list_employee(Role.busboy, active_only=True):
            if self.db.is_clocked_in(busboy) and self.db.table_of_busboy(busboy) is None:
                free.append(busboy)

        return free

    def assign_waiter(self, host, table_id, waiter_id):
        """
        Allows a Host to assign a Waiter to a table.
        :param host: Host to perform action
        :param table_id: Table to assign waiter to
        :param waiter_id: Waiter that Host assigns to Table
        :return:
        """
        host.require_permission(Permissions.assign_staff, "assign staff")
        table = self.db.get_table(table_id)
        waiter = self.db.get_employee(waiter_id)

        if waiter.role is not Role.waiter or not waiter.active:
            raise RuleViolation(f"{waiter.name} is not an active waiter.")

        if table.status is TableStatus.occupied:
            raise RuleViolation(f"Table {table.number} is occupied! Please choose a Ready table.")
        if table.status is TableStatus.dirty:
            raise RuleViolation(f"Table {table.number} is dirty! Please assign a Busboy to first clean the table and mark it as Ready.")

        if not self.db.is_clocked_in(waiter.id):
            raise RuleViolation(f"{waiter.name} is not logged in.")

        current = self.db.table_of_waiter(waiter.id)
        if current:
            number = self.db.get_table(current).number
            raise RuleViolation(f"{waiter.name} already has Table {table.number}, only one waiter can be assigned to a table at a time!")

        now = self.clock.now()
        with self.db.transaction():
            self.db.assign_waiter(table.id, waiter.id, now)
            self.db.open_tab(table.id, now)
            self.db.set_table_status(table.id, TableStatus.occupied)
            self.events.notify(f"You have been assigned to Table {table.number}.", employee_id=waiter.id)
            self.events.notify(f"Table {table.number} is now Occupied.")

    def assign_busboy(self, host, table_id, busboy_id):
        """

        :param host:
        :param table_id:
        :param busboy_id:
        :return:
        """
        host.require(Permissions.assign_staff, "assign staff")
        table = self.db.get_table(table_id)
        busboy = self.db.get_employee(busboy_id)

        if busboy.role is not Role.busboy or not busboy.active:
            raise RuleViolation(f"{busboy.name} is not an active busboy.")

        if table.status is not TableStatus.dirty:
            raise RuleViolation(f"Table {table.number} is {table.status.value}. A busboy can only be assigned to a Dirty table.")

        if self.db.busboy_of_table(table.id):
            raise RuleViolation(f"Table {table.number} already has a busboy.")

        if not self.db.is_clocked_in(busboy.id):
            raise RuleViolation(f"{busboy.name} is not logged in.")

        if self.db.table_of_busboy(busboy.id):
            raise RuleViolation(f"{busboy.name} is already cleaning a table.")

        with self.db.transaction():
            self.db.assign_busboy(table.id, busboy.id, self.clock.now())
            self.events.notify(f"Please clean Table {table.number}.", employee_id=busboy.id)
