"""Create the tables (safe to re-run; never drops anything).   python scripts/init_db.py"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from leaflens import db  # noqa: E402

con = db.connect()
db.init(con)
con.close()
print("Database ready.")
