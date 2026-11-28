"""Tests for Kirana Expiry Saver."""
import io
from datetime import date, timedelta

import pandas as pd
import pytest

from kirana_expiry.app import create_app
from kirana_expiry.logic import (
    compute_metrics,
    discount_pct,
    expiry_status,
    fefo_groups,
    is_clearance_item,
    suggested_price,
)
from kirana_expiry.models import Item, SavedLog, db

TODAY = date.today()


def _item(name="Toor Dal 1kg", days=10, qty=10, cost=100.0, selling=140.0, batch="B1"):
    return Item(
        name=name,
        category="Pulses",
        batch=batch,
        quantity=qty,
        weight_kg=1.0,
        cost_price=cost,
        selling_price=selling,
        expiry_date=TODAY + timedelta(days=days),
        supplier="Test Traders",
    )


@pytest.fixture
def client():
    app = create_app({"SQLALCHEMY_DATABASE_URI": "sqlite:///:memory:"})
    app.config["TESTING"] = True
    with app.app_context():
        db.create_all()
        yield app.test_client()
        db.session.remove()
        db.drop_all()


def _add(client, **kwargs):
    data = {
        "name": "Toor Dal 1kg",
        "category": "Pulses",
        "batch": "B1",
        "quantity": "10",
        "weight_kg": "1.0",
        "cost_price": "100",
        "selling_price": "140",
        "expiry_date": (TODAY + timedelta(days=10)).isoformat(),
        "supplier": "Test Traders",
    }
    data.update(kwargs)
    return client.post("/add", data=data, follow_redirects=True)


# Expiry classification, all buckets
def test_expiry_expired():
    assert expiry_status(TODAY - timedelta(days=1)) == "Expired"


def test_expiry_urgent_7_days():
    assert expiry_status(TODAY + timedelta(days=0)) == "Urgent (7 days)"
    assert expiry_status(TODAY + timedelta(days=7)) == "Urgent (7 days)"


def test_expiry_14_days():
    assert expiry_status(TODAY + timedelta(days=8)) == "Expires in 14 days"
    assert expiry_status(TODAY + timedelta(days=14)) == "Expires in 14 days"


def test_expiry_30_days():
    assert expiry_status(TODAY + timedelta(days=15)) == "Expires in 30 days"
    assert expiry_status(TODAY + timedelta(days=30)) == "Expires in 30 days"


def test_expiry_ok():
    assert expiry_status(TODAY + timedelta(days=31)) == "OK"


# Discount logic
def test_discount_rules():
    assert discount_pct(TODAY + timedelta(days=3)) == 20
    assert discount_pct(TODAY + timedelta(days=10)) == 10
    assert discount_pct(TODAY + timedelta(days=20)) == 5
    assert discount_pct(TODAY + timedelta(days=60)) == 0
    assert discount_pct(TODAY - timedelta(days=2)) == 0  # expired: never sold


def test_suggested_price():
    assert suggested_price(140.0, TODAY + timedelta(days=3)) == 112.0
    assert suggested_price(140.0, TODAY + timedelta(days=10)) == 126.0
    assert suggested_price(140.0, TODAY + timedelta(days=60)) == 140.0


# CRUD
def test_add_item_shows_on_dashboard(client):
    resp = _add(client)
    assert resp.status_code == 200
    assert b"Toor Dal 1kg" in resp.data


def test_edit_item(client):
    _add(client)
    resp = client.post(
        "/edit/1",
        data={
            "name": "Toor Dal 1kg",
            "category": "Pulses",
            "batch": "B2",
            "quantity": "5",
            "weight_kg": "1.0",
            "cost_price": "100",
            "selling_price": "140",
            "expiry_date": (TODAY + timedelta(days=5)).isoformat(),
            "supplier": "Test Traders",
        },
        follow_redirects=True,
    )
    assert resp.status_code == 200
    assert b"B2" in resp.data


def test_delete_item(client):
    _add(client)
    resp = client.post("/delete/1", follow_redirects=True)
    assert resp.status_code == 200
    assert b"Toor Dal 1kg" not in resp.data


def test_search_and_filter(client):
    _add(client, name="Basmati Rice 5kg", category="Grains")
    _add(client, name="Toor Dal 1kg", category="Pulses")
    resp = client.get("/?q=Rice")
    assert b"Basmati Rice" in resp.data
    assert b"Toor Dal" not in resp.data


