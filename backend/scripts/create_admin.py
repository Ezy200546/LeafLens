"""Create an administrator. The password is typed here, never stored in code.
   python scripts/create_admin.py you@example.com"""
import getpass
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from leaflens import db  # noqa: E402

if len(sys.argv) != 2:
    sys.exit("usage: python scripts/create_admin.py EMAIL")
pw = getpass.getpass("Administrator password (min 10 characters): ")
if pw != getpass.getpass("Repeat password: "):
    sys.exit("Passwords do not match.")
con = db.connect()
db.init(con)
try:
    db.create_admin(con, "Administrator", sys.argv[1], pw)
except (ValueError, db.DuplicateEmail) as e:
    sys.exit(str(e) or "That email already exists.")
print("Administrator created.")
