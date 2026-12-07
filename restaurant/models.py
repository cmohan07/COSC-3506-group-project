from dataclasses import dataclass
from enum import Enum

from restaurant.errors import PermissionDenied

class Role(Enum):
    manager = "Manager"
    host = "Host"
    waiter = "Waiter"
    busboy = "Busboy"
    cook = "Cook"

# Employee.activity value while someone is on a break (the other value is "Working")
ON_BREAK = "On break"

class TableStatus(Enum):
    ready = "Ready"
    occupied = "Occupied"
    dirty = "Dirty"

    @property
    def colour(self):
        colours = {"Ready": "#8fd18f", "Occupied": "#ffe066", "Dirty": "#ee8a84"}
        return colours[self.value]

class ItemStatus(Enum):
    queued = "Queued"
    ready = "Ready"
    served = "Served"
    cancelled = "Cancelled"

class Permissions:
    manage_profiles = "manage_profiles"
    view_reports = "view_reports"
    view_activities = "view_activities"
    view_floor = "view_floor"
    view_queue = "view_queue"
    assign_staff = "assign_staff"
    set_table_status = "set_table_status"
    add_order_items = "add_order_items"
    cancel_order_items = "cancel_order_items"
    create_bill = "create_bill"
    dequeue_items = "dequeue_items"
    clean_table = "clean_table"

# Manager can toggle these on/off
restricted_waiter_activities = [Permissions.add_order_items, Permissions.create_bill]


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
            raise PermissionDenied(f"You are not allowed to {action}.")


class Manager(Employee):
    role = Role.manager
    permissions = [Permissions.manage_profiles,
                   Permissions.view_floor,
                   Permissions.view_reports,
                   Permissions.view_activities
                   ]
    pages = ["Floor", "Employees", "Activity", "Waiter permissions", "Reports"]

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
                   Permissions.cancel_order_items,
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

employee_classes = {Role.manager: Manager,
                    Role.host: Host,
                    Role.waiter: Waiter,
                    Role.busboy: Busboy,
                    Role.cook: Cook
                    }

def make_employee(role, **details):
    """
    Create an employee from a Role
    :param role: Role to assign
    :param details: Details of the role, unpacked from dictionary with ** operator
    :return: Newly created employee
    """
    return employee_classes[Role(role)](**details)

@dataclass
class Table:
    id: int
    number: int
    status: TableStatus

@dataclass
class MenuCategory:
    id: int
    name: str

@dataclass
class MenuItem:
    id: int
    category_id: int
    name: str
    price: float

@dataclass
class OrderItem:
    id: int
    tab_id: int
    name: str
    price: float
    status: ItemStatus
    created_at: object
    table_id: int
    table_number: int

@dataclass
class Tab:
    id: int
    table_id: int
    items: list

    @property
    def live_items(self):
        """Items that count: everything except cancelled ones."""
        return [i for i in self.items if i.status is not ItemStatus.cancelled]

    @property
    def total(self):
        return round(sum(item.price for item in self.live_items), 2)

    def all_served(self):
        live = self.live_items
        return len(live) > 0 and all(i.status is ItemStatus.served for i in live)

@dataclass
class QueueEntry:
    table_number: int
    item_name: str
    item_ids: list

    @property
    def label(self):
        if len(self.item_ids) > 1:
            return f"{self.item_name} ({len(self.item_ids)})"
        return self.item_name

@dataclass
class Bill:
    id: int
    tab_id: int
    table_id: int
    total: float
    issued_at: object
    paid_at: object = None

@dataclass
class Event:
    id: int
    text: str
    audience_role: str = None
    audience_employee: int = None

    def is_for(self, employee):
        if self.audience_employee is not None:
            return self.audience_employee == employee.id
        if self.audience_role is not None:
            return self.audience_role == employee.role.value
        return True

