"""Demo seed data for Kirana Expiry Saver.

Runs only when the database is empty. Dates are relative to today,
so the demo always shows a mix of expired, urgent, soon, and OK stock.
Never wipes existing data.
"""
from datetime import date, timedelta

from .models import Item, db

# name, category, batch, qty, weight_kg, cost, selling, days to expiry, supplier
SEED_ROWS = [
    ("Basmati Rice 5kg", "Grains", "R-101", 12, 5.0, 320.0, 380.0, 45, "Sharma Traders"),
    ("Toor Dal 1kg", "Pulses", "D-204", 20, 1.0, 110.0, 140.0, 5, "Sharma Traders"),
    ("Toor Dal 1kg", "Pulses", "D-198", 15, 1.0, 105.0, 140.0, 60, "Sharma Traders"),
    ("Mustard Oil 1L", "Oil", "O-077", 8, 1.0, 150.0, 185.0, 2, "Agrawal Oils"),
    ("Mustard Oil 1L", "Oil", "O-082", 10, 1.0, 152.0, 185.0, 120, "Agrawal Oils"),
    ("Marie Biscuits", "Snacks", "S-311", 30, 0.3, 28.0, 40.0, -3, "City Wholesale"),
    ("Tea Powder 250g", "Beverages", "T-056", 18, 0.25, 95.0, 130.0, 9, "Nilgiri Tea Co"),
    ("Sugar 1kg", "Grains", "G-140", 25, 1.0, 42.0, 55.0, 90, "Sharma Traders"),
    ("Salt 1kg", "Grains", "G-141", 40, 1.0, 22.0, 30.0, 180, "Sharma Traders"),
    ("Wheat Atta 10kg", "Grains", "A-090", 6, 10.0, 380.0, 450.0, 12, "Sharma Traders"),
    ("Bath Soap 100g", "Personal Care", "P-020", 24, 0.1, 32.0, 45.0, 25, "City Wholesale"),
    ("Turmeric Powder 200g", "Spices", "SP-011", 14, 0.2, 48.0, 65.0, 0, "Spice House"),
    ("Milk Powder 500g", "Dairy", "M-033", 9, 0.5, 210.0, 260.0, 18, "Dairy Fresh"),
    ("Potato Chips 150g", "Snacks", "S-320", 22, 0.15, 35.0, 50.0, -1, "City Wholesale"),
    ("Chana Dal 1kg", "Pulses", "D-210", 16, 1.0, 85.0, 110.0, 40, "Sharma Traders"),
]


def seed_data():
    """Insert demo rows only if the items table is empty. Returns count added."""
    if Item.query.count() > 0:
        return 0
    today = date.today()
    for name, category, batch, qty, weight, cost, selling, offset, supplier in SEED_ROWS:
        db.session.add(
            Item(
                name=name,
                category=category,
                batch=batch,
                quantity=qty,
                weight_kg=weight,
                cost_price=cost,
                selling_price=selling,
                expiry_date=today + timedelta(days=offset),
                supplier=supplier,
            )
        )
    db.session.commit()
    return len(SEED_ROWS)
