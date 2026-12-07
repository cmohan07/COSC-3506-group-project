"""On-break staff, cancelling orders, no hand-made Occupied tables, and last-seen (abandoned logins)."""
import sqlite3
from datetime import date, datetime

import pytest

from restaurant import database
from restaurant.auth import ABANDONED_AFTER, Session
from restaurant.errors import PermissionDenied, RuleViolation, SessionExpired
from restaurant.models import ItemStatus, TableStatus
from testing.conftest import item_id, stay_online, table_id


# ------------------------------------------------------------------ on break
def test_waiter_on_break_cannot_be_assigned_a_table(app, staff):
    t1 = table_id(app, 1)
    app.staff.set_my_activity(staff.waiter, "On break")
    assert staff.waiter.id not in [w.id for w in app.floor.available_waiters()]
    with pytest.raises(RuleViolation, match="on break"):
        app.floor.assign_waiter(staff.host, t1, staff.waiter.id)
    assert app.db.get_table(t1).status is TableStatus.ready
    app.staff.set_my_activity(staff.waiter, "Working")                 # back from the break
    assert staff.waiter.id in [w.id for w in app.floor.available_waiters()]
    app.floor.assign_waiter(staff.host, t1, staff.waiter.id)


def test_busboy_on_break_cannot_be_assigned_to_clean(app, staff):
    t1 = table_id(app, 1)
    app.floor.set_status(staff.host, t1, TableStatus.dirty)
    app.staff.set_my_activity(staff.busboy, "On break")
    assert staff.busboy.id not in [b.id for b in app.floor.available_busboys()]
    with pytest.raises(RuleViolation, match="on break"):
        app.floor.assign_busboy(staff.host, t1, staff.busboy.id)


# ------------------------------------------------- Occupied only through a waiter
def test_host_cannot_mark_a_table_occupied_by_hand(app, staff):
    t1 = table_id(app, 1)
    with pytest.raises(RuleViolation, match="assign a waiter"):
        app.floor.set_status(staff.host, t1, TableStatus.occupied)
    assert app.db.get_table(t1).status is TableStatus.ready
    assert app.db.get_open_tab(t1) is None                              # no tab without a waiter


# ------------------------------------------------------------ cancelling orders
def order(app, staff, name="Burger", quantity=1):
    t1 = table_id(app, 1)
    if app.db.waiter_of_table(t1) is None:
        app.floor.assign_waiter(staff.host, t1, staff.waiter.id)
    app.orders.add_item(staff.waiter, t1, item_id(app, name), quantity)
    return t1


def test_cancelled_item_leaves_the_queue_and_the_total_and_cook_is_told(app, staff):
    t1 = order(app, staff, "Burger", 2)
    before = app.events.latest_id()
    one, other = [i.id for i in app.db.get_open_tab(t1).items]
    app.orders.cancel_items(staff.waiter, t1, [one])
    entry = app.orders.queue_entries(staff.cook, ItemStatus.queued)
    assert [e.label for e in entry] == ["Burger"]                       # only one left
    assert app.db.get_open_tab(t1).total == 14.00
    texts = [e.text for e in app.events.new_for(staff.cook, before)[0]]
    assert any("Burger cancelled" in t for t in texts)
    assert other in entry[0].item_ids


def test_ready_item_can_be_cancelled_but_served_item_cannot(app, staff):
    t1 = order(app, staff, "Burger", 1)
    order(app, staff, "Cola", 1)
    burger, cola = app.db.get_open_tab(t1).items
    app.orders.dequeue(staff.cook, [cola.id])
    app.orders.mark_served(staff.waiter, [cola.id])
    with pytest.raises(RuleViolation, match="already been served"):
        app.orders.cancel_items(staff.waiter, t1, [cola.id])
    app.orders.dequeue(staff.cook, [burger.id])                         # made, waiting to be collected
    app.orders.cancel_items(staff.waiter, t1, [burger.id])
    assert app.orders.ready_for_pickup(staff.waiter) == []
    with pytest.raises(RuleViolation, match="already cancelled"):
        app.orders.cancel_items(staff.waiter, t1, [burger.id])


def test_cancelled_items_do_not_appear_on_the_bill_or_in_reports(app, staff):
    t1 = order(app, staff, "Burger", 1)
    order(app, staff, "Cola", 1)
    burger, cola = app.db.get_open_tab(t1).items
    app.orders.cancel_items(staff.waiter, t1, [burger.id])
    app.orders.dequeue(staff.cook, [cola.id])
    app.orders.mark_served(staff.waiter, [cola.id])
    bill = app.billing.create_bill(staff.waiter, t1)                    # all remaining items are served
    assert bill.total == 3.00
    popular = app.reports.run(staff.manager, "Popular items", "Day", date(2026, 12, 7))
    assert {"Item": "Burger", "Ordered": 1} not in popular


