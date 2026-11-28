"""Pure logic for Kirana Expiry Saver: no Flask, no database here.

Expiry buckets and discount rules are rule based and honest, no ML.
"""
from datetime import date


def days_to_expiry(expiry, today=None):
    """Whole days from today until expiry. Negative means already expired."""
    today = today or date.today()
    return (expiry - today).days


def expiry_status(expiry, today=None):
    """One of: Expired, Urgent (7 days), Expires in 14 days,
    Expires in 30 days, OK."""
    days = days_to_expiry(expiry, today)
    if days < 0:
        return "Expired"
    if days <= 7:
        return "Urgent (7 days)"
    if days <= 14:
        return "Expires in 14 days"
    if days <= 30:
        return "Expires in 30 days"
    return "OK"


def discount_pct(expiry, today=None):
    """Suggested discount. Expired stock is never discounted for sale,
    it must be removed, so it gets 0. Otherwise 20% within 7 days,
    10% within 14 days, 5% within 30 days, 0% after that."""
    days = days_to_expiry(expiry, today)
    if days < 0:
        return 0
    if days <= 7:
        return 20
    if days <= 14:
        return 10
    if days <= 30:
        return 5
    return 0


def suggested_price(selling_price, expiry, today=None):
    """Selling price after the suggested discount, rounded to 2 places."""
    pct = discount_pct(expiry, today)
    return round(float(selling_price) * (1 - pct / 100.0), 2)


def is_clearance_item(expiry, today=None):
    """Only discounted, still safe items go on the public clearance board.
    OK items are not discounted, expired items must not be sold."""
    return discount_pct(expiry, today) > 0


def compute_metrics(items, today=None):
    """Dashboard totals for a list of items.

    Value at risk is the cost value of stock expiring within 30 days,
    including expired stock. Total inventory value is cost value of
    everything on the shelf.
    """
    today = today or date.today()
    buckets = {
        "Expired": 0,
        "Urgent (7 days)": 0,
        "Expires in 14 days": 0,
        "Expires in 30 days": 0,
        "OK": 0,
    }
    bucket_value = {key: 0.0 for key in buckets}
    total_cost_value = 0.0
    total_selling_value = 0.0
    for item in items:
        status = expiry_status(item.expiry_date, today)
        buckets[status] += 1
        cost_value = float(item.quantity) * float(item.cost_price)
        bucket_value[status] += cost_value
        total_cost_value += cost_value
        total_selling_value += float(item.quantity) * float(item.selling_price)
    value_at_risk = (
        bucket_value["Expired"]
        + bucket_value["Urgent (7 days)"]
        + bucket_value["Expires in 14 days"]
        + bucket_value["Expires in 30 days"]
    )
    return {
        "total_items": len(items),
        "total_quantity": sum(int(i.quantity) for i in items),
        "buckets": buckets,
        "bucket_value": bucket_value,
        "total_cost_value": round(total_cost_value, 2),
        "total_selling_value": round(total_selling_value, 2),
        "value_at_risk": round(value_at_risk, 2),
    }


def fefo_groups(items, today=None):
    """First Expiry, First Out: group batches by item name, order each
    group by expiry date soonest first. The first batch in each group
    is the one to sell first. Returns a list of dicts, one per name,
    each with batches in FEFO order and sell_first_id set."""
    today = today or date.today()
    groups = {}
    for item in items:
        key = item.name.strip().lower()
        groups.setdefault(key, []).append(item)
    result = []
    for key in sorted(groups):
        batches = sorted(groups[key], key=lambda i: (i.expiry_date, i.batch or ""))
        sell_first = batches[0] if batches else None
        result.append(
            {
                "name": batches[0].name if batches else key,
                "batches": batches,
                "sell_first_id": sell_first.id if sell_first else None,
                "multi_batch": len(batches) > 1,
            }
        )
    return result
