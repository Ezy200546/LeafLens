"""Create DEMO accounts (only if the database has no users). For presentations, not production.
   Password for all demo accounts: demo12345"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from leaflens import db  # noqa: E402

con = db.connect()
db.init(con)
print("Demo accounts created." if db.seed_demo(con) else "Database already has users; nothing changed.")