def test_cancelling_everything_frees_the_table_for_the_host(app, staff):
    t1 = order(app, staff, "Burger", 2)
    with pytest.raises(RuleViolation, match="unpaid"):                  # the bug this fixes: table was stuck
        app.floor.set_status(staff.host, t1, TableStatus.dirty)
    ids = [i.id for i in app.db.get_open_tab(t1).items]
    app.orders.cancel_items(staff.waiter, t1, ids)
    with pytest.raises(RuleViolation, match="no items"):
        app.billing.create_bill(staff.waiter, t1)
    app.floor.set_status(staff.host, t1, TableStatus.dirty)
    assert app.floor.my_table(staff.waiter) is None


def test_only_the_tables_own_waiter_can_cancel(app, staff):
    t1 = order(app, staff, "Burger", 1)
    item = app.db.get_open_tab(t1).items[0]
    with pytest.raises(PermissionDenied, match="not assigned to you"):
        app.orders.cancel_items(staff.waiter2, t1, [item.id])
    with pytest.raises(PermissionDenied):
        app.orders.cancel_items(staff.cook, t1, [item.id])
    with pytest.raises(RuleViolation):
        app.orders.cancel_items(staff.waiter, t1, [])
    with pytest.raises(RuleViolation, match="not on this table"):
        app.orders.cancel_items(staff.waiter, t1, [999999])


# ------------------------------------------------- last seen / abandoned logins
def test_abandoned_login_ends_at_the_last_time_it_was_seen(app, staff, clock):
    clock.advance(days=3)                                               # nobody's page checked in for 3 days
    rows = app.reports.run(staff.manager, "Employee hours", "Week", date(2026, 12, 7))
    assert {r["Employee"]: r["Hours"] for r in rows}.get("Wendy Waiter", 0) == 0.0   # not 72 hours
    assert staff.waiter.id not in [w.id for w in app.floor.available_waiters()]
    assert any(r["Activity"] == "Connection lost" for r in app.staff.activity_log(staff.manager))


def test_open_page_keeps_the_employee_on_shift_and_counts_the_hours(app, staff, clock):
    stay_online(app, clock, Session(staff.waiter, clock.now()), minutes=90)
    assert staff.waiter.id in [w.id for w in app.floor.available_waiters()]
    stay_online(app, clock, Session(staff.manager, clock.now()), minutes=1)      # someone else's page runs the clean-up
    rows = app.reports.run(staff.manager, "Employee hours", "Day", date(2026, 12, 7))
    assert {r["Employee"]: r["Hours"] for r in rows}["Wendy Waiter"] == pytest.approx(1.5, abs=0.05)


def test_page_that_comes_back_after_a_gap_is_back_on_shift(app, staff, clock):
    session = Session(staff.waiter, clock.now())
    clock.advance(hours=1)                                              # laptop asleep, no check-ins
    app.auth.heartbeat(session)
    assert app.db.is_clocked_in(staff.waiter.id)
    assert any(r["Activity"] == "Reconnected" for r in app.staff.activity_log(staff.manager))


def test_logging_in_again_quickly_after_closing_the_tab_keeps_one_shift(app, staff, clock):
    clock.advance(seconds=ABANDONED_AFTER.total_seconds() / 2)          # closed the tab, logged in again at once
    app.auth.login("waiter1", "waiter123")
    shifts = app.db.query_one("SELECT COUNT(*) n FROM hours_records WHERE employee_id = ?", (staff.waiter.id,))["n"]
    assert shifts == 1


def test_check_ins_do_not_reset_the_idle_timeout(app, clock):
    session = app.auth.login("waiter1", "waiter123")
    stay_online(app, clock, session, minutes=11)                        # page open but nobody touched it
    with pytest.raises(SessionExpired):
        app.auth.check_still_active(session)


def test_old_databases_get_the_last_seen_column(tmp_path):
    path = str(tmp_path / "old.db")
    old_schema = database.SCHEMA.replace(",\n    last_seen TEXT", "")
    assert "last_seen" not in old_schema
    conn = sqlite3.connect(path)
    conn.executescript(old_schema)
    conn.execute("INSERT INTO employees (name, username, password_hash, role) VALUES ('A', 'a', 'x', 'Waiter')")
    conn.commit()
    conn.close()
    store = database.Store(path)                                        # opens the old file
    store.set_last_seen(1, datetime(2026, 12, 7, 11, 0, 0))
    assert store.query_one("SELECT last_seen FROM employees WHERE id = 1")["last_seen"] == "2026-12-07T11:00:00"
    store.close()
