from restaurant.errors import PermissionDenied, RuleViolation
from restaurant.models import ItemStatus, Permissions, QueueEntry, Role, TableStatus

class OrderService:
    def __init__(self, db, clock, events):
        self.db = db
        self.clock = clock
        self.events = events

    def menu(self):
        """
        Menu for customers to order food from
        :return: List in the form [(category, [menu items])]
        """
        return [(category, self.db.menu_items(category.id)) for category in self.db.categories()]

    def select_table(self, waiter, table_id):
        """
        Allows a waiter to see a table and its tab, and if it is also occupied.
        :param waiter: Waiter to perform operation
        :param table_id: Table to retrieve
        :return: table and table's tab
        """
        waiter.require_permission(Permissions.view_floor, "select tables")
        table = self.db.get_table(table_id)

        if self.db.waiter_of_table(table.id) != waiter.id:
            raise PermissionDenied(f"Table {table.number} is not assigned to you!")

        if table.status is not TableStatus.occupied:
            raise RuleViolation(f"Table {table.number} is not occupied.")

        return table, self.db.get_open_tab(table.id)

    def tab_for(self, waiter, table_id):
        """
        Gets the tab for a table.
        :param waiter: Waiter to perform operation
        :param table_id: ID of table to retrieve tab of
        :return:
        """
        return self.select_table(waiter, table_id)[1]

    def add_item(self, waiter, table_id, menu_item_id, quantity=1):
        """
        Adds an item to a table's tab and the kitchen queue. Quantity defaults to 1 if no quantity is specified
        :param waiter: Waiter to perform operation
        :param table_id: ID of table to add item to
        :param menu_item_id: ID of menu item to add to table tab and kitchen queue
        :param quantity: Number of items to add. Defaults to 1 if no value is specified
        :return:
        """
        waiter.require_permission(Permissions.add_order_items, "add items (Manager has restricted this action)")
        with self.db.transaction():   # checks and writes under one lock: two clicks cannot both pass
            table, tab = self.select_table(waiter, table_id)

            if quantity < 1:
                raise RuleViolation("The quantity of food items must be at least 1!")

            if self.db.get_bill(tab.id) is not None:
                raise RuleViolation(f"Table {table.number} has already been billed!")

            menu_item = self.db.get_menu_item(menu_item_id)
            now = self.clock.now()

            with self.db.transaction():
                for _ in range(quantity):
                    self.db.add_order_item(tab.id, menu_item, now)
                if quantity == 1:
                    label = menu_item.name
                else:
                    label = f"{menu_item.name} ({quantity})"

                self.events.notify(f"New order for Table {table.number}: {label}", role=Role.cook)

    def cancel_items(self, waiter, table_id, item_ids):
        """
        Cancels items that have not been served yet, for example a wrong order or guests who left.
        Cancelled items leave the kitchen queue and do not count towards the bill.
        :param waiter: Waiter who is serving the table
        :param table_id: ID of the table the items belong to
        :param item_ids: IDs of the items to cancel
        :return:
        """
        waiter.require_permission(Permissions.cancel_order_items, "cancel items")
        with self.db.transaction():   # checks and writes under one lock: two clicks cannot both pass
            table, tab = self.select_table(waiter, table_id)

            if len(item_ids) == 0:
                raise RuleViolation("Please choose the items to cancel.")

            if self.db.get_bill(tab.id) is not None:
                raise RuleViolation(f"Table {table.number} has already been billed!")

            on_tab = {item.id: item for item in tab.items}
            chosen = []
            for item_id in item_ids:
                item = on_tab.get(item_id)
                if item is None:
                    raise RuleViolation("That item is not on this table's tab.")
                if item.status is ItemStatus.served:
                    raise RuleViolation(f"{item.name} has already been served and cannot be cancelled.")
                if item.status is ItemStatus.cancelled:
                    raise RuleViolation(f"{item.name} is already cancelled.")
                chosen.append(item)

            self.db.set_item_status(item_ids, ItemStatus.cancelled)
            label = chosen[0].name if len(chosen) == 1 else f"{chosen[0].name} ({len(chosen)})"
            self.events.notify(f"Table {table.number}: {label} cancelled.", role=Role.cook)

    def queue_entries(self, viewer, status):
        """
        Allows an employee to view the kitchen queue
        :param viewer: Employee to perform operation
        :param status: Status of queue
        :return:
        """
        viewer.require_permission(Permissions.view_queue, "view the kitchen queue")
        lines = {}

        for item in self.db.active_order_items():
            if item.status is not status:
                continue
            key = (item.table_number, item.name)
            if key not in lines:
                lines[key] = QueueEntry(item.table_number, item.name, [])
            lines[key].item_ids.append(item.id)

        return list(lines.values())

    def ready_for_pickup(self, waiter):
        """
        Allows waiters to see food that is ready for their assigned table
        :param waiter: Waiter to perform operation
        :return:
        """
        table = self.db.table_of_waiter(waiter.id)

        if table is None:
            return []

        number = self.db.get_table(table).number
        return[e for e in self.queue_entries(waiter, ItemStatus.ready) if e.table_number == number]

    def dequeue(self, cook, item_ids):
        """
        Remove food items from queue and notify waiters to pick up food for table
        :param cook: Cook to perform operation
        :param item_ids: IDs of finished food
        :return:
        """
        cook.require_permission(Permissions.dequeue_items, "remove items from the queue")
        with self.db.transaction():   # checks and writes under one lock: two clicks cannot both pass
            waiting = {item.id: item for item in self.db.active_order_items()}
            chosen = [waiting.get(item_id) for item_id in item_ids]

            if len(chosen) == 0 or any(i is None or i.status is not ItemStatus.queued for i in chosen):
                raise RuleViolation("Those items are no longer waiting in the queue.")

            first = chosen[0]
            label = first.name if len(chosen) == 1 else f"{first.name} ({len(chosen)})"
            waiter_id = self.db.waiter_of_table(first.table_id)

            with self.db.transaction():
                self.db.set_item_status(item_ids, ItemStatus.ready)
                text = f"Table {first.table_number}: {label} is ready to collect."

                if waiter_id:
                    self.events.notify(text, employee_id=waiter_id)
                else:
                    self.events.notify(text, role=Role.waiter)


    def mark_served(self, waiter, item_ids):
        """
        Allows waiter to mark an item as served from the queue once the waiter has delivered the item to the table
        :param waiter: Waiter to perform operation
        :param item_ids: IDs of item to mark as served
        :return:
        """
        waiter.require_permission(Permissions.view_queue, "collect orders")
        with self.db.transaction():   # checks and writes under one lock: two clicks cannot both pass
            table_id = self.db.table_of_waiter(waiter.id)
            active = {item.id: item for item in self.db.active_order_items()}
            chosen = [active.get(item_id) for item_id in item_ids]

            for item in chosen:
                if item is None or item.table_id != table_id or item.status is not ItemStatus.ready:
                    raise RuleViolation("Those items are not ready for your table.")

            if len(chosen) == 0:
                raise RuleViolation("Those items are not ready for your table.")

            self.db.set_item_status(item_ids, ItemStatus.served)