from dataclasses import dataclass
from restaurant.auth import close_abandoned_shifts
from restaurant.errors import RuleViolation
from restaurant.models import ON_BREAK, Permissions, Role, TableStatus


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
        viewer.require_permission(Permissions.view_floor, "view the floor")
        entries = []

        for table in self.db.list_tables():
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
        close_abandoned_shifts(self.db, self.clock)
        free = []

        for waiter in self.db.list_employees(Role.waiter, active_only=True):
            if (self.db.is_clocked_in(waiter.id) and waiter.activity != ON_BREAK
                    and self.db.table_of_waiter(waiter.id) is None):
                free.append(waiter)


        return free

    def available_busboys(self):
        """
        View busboys available to clean a table
        :return:
        """
        close_abandoned_shifts(self.db, self.clock)
        free = []

        for busboy in self.db.list_employees(Role.busboy, active_only=True):
            if (self.db.is_clocked_in(busboy.id) and busboy.activity != ON_BREAK
                    and self.db.table_of_busboy(busboy.id) is None):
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
        with self.db.transaction():   # checks and writes under one lock: two clicks cannot both pass
            close_abandoned_shifts(self.db, self.clock)
            table = self.db.get_table(table_id)
            waiter = self.db.get_employee(waiter_id)

            if waiter.role is not Role.waiter or not waiter.active:
                raise RuleViolation(f"{waiter.name} is not an active waiter.")

            if waiter.activity == ON_BREAK:
                raise RuleViolation(f"{waiter.name} is on break and cannot be assigned a table.")

            if table.status is TableStatus.occupied:
                raise RuleViolation(f"Table {table.number} is occupied! Please choose a Ready table.")
            if table.status is TableStatus.dirty:
                raise RuleViolation(f"Table {table.number} is dirty! Please assign a Busboy to first clean the table and mark it as Ready.")

            if not self.db.is_clocked_in(waiter.id):
                raise RuleViolation(f"{waiter.name} is not logged in.")

            current = self.db.table_of_waiter(waiter.id)
            if current:
                number = self.db.get_table(current).number
                raise RuleViolation(f"{waiter.name} already has Table {number}, only one waiter can be assigned to a table at a time!")

            now = self.clock.now()
            with self.db.transaction():
                self.db.assign_waiter(table.id, waiter.id, now)
                self.db.open_tab(table.id, now)
                self.db.set_table_status(table.id, TableStatus.occupied)
                self.events.notify(f"You have been assigned to Table {table.number}.", employee_id=waiter.id)
                self.events.notify(f"Table {table.number} is now Occupied.")

    def assign_busboy(self, host, table_id, busboy_id):
        """
        Assigns a busboy to a table in need of cleaning
        :param host: Host employee who performs operation
        :param table_id: ID of table to be cleaned
        :param busboy_id: ID of busboy to be assigned to clean table
        :return:
        """
        host.require_permission(Permissions.assign_staff, "assign staff")
        with self.db.transaction():   # checks and writes under one lock: two clicks cannot both pass
            close_abandoned_shifts(self.db, self.clock)
            table = self.db.get_table(table_id)
            busboy = self.db.get_employee(busboy_id)

            if busboy.role is not Role.busboy or not busboy.active:
                raise RuleViolation(f"{busboy.name} is not an active busboy.")

            if busboy.activity == ON_BREAK:
                raise RuleViolation(f"{busboy.name} is on break and cannot be assigned a table.")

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


    def complete_cleaning(self, busboy, table_id):
        """
        Allows busboy to mark a table as clean once they have cleaned the table assigned to them.
        :param busboy: Busboy to perform operation
        :param table_id: Table to mark as clean
        :return:
        """
        busboy.require_permission(Permissions.clean_table, "clean table")
        with self.db.transaction():   # checks and writes under one lock: two clicks cannot both pass
            table = self.db.get_table(table_id)

            if self.db.busboy_of_table(table.id) != busboy.id:
                raise RuleViolation(f"Table {table.number} is not assigned to you for cleaning!")

            with self.db.transaction():
                self.db.finish_cleaning(table.id, self.clock.now())
                self.db.set_table_status(table.id, TableStatus.ready)
                self.events.notify(f"Table {table.number} is now Ready.")


    def vacate(self, table, now):
        """
        Closes the tab and frees the waiter of a table, refuses operation if customer has not paid the tab
        :param table: Table to close
        :param now: Current time of closing tab and freeing waiter from ``table``
        :return:
        """
        tab = self.db.get_open_tab(table.id)

        if tab is not None and len(tab.live_items) > 0:
            bill = self.db.get_bill(tab.id)
            if bill is None or bill.paid_at is None:
                raise RuleViolation(f"Table {table.number} has an unpaid tab! Please notify the waiter to bill and then close the table.")

        if tab is not None:
            self.db.close_tab(tab.id, now)

        self.db.release_waiter(table.id, now)

    def set_status(self, actor, table_id, new_status):
        """
        Allows an employee to change the status of a table
        :param actor: Employee performing operation
        :param table_id: Table to update status of
        :param new_status: New status to give table with `table_id`
        :return:
        """
        if actor.role is Role.busboy:
            if new_status is not TableStatus.ready:
                raise RuleViolation("A busboy can only mark a table as Ready once it has been cleaned!")
            self.complete_cleaning(actor, table_id)
            return

        actor.require_permission(Permissions.set_table_status, "change table status")

        if new_status is TableStatus.occupied:
            raise RuleViolation("A table becomes Occupied when you assign a waiter to it. "
                                "Use 'Waiter to a Ready table' to seat guests.")

        with self.db.transaction():
            table = self.db.get_table(table_id)
            if new_status is table.status:
                raise RuleViolation(f"Table {table.number} is already {new_status.value}!")
            now = self.clock.now()
            if table.status is TableStatus.occupied:
                self.vacate(table, now)
            if new_status is TableStatus.ready:
                self.db.finish_cleaning(table.id, now)

            self.db.set_table_status(table.id, new_status)
            self.events.notify(f"Table {table.number} is now {new_status.value}")



