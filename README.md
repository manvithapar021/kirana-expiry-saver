# Kirana Expiry Saver

Small kirana shops lose money on expired stock. Most track it on paper, or not at all, and new stock gets sold while old stock expires in the back. Kirana Expiry Saver fixes that: it flags stock expiring soon, tells the shopkeeper which batch to sell first, suggests a discount to clear it, and shows exactly how much money and food was saved.

## The problem it solves

- Stock expires unnoticed, and the shop loses the full cost value.
- Old batches sit behind new ones and expire first.
- Discounts are guessed, so stock that could have been sold at 10% off is thrown away.
- There is no record of what was saved, cleared, or donated.

## Features

- Add, edit, and delete stock items: name, category, batch, quantity, weight per item, cost price, selling price, expiry date, supplier.
- Expiry classification: Expired, Urgent (7 days), Expires in 14 days, Expires in 30 days, OK. The dashboard shows counts and cost value at risk for each bucket, total inventory value, and expired value.
- Discount suggestions, rule based: 20% off if expiring in 7 days or less, 10% off in 8 to 14 days, 5% off in 15 to 30 days, no discount otherwise. Expired stock is never discounted for sale, it must be removed. Each item shows its suggested selling price.
- Search and filter by name, category, and expiry status. Stock is sorted by expiry date, soonest first.
- Daily Excel report export (openpyxl, 4 sheets: Summary, Expiring Soon, Expired, Full Inventory) with the same metrics.
- Demo data seeds on first run only, if the database is empty. It never wipes user-added data on restart.

## The twists

### 1. FEFO picking guide: First Expiry, First Out

When the same item has multiple batches, the dashboard shows them in expiry order and flags the soonest-expiring batch with "Sell this batch first". The item page shows the same order. This stops new stock being sold while old stock expires in the back.

### 2. Shareable Clearance Board

A public, no-login page at `/clearance` lists only the discounted, still-safe expiring items, with suggested price, expiry date, and quantity, in a clean mobile-friendly layout. The dashboard has a "Copy clearance link" button, so a shopkeeper can share the board on WhatsApp and actually clear the stock. OK items are not on the board, and expired items are never listed for sale.

### 3. Waste Saved dashboard

When an item is marked Sold at discount, Cleared, or Donated, it is logged. The dashboard shows total value saved from expiry (quantity x cost price), number of items saved, and estimated kg of food saved.

- Weight uses each item's weight field. Assumption: if no weight is given, 1 kg per item is used, and the dashboard states that.
- Donate: for items expiring soon but still safe, choose Donated, add a recipient (for example a local food bank or NGO), date, and quantity. Donations are listed on the `/donations` page with recipient and kg donated.

## Stack

Python, Flask, SQLAlchemy, SQLite, Pandas, openpyxl, HTML, CSS, JavaScript, Bootstrap 5. No login needed for the demo. No ML, the rules above are plain logic.

## Run locally

```bash
pip install -r requirements.txt
python app.py
```

Open http://127.0.0.1:5000

## Tests

```bash
pip install -r requirements-dev.txt
pytest tests/ -v
```

## Deploy on Render

This repo is ready for Render Blueprint: `render.yaml` (plan: free), `Procfile`, `runtime.txt`, and `wsgi.py` are included.

1. Sign in to Render, Dashboard, New, Blueprint, pick `kirana-expiry-saver`, Apply.
2. Wait for the first build, then open the URL.

Note: data is demo SQLite, stored on the free tier. It is ephemeral on Render, so demo data re-seeds on a fresh deploy and user-added data is lost on redeploy. Do not use it for real shop records without a hosted database.

## Resume bullet

Built Kirana Expiry Saver (Flask, SQLAlchemy, Pandas), a stock tracker for small kirana shops that flags expiry, suggests rule-based discounts, and exports a 4-sheet Excel report; added a FEFO picking guide, a shareable clearance board, and a waste-saved dashboard.
