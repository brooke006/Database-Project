"""Exercise web behavior locally, or against a dedicated MySQL schema in CI."""

from contextlib import contextmanager
from decimal import Decimal
from pathlib import Path
from datetime import date
import os
import re
import secrets
import sqlite3
import unittest
from unittest.mock import patch

# A new key for the entire process, never committed as a shared credential.
os.environ["FITTRACK_SECRET_KEY"] = secrets.token_urlsafe(32)

from mysql.connector import IntegrityError

import app as web
from auth import hash_password, verify_password
from db import cursor_for as mysql_cursor
from seed_demo import seed

SCHEMA = Path(__file__).resolve().parents[1] / "sql" / "schema.sql"
USE_MYSQL = os.environ.get("FITTRACK_TEST_MYSQL") == "1"


class LocalCursor:
    """Use SQLite to exercise request behavior locally, translating placeholders only."""

    def __init__(self, cursor):
        self.cursor = cursor

    def execute(self, sql, params=()):
        try:
            return self.cursor.execute(sql.replace("%s", "?"), params)
        except sqlite3.IntegrityError as exc:
            if "UNIQUE constraint" in str(exc):
                raise IntegrityError(msg="duplicate row", errno=1062) from exc
            raise

    def __getattr__(self, name):
        return getattr(self.cursor, name)


class FitTrackTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if USE_MYSQL:
            if os.environ.get("FITTRACK_DB_NAME") != "fittrack_test":
                raise RuntimeError("Integration tests require a dedicated fittrack_test database.")
            with mysql_cursor(write=True) as cur:
                for stmt in SCHEMA.read_text().split(";"):
                    if stmt.strip():
                        cur.execute(stmt)

    def setUp(self):
        if USE_MYSQL:
            self.cursor = mysql_cursor
            with self.cursor(write=True) as cur:
                cur.execute("DELETE FROM Users")
        else:
            sqlite3.register_adapter(Decimal, str)
            sqlite3.register_adapter(date, date.isoformat)
            self.conn = sqlite3.connect(":memory:")
            self.conn.execute("PRAGMA foreign_keys=ON")
            ddl = SCHEMA.read_text()
            ddl = ddl.replace("INT AUTO_INCREMENT PRIMARY KEY", "INTEGER PRIMARY KEY AUTOINCREMENT")
            ddl = re.sub(r"\s+ENGINE=InnoDB DEFAULT CHARSET=utf8mb4", "", ddl)
            ddl = re.sub(r" COMMENT '[^']*'", "", ddl)
            ddl = re.sub(r"^\s*INDEX \w+ \([^\n]+\),\s*\n", "\n", ddl, flags=re.M)
            ddl = ddl.replace("ENUM('Breakfast','Lunch','Dinner','Snack')",
                              "TEXT CHECK (MealType IN ('Breakfast','Lunch','Dinner','Snack'))")
            self.conn.executescript(ddl)

            @contextmanager
            def local_cursor(*, write=False):
                cur = self.conn.cursor()
                try:
                    yield LocalCursor(cur)
                    if write:
                        self.conn.commit()
                except Exception:
                    if write:
                        self.conn.rollback()
                    raise
                finally:
                    cur.close()

            self.cursor = local_cursor
            self.mock = patch.object(web, "cursor_for", local_cursor)
            self.mock.start()
        web.app.config.update(TESTING=True)
        self.client = web.app.test_client()
        self.password = secrets.token_urlsafe(20)

    def tearDown(self):
        if not USE_MYSQL:
            self.mock.stop()
            self.conn.close()

    def post(self, path, data, client=None):
        client = client or self.client
        with client.session_transaction() as sess:
            if "_csrf" not in sess:
                sess["_csrf"] = secrets.token_urlsafe(32)
            token = sess["_csrf"]
        return client.post(path, data={**data, "_csrf": token})

    def signup(self, email="first@example.test", client=None):
        client = client or self.client
        res = self.post("/signup", dict(first_name="Sample", last_name="Person", email=email,
                        dob="2000-01-01", password=self.password), client)
        self.assertEqual(res.status_code, 302)
        with client.session_transaction() as sess:
            return sess["user_id"]

    def test_hashes_are_salted_and_plaintext_rejected(self):
        one = hash_password(self.password)
        two = hash_password(self.password)
        self.assertNotEqual(one, two)
        self.assertNotEqual(one, self.password)
        self.assertTrue(verify_password(one, self.password))
        self.assertFalse(verify_password(one, "incorrect"))
        self.assertFalse(verify_password(self.password, self.password))

    def test_login_logout_and_hashed_signup(self):
        self.signup()
        with self.cursor() as cur:
            cur.execute("SELECT Password FROM Users WHERE Email=%s", ("first@example.test",))
            stored = cur.fetchone()[0]
        self.assertTrue(verify_password(stored, self.password))
        self.assertEqual(self.client.get("/logout").status_code, 405)
        self.assertEqual(self.post("/logout", {}).status_code, 302)
        wrong = self.post("/", {"email":"first@example.test", "password":"bad"})
        self.assertIn(b"Invalid email or password", wrong.data)
        ok = self.post("/", {"email":"first@example.test", "password":self.password})
        self.assertEqual(ok.status_code, 302)
        self.assertEqual(self.client.get("/dashboard").status_code, 200)

    def test_unsigned_requests_and_get_deletes_rejected(self):
        self.assertEqual(self.client.get("/dashboard").status_code, 302)
        self.signup()
        res = self.client.post("/logout", data={"_csrf":"wrong"})
        self.assertEqual(res.status_code, 400)
        res = self.client.post("/logout", data={"_csrf":"é"})
        self.assertEqual(res.status_code, 400)
        self.assertEqual(self.client.get("/delete_meal/1").status_code, 405)

    def test_all_log_forms_and_dashboard(self):
        self.signup()
        records = [
            ("/add_meal", dict(meal_name="Sample lunch", meal_date="2025-01-06", meal_type="Lunch",
                              calories="450", protein="25", carbs="50", fat="15")),
            ("/add_workout", dict(workout_date="2025-01-06", workout_type="Strength", duration="35", notes="")),
            ("/add_weight", dict(measurement_date="2025-01-06", weight="170", notes="")),
            ("/add_sleep", dict(log_date="2025-01-06", sleep_hours="8", energy_level="8", notes="")),
            ("/add_water", dict(log_date="2025-01-06", ounces="60")),
            ("/add_goal", dict(goal_type="Weekly Workouts", target_value="4", current_value="2",
                               start_date="2025-01-06", target_date="", notes="")),
        ]
        for path, values in records:
            page = self.client.get(path)
            self.assertIn(b'name="_csrf"', page.data)
            self.assertEqual(self.post(path, values).status_code, 302, path)
        page = self.client.get("/dashboard")
        self.assertEqual(page.status_code, 200)
        self.assertIn(b"Sample lunch", page.data)
        self.assertIn(b"Weekly Workouts", page.data)
        self.assertIn(b"no-store", page.headers["Cache-Control"].encode())

    def test_cross_user_deletions_denied_and_cascade_works(self):
        owner_id = self.signup()
        self.post("/add_meal", dict(meal_name="Private sample", meal_date="2025-01-06",
                                  meal_type="Lunch", calories="400", protein="25", carbs="40", fat="10"))
        with self.cursor() as cur:
            cur.execute("SELECT MealID FROM Meals WHERE UserID=%s", (owner_id,))
            meal_id = cur.fetchone()[0]
        other_client = web.app.test_client()
        self.signup("second@example.test", other_client)
        self.assertNotIn(b"Private sample", other_client.get("/dashboard").data)
        self.post(f"/delete_meal/{meal_id}", {}, other_client)
        self.assertIn(b"Private sample", self.client.get("/dashboard").data)
        self.post(f"/delete_meal/{meal_id}", {})
        with self.cursor() as cur:
            cur.execute("SELECT COUNT(*) FROM MealNutrition WHERE MealID=%s", (meal_id,))
            self.assertEqual(cur.fetchone()[0], 0)

    def test_invalid_values_are_not_saved(self):
        self.signup()
        self.assertEqual(self.post("/add_sleep", dict(log_date="2025-01-06", sleep_hours="25",
                                                        energy_level="7", notes="")).status_code, 400)
        self.assertEqual(self.post("/add_meal", dict(meal_name="Invalid", meal_date="2025-01-06",
                              meal_type="Lunch", calories="-1", protein="25", carbs="50", fat="15")).status_code, 400)
        self.assertEqual(self.post("/add_goal", dict(goal_type="Goal",target_value="8",current_value="3",
                              start_date="2025-02-01", target_date="2025-01-01", notes="")).status_code, 400)
        with self.cursor() as cur:
            cur.execute("SELECT COUNT(*) FROM Meals")
            self.assertEqual(cur.fetchone()[0], 0)

    def test_profile_requires_current_password_to_change_email_or_password(self):
        self.signup()
        form = dict(first_name="New", last_name="Name", email="changed@example.test",
                    dob="2000-01-01", password=secrets.token_urlsafe(16), current_password="wrong")
        result = self.post("/profile", form)
        self.assertIn(b"Enter your current password", result.data)
        form["current_password"] = self.password
        self.assertEqual(self.post("/profile", form).status_code, 302)
        self.post("/logout", {})
        ok = self.post("/", {"email":form["email"],"password":form["password"]})
        self.assertEqual(ok.status_code, 302)

    def test_synthetic_seed_and_no_duplicate_seed(self):
        with patch("seed_demo.cursor_for", self.cursor):
            emails = seed(self.password)
            self.assertEqual(len(emails), 3)
            with self.assertRaises(ValueError):
                seed(self.password)
        with self.cursor() as cur:
            cur.execute("SELECT COUNT(*) FROM Meals")
            self.assertEqual(cur.fetchone()[0], 3 * 28 * 3)
            cur.execute("SELECT COUNT(DISTINCT Password) FROM Users")
            self.assertEqual(cur.fetchone()[0], 3)


if __name__ == "__main__":
    unittest.main()
