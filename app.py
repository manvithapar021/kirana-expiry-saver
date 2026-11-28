"""Local run entry point: python app.py"""
from kirana_expiry.app import app

if __name__ == "__main__":
    app.run(debug=True)