# Dashboard metrics and value at risk
def test_metrics_value_at_risk():
    items = [_item(days=-2, qty=5, cost=100.0), _item(days=3, qty=10, cost=100.0), _item(days=60, qty=2, cost=100.0)]
    metrics = compute_metrics(items)
    assert metrics["buckets"]["Expired"] == 1
    assert metrics["buckets"]["Urgent (7 days)"] == 1
    assert metrics["buckets"]["OK"] == 1
    # value at risk: expired 500 + urgent 1000, OK stock excluded
    assert metrics["value_at_risk"] == 1500.0
    assert metrics["total_cost_value"] == 1700.0


# FEFO picking guide
def test_fefo_oldest_batch_first():
    items = [
        _item(name="Mustard Oil 1L", days=60, batch="O-082"),
        _item(name="Mustard Oil 1L", days=2, batch="O-077"),
        _item(name="Mustard Oil 1L", days=20, batch="O-080"),
    ]
    groups = fefo_groups(items)
    assert len(groups) == 1
    batches = groups[0]["batches"]
    assert [b.batch for b in batches] == ["O-077", "O-080", "O-082"]
    assert groups[0]["sell_first_id"] == items[1].id or batches[0].batch == "O-077"
    assert groups[0]["multi_batch"] is True


def test_fefo_flag_on_dashboard(client):
    _add(client, name="Mustard Oil 1L", batch="O-082", expiry_date=(TODAY + timedelta(days=60)).isoformat())
    _add(client, name="Mustard Oil 1L", batch="O-077", expiry_date=(TODAY + timedelta(days=2)).isoformat())
    resp = client.get("/")
    assert b"Sell this batch first" in resp.data
    assert b"FEFO" in resp.data


# Clearance board
def test_clearance_lists_only_discounted():
    assert is_clearance_item(TODAY + timedelta(days=5)) is True
    assert is_clearance_item(TODAY + timedelta(days=60)) is False
    assert is_clearance_item(TODAY - timedelta(days=1)) is False


def test_clearance_page_hides_ok_and_expired(client):
    _add(client, name="Urgent Tea", batch="T1", expiry_date=(TODAY + timedelta(days=4)).isoformat())
    _add(client, name="Safe Rice", batch="R1", expiry_date=(TODAY + timedelta(days=90)).isoformat())
    _add(client, name="Old Biscuits", batch="S1", expiry_date=(TODAY - timedelta(days=2)).isoformat())
    resp = client.get("/clearance")
    assert b"Urgent Tea" in resp.data
    assert b"Safe Rice" not in resp.data
    assert b"Old Biscuits" not in resp.data


# Waste saved
def test_waste_saved_on_donated(client):
    _add(client, quantity="10", weight_kg="1.0", cost_price="100")
    resp = client.post(
        "/item/1/action",
        data={"action": "donated", "quantity": "4", "recipient": "Local food bank"},
        follow_redirects=True,
    )
    assert resp.status_code == 200
    resp = client.get("/donations")
    assert b"Local food bank" in resp.data
    assert b"donated" in resp.data
    resp = client.get("/")
    assert b"400" in resp.data  # 4 x Rs 100 saved
    assert b"4.0" in resp.data or b"4 kg" in resp.data


def test_waste_saved_on_sold_at_discount(client):
    _add(client, quantity="10", weight_kg="0.5", cost_price="100")
    client.post("/item/1/action", data={"action": "sold", "quantity": "2"}, follow_redirects=True)
    resp = client.get("/donations")
    assert b"sold" in resp.data
    assert b"200" in resp.data  # 2 x Rs 100


# Excel export
def test_excel_export_sheets(client):
    _add(client, name="Urgent Tea", batch="T1", expiry_date=(TODAY + timedelta(days=4)).isoformat())
    _add(client, name="Old Biscuits", batch="S1", expiry_date=(TODAY - timedelta(days=2)).isoformat())
    resp = client.get("/report.xlsx")
    assert resp.status_code == 200
    book = pd.ExcelFile(io.BytesIO(resp.data))
    assert book.sheet_names == ["Summary", "Expiring Soon", "Expired", "Full Inventory"]
    full = pd.read_excel(io.BytesIO(resp.data), sheet_name="Full Inventory")
    assert len(full) == 2
    expired = pd.read_excel(io.BytesIO(resp.data), sheet_name="Expired")
    assert len(expired) == 1
    assert expired.iloc[0]["Name"] == "Old Biscuits"


def test_dashboard_returns_200(client):
    assert client.get("/").status_code == 200
    assert client.get("/clearance").status_code == 200
