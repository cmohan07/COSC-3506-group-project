from dataclasses import dataclass

@dataclass
class Role:
    manager = "Manager"
    host = "Host"
    waiter = "Waiter"
    busboy = "Busboy"
    cook = "Cook"

@dataclass
class TableStatus:
    ready = ["Ready", "#8fd18f"]    # Hex for colour green
    occupied = ["Occupied", "#ffe066"]  # Hex for colour red
    dirty = ["Dirty", "ee8a84"] # Hex for colour yellow

@dataclass
class ItemStatus:
    queued = "Queued"
    ready = "Ready"
    served = "Served"

@dataclass
class Permissions:
    manage_profiles = "manage_profiles"
    view_reports = "view_reports"
    view_activities = "view_activities"
    view_floor = "view_floor"
    view_queue = "view_queue"
    assign_staff = "assign_staff"
    set_table_status = "set_table_status"
    add_order_items = "add_order_items"
    create_bill = "create_bill"
    dequeue_items = "dequeue_items"
    clean_table = "clean_table"

# Manager can toggle these on/off
restricted_waiter_activites = [Permissions.add_order_items, Permissions.create_bill]


class Employee:
    """
    All actors are children of this class
    """
    role = None
    permissions = []
    pages = []

    def __init__(self, name, username, id=None, password_hash="", contact="", required_hours=0.0, active=True,
                 activity="Working", revoked=None):
        self.name = name
        self.username = username
        self.id = id
        self.password_hash = password_hash
        self.contact = contact
        self.required_hours = required_hours
        self.active = active
        self.activity = activity
        self.revoked = revoked or []  # Manager configured permissions

    def get_available_permission(self, permission):
        """
        Returns permissions given to an employee that dictates what they can or cannot do.
        :param permission: Permissions configured by Manager
        :return: Permissions given to employee
        """
        return permission in self.permissions and permission not in self.revoked

    def require_permission(self, permission, action):
        """
        Throw an error if employee does some inappropriate action
        :param permission: Permissions available to employee
        :param action: Action employee is forbidden from doing
        :return: Throw an error if employee does some inappropriate action
        """

        if not self.get_available_permission(permission):
            raise Exception(f"You are not allowed to {action}!")


class Manager(Employee):
    role = Role.manager
    permissions = [Permissions.view_floor,
                   Permissions.view_reports,
                   Permissions.view_activities,
                   Permissions.view_floor
                   ]
    pages = ["Floor", "Employee", "Activity", "Waiter Permissions", "Reports"]

class Host(Employee):
    role = Role.host
    permissions = [Permissions.view_floor,
                   Permissions.assign_staff,
                   Permissions.set_table_status
                   ]
    pages = ["Floor", "Assign staff"]

class Waiter(Employee):
    role = Role.waiter
    permissions = [Permissions.view_floor,
                   Permissions.add_order_items,
                   Permissions.view_queue,
                   Permissions.create_bill
                   ]
    pages = ["Floor", "My table", "Kitchen queue", "Bill"]

class Busboy(Employee):
    role = Role.busboy
    permissions = [Permissions.view_floor,
                   Permissions.clean_table,
                   Permissions.set_table_status
                   ]
    pages = ["Floor", "Cleaning"]

class Cook(Employee):
    role = Role.cook
    permissions = [Permissions.view_queue, Permissions.dequeue_items]
    pages = ["Kitchen queue"]


