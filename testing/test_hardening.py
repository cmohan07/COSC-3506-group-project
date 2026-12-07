"""Regression tests for bugs found by stress testing: double-click races, deactivated users,
bad input and HTML in names."""
import threading

import pytest

from restaurant.errors import RestaurantError, RuleViolation, SessionExpired
from restaurant.models import ItemStatus, Role, make_employee
from testing.conftest import item_id, table_id

TRIES = 25


def race(*jobs):
    """Run every job at the same moment in its own thread. Returns the unexpected exceptions."""
    barrier = threading.Barrier(len(jobs))
    unexpected = []

    def run(job):
        barrier.wait()
        try:
            job()
        except RestaurantError:
            pass                                    # a clean refusal is the correct outcome
        except Exception as error:                  # anything else would crash the Streamlit page
            unexpected.append(error)

    threads = [threading.Thread(target=run, args=(job,)) for job in jobs]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()
    return unexpected


def reset_floor(app):
    app.db.execute("UPDATE table_assignments SET released_at = '2026-01-01T00:00:00' WHERE released_at IS NULL")
    app.db.execute("UPDATE tabs SET closed_at = '2026-01-01T00:00:00' WHERE closed_at IS NULL")
    app.db.execute("UPDATE tables_ SET status = 'Ready'")


def count(app, sql, params=()):
    return app.db.query_one(sql, params)["n"]


def test_two_hosts_cannot_put_two_waiters_on_one_table(app, staff):
    tid = table_id(app, 1)
    for _ in range(TRIES):
        reset_floor(app)
        assert race(lambda: app.floor.assign_waiter(staff.host, tid, staff.waiter.id),
                    lambda: app.floor.assign_waiter(staff.host, tid, staff.waiter2.id)) == []
        assert count(app, "SELECT COUNT(*) n FROM table_assignments WHERE table_id=? AND released_at IS NULL", (tid,)) == 1
        assert count(app, "SELECT COUNT(*) n FROM tabs WHERE table_id=? AND closed_at IS NULL", (tid,)) == 1


def test_one_waiter_cannot_get_two_tables_at_once(app, staff):
    t1, t2 = table_id(app, 1), table_id(app, 2)
    for _ in range(TRIES):
        reset_floor(app)
        assert race(lambda: app.floor.assign_waiter(staff.host, t1, staff.waiter.id),
                    lambda: app.floor.assign_waiter(staff.host, t2, staff.waiter.id)) == []
        assert count(app, "SELECT COUNT(*) n FROM table_assignments WHERE waiter_id=? AND released_at IS NULL",
                     (staff.waiter.id,)) == 1


def served_table(app, staff):
    tid = table_id(app, 1)
    app.floor.assign_waiter(staff.host, tid, staff.waiter.id)
    app.orders.add_item(staff.waiter, tid, item_id(app, "Burger"), 1)
    for entry in app.orders.queue_entries(staff.cook, ItemStatus.queued):
        app.orders.dequeue(staff.cook, entry.item_ids)
        app.orders.mark_served(staff.waiter, entry.item_ids)
    return tid


def test_double_payment_is_recorded_once(app, staff):
    for _ in range(TRIES):
        reset_floor(app)
        tid = served_table(app, staff)
        total = app.billing.create_bill(staff.waiter, tid).total
        before = count(app, "SELECT COUNT(*) n FROM payments")
        assert race(lambda: app.billing.record_payment(staff.waiter, tid, total),
                    lambda: app.billing.record_payment(staff.waiter, tid, total)) == []
        assert count(app, "SELECT COUNT(*) n FROM payments") == before + 1


def test_double_create_bill_does_not_crash(app, staff):
    for _ in range(TRIES):
        reset_floor(app)
        tid = served_table(app, staff)
        assert race(lambda: app.billing.create_bill(staff.waiter, tid),
                    lambda: app.billing.create_bill(staff.waiter, tid)) == []


@pytest.mark.parametrize("amount", [float("nan"), float("inf"), 0, -5])
def test_payment_amount_must_be_a_real_positive_number(app, staff, amount):
    tid = served_table(app, staff)
    app.billing.create_bill(staff.waiter, tid)
    with pytest.raises(RuleViolation):
        app.billing.record_payment(staff.waiter, tid, amount)
    assert count(app, "SELECT COUNT(*) n FROM payments") == 0


def test_deactivated_employee_is_logged_out_on_their_next_click(app, staff):
    session = app.auth.login("host", "host1234")
    app.staff.update_profile(staff.manager, staff.host.id, active=False)
    with pytest.raises(SessionExpired, match="deactivated"):
        app.auth.check_still_active(session)
    with pytest.raises(RestaurantError):
        app.auth.login("host", "host1234")


def test_manager_cannot_deactivate_their_own_account(app, staff):
    with pytest.raises(RuleViolation, match="own account"):
        app.staff.update_profile(staff.manager, staff.manager.id, active=False)
    assert app.db.get_employee(staff.manager.id).active


def test_usernames_are_unique_ignoring_case(app, staff):
    with pytest.raises(RuleViolation, match="already in use"):
        app.staff.add_profile(staff.manager, Role.waiter, "Fake", "Manager", "secret12")
    assert app.auth.login("MANAGER", "manager123").employee.id == staff.manager.id


@pytest.mark.parametrize("hours", [-1, "abc", float("nan")])
def test_required_hours_must_be_a_non_negative_number(app, staff, hours):
    with pytest.raises(RuleViolation):
        app.staff.add_profile(staff.manager, Role.cook, "New Cook", "newcook", "secret12", required_hours=hours)


def test_floor_tile_does_not_inject_html_from_names():
    from restaurant.floor import FloorEntry
    from restaurant.models import Table, TableStatus
    from ui.pages import table_tile
    waiter = make_employee(Role.waiter, name="Ann </div><h1>BIG</h1> <Chef> R&D", username="a", password_hash="x")
    html = table_tile(FloorEntry(Table(1, 1, TableStatus.occupied), waiter=waiter))
    assert "<h1>" not in html and "<Chef>" not in html
    assert "&lt;Chef&gt;" in html and "R&amp;D" in html
