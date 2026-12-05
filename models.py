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


