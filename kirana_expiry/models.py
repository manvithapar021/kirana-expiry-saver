"""Database models for Kirana Expiry Saver."""
from flask_sqlalchemy import SQLAlchemy

db = SQLAlchemy()

CATEGORIES = [
    "Grains",
    "Pulses",
    "Oil",
    "Snacks",
    "Dairy",
    "Spices",
    "Personal Care",
    "Beverages",
    "Other",
]


class Item(db.Model):
    """One batch of one stock item on the shelf."""

    __tablename__ = "items"
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(120), nullable=False)
    category = db.Column(db.String(60), nullable=False, default="Other")
    batch = db.Column(db.String(60), nullable=False, default="")
    quantity = db.Column(db.Integer, nullable=False, default=0)
    weight_kg = db.Column(db.Float, nullable=False, default=1.0)
    cost_price = db.Column(db.Float, nullable=False, default=0.0)
    selling_price = db.Column(db.Float, nullable=False, default=0.0)
    expiry_date = db.Column(db.Date, nullable=False)
    supplier = db.Column(db.String(120), nullable=False, default="")


class SavedLog(db.Model):
    """A record of stock saved from expiry: sold at discount, cleared,
    or donated. Value saved is quantity x cost price, the money that
    would otherwise have been lost. Weight saved is quantity x
    weight per item in kg."""

    __tablename__ = "saved_log"
    id = db.Column(db.Integer, primary_key=True)
    item_name = db.Column(db.String(120), nullable=False)
    action = db.Column(db.String(20), nullable=False)  # sold, cleared, donated
    quantity = db.Column(db.Integer, nullable=False, default=0)
    value_saved = db.Column(db.Float, nullable=False, default=0.0)
    weight_saved = db.Column(db.Float, nullable=False, default=0.0)
    recipient = db.Column(db.String(120), nullable=False, default="")
    date = db.Column(db.Date, nullable=False)
