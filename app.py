from datetime import date
from decimal import Decimal, InvalidOperation
from functools import wraps
import os
import secrets

from flask import Flask, abort, redirect, render_template, request, session, url_for
from mysql.connector import IntegrityError

from auth import hash_password, verify_password
from db import cursor_for

app = Flask(__name__)
secret_key = os.environ.get("FITTRACK_SECRET_KEY", "")
if len(secret_key) < 32:
    raise RuntimeError("Set FITTRACK_SECRET_KEY to a random value of at least 32 characters.")
app.config.update(
    SECRET_KEY=secret_key,
    SESSION_COOKIE_HTTPONLY=True,
    SESSION_COOKIE_SAMESITE="Lax",
    SESSION_COOKIE_SECURE=os.environ.get("FITTRACK_HTTPS") == "1",
    MAX_CONTENT_LENGTH=64 * 1024,
)


def csrf_token():
    if "_csrf" not in session:
        session["_csrf"] = secrets.token_urlsafe(32)
    return session["_csrf"]


app.jinja_env.globals["csrf_token"] = csrf_token


@app.before_request
def protect_forms():
    if request.method == "POST":
        expected = session.get("_csrf", "")
        supplied = request.form.get("_csrf", "")
        if not expected or not supplied or not supplied.isascii() or not secrets.compare_digest(expected, supplied):
            abort(400, "Invalid or expired form. Please reload and try again.")


@app.after_request
def no_private_cache(response):
    # User-entered fitness information should not be cached on shared devices.
    response.headers["Cache-Control"] = "no-store"
    response.headers["X-Content-Type-Options"] = "nosniff"
    return response


def login_required(handler):
    @wraps(handler)
    def wrapped(*args, **kwargs):
        if "user_id" not in session:
            return redirect(url_for("login"))
        return handler(*args, **kwargs)
    return wrapped


def text_field(name, maximum, *, required=True):
    value = request.form.get(name, "").strip()
    if (required and not value) or len(value) > maximum:
        abort(400, f"Invalid value for {name.replace('_', ' ')}.")
    return value


def date_field(name, *, required=True):
    value = request.form.get(name, "").strip()
    if not value and not required:
        return None
    try:
        return date.fromisoformat(value)
    except ValueError:
        abort(400, f"Invalid date for {name.replace('_', ' ')}.")


def number_field(name, minimum, maximum, *, integer=False):
    try:
        value = int(request.form[name]) if integer else Decimal(request.form[name])
        if not integer and not value.is_finite():
            raise ValueError
        if not minimum <= value <= maximum:
            raise ValueError
        return value
    except (ValueError, InvalidOperation):
        abort(400, f"Invalid value for {name.replace('_', ' ')}.")


def email_field():
    value = text_field("email", 100).lower()
    if value.count("@") != 1 or not all(value.split("@")) or any(c.isspace() for c in value):
        abort(400, "Invalid email address.")
    return value


def begin_session(user_id, name):
    session.clear()
    session["user_id"] = user_id
    session["user_name"] = name


@app.route("/", methods=["GET", "POST"])
def login():
    error = None
    if request.method == "POST":
        email = email_field()
        password = request.form.get("password", "")
        with cursor_for() as cursor:
            cursor.execute("SELECT UserID, FirstName, Password FROM Users WHERE Email = %s", (email,))
            user = cursor.fetchone()
        if user and len(password) <= 256 and verify_password(user[2], password):
            begin_session(user[0], user[1])
            return redirect(url_for("dashboard"))
        error = "Invalid email or password."
    return render_template("login.html", error=error)


@app.route("/signup", methods=["GET", "POST"])
def signup():
    error = None
    if request.method == "POST":
        first = text_field("first_name", 50)
        last = text_field("last_name", 50)
        email = email_field()
        dob = date_field("dob")
        try:
            password_hash = hash_password(request.form.get("password", ""))
            with cursor_for(write=True) as cursor:
                cursor.execute("""
                    INSERT INTO Users (FirstName, LastName, Email, DateOfBirth, Password)
                    VALUES (%s, %s, %s, %s, %s)
                """, (first, last, email, dob, password_hash))
                user_id = cursor.lastrowid
            begin_session(user_id, first)
            return redirect(url_for("dashboard"))
        except ValueError as exc:
            error = str(exc)
        except IntegrityError as exc:
            if exc.errno != 1062:
                raise
            error = "Email already exists. Try logging in."
    return render_template("signup.html", error=error)


@app.route("/dashboard")
@login_required
def dashboard():
    user_id = session["user_id"]
    with cursor_for() as cursor:
        cursor.execute("""
            SELECT Meals.MealID, Meals.MealName, Meals.MealDate, Meals.MealType, MealNutrition.Calories
            FROM Meals
            JOIN MealNutrition ON Meals.MealID = MealNutrition.MealID
            WHERE Meals.UserID = %s ORDER BY Meals.MealDate DESC
        """, (user_id,))
        meals = cursor.fetchall()

        cursor.execute("""
            SELECT WorkoutID, WorkoutDate, WorkoutType, DurationMin
            FROM Workouts WHERE UserID = %s ORDER BY WorkoutDate DESC
        """, (user_id,))
        workouts = cursor.fetchall()

        cursor.execute("""
            SELECT MeasurementID, MeasurementDate, WeightLbs FROM BodyMeasurements
            WHERE UserID = %s ORDER BY MeasurementDate DESC
        """, (user_id,))
        weights = cursor.fetchall()

        cursor.execute("""
            SELECT LogDate, SleepHours, EnergyLevel FROM RecoveryLogs
            WHERE UserID = %s ORDER BY LogDate DESC
        """, (user_id,))
        sleep = cursor.fetchall()

        cursor.execute("""
            SELECT LogDate, OuncesConsumed FROM WaterLogs
            WHERE UserID = %s ORDER BY LogDate DESC
        """, (user_id,))
        water = cursor.fetchall()

        cursor.execute("""
            SELECT GoalID, GoalType, TargetValue, CurrentValue, TargetDate
            FROM Goals WHERE UserID = %s ORDER BY StartDate DESC
        """, (user_id,))
        goals = cursor.fetchall()

    return render_template("dashboard.html", meals=meals, workouts=workouts,
                           weights=weights, sleep=sleep, water=water, goals=goals)


@app.route("/add_meal", methods=["GET", "POST"])
@login_required
def add_meal():
    if request.method == "POST":
        meal_type = text_field("meal_type", 20)
        if meal_type not in {"Breakfast", "Lunch", "Dinner", "Snack"}:
            abort(400, "Invalid meal type.")
        meal = (session["user_id"], text_field("meal_name", 100), date_field("meal_date"), meal_type)
        nutrition = tuple(number_field(name, 0, 100000, integer=True)
                          for name in ("calories", "protein", "carbs", "fat"))
        # Both rows are saved in one transaction, or neither is saved.
        with cursor_for(write=True) as cursor:
            cursor.execute("""
                INSERT INTO Meals (UserID, MealName, MealDate, MealType)
                VALUES (%s, %s, %s, %s)
            """, meal)
            cursor.execute("""
                INSERT INTO MealNutrition (MealID, Calories, ProteinG, CarbsG, FatG)
                VALUES (%s, %s, %s, %s, %s)
            """, (cursor.lastrowid, *nutrition))
        return redirect(url_for("dashboard"))
    return render_template("add_meal.html")


@app.post("/delete_meal/<int:meal_id>")
@login_required
def delete_meal(meal_id):
    with cursor_for(write=True) as cursor:
        cursor.execute("DELETE FROM Meals WHERE MealID = %s AND UserID = %s",
                       (meal_id, session["user_id"]))
    return redirect(url_for("dashboard"))


@app.route("/add_workout", methods=["GET", "POST"])
@login_required
def add_workout():
    if request.method == "POST":
        with cursor_for(write=True) as cursor:
            cursor.execute("""
                INSERT INTO Workouts (UserID, WorkoutDate, WorkoutType, DurationMin, Notes)
                VALUES (%s, %s, %s, %s, %s)
            """, (session["user_id"], date_field("workout_date"),
                  text_field("workout_type", 50), number_field("duration", 1, 1440, integer=True),
                  text_field("notes", 2000, required=False)))
        return redirect(url_for("dashboard"))
    return render_template("add_workout.html")


@app.post("/delete_workout/<int:workout_id>")
@login_required
def delete_workout(workout_id):
    with cursor_for(write=True) as cursor:
        cursor.execute("DELETE FROM Workouts WHERE WorkoutID = %s AND UserID = %s",
                       (workout_id, session["user_id"]))
    return redirect(url_for("dashboard"))


@app.route("/add_weight", methods=["GET", "POST"])
@login_required
def add_weight():
    if request.method == "POST":
        with cursor_for(write=True) as cursor:
            cursor.execute("""
                INSERT INTO BodyMeasurements (UserID, MeasurementDate, WeightLbs, Notes)
                VALUES (%s, %s, %s, %s)
            """, (session["user_id"], date_field("measurement_date"),
                  number_field("weight", Decimal("0.01"), Decimal("9999.99")),
                  text_field("notes", 2000, required=False)))
        return redirect(url_for("dashboard"))
    return render_template("add_weight.html")


@app.post("/delete_weight/<int:measurement_id>")
@login_required
def delete_weight(measurement_id):
    with cursor_for(write=True) as cursor:
        cursor.execute("DELETE FROM BodyMeasurements WHERE MeasurementID = %s AND UserID = %s",
                       (measurement_id, session["user_id"]))
    return redirect(url_for("dashboard"))


@app.route("/add_sleep", methods=["GET", "POST"])
@login_required
def add_sleep():
    if request.method == "POST":
        with cursor_for(write=True) as cursor:
            cursor.execute("""
                INSERT INTO RecoveryLogs (UserID, LogDate, SleepHours, EnergyLevel, Notes)
                VALUES (%s, %s, %s, %s, %s)
            """, (session["user_id"], date_field("log_date"),
                  number_field("sleep_hours", 0, 24), number_field("energy_level", 1, 10, integer=True),
                  text_field("notes", 2000, required=False)))
        return redirect(url_for("dashboard"))
    return render_template("add_sleep.html")


@app.route("/add_water", methods=["GET", "POST"])
@login_required
def add_water():
    if request.method == "POST":
        with cursor_for(write=True) as cursor:
            cursor.execute("""
                INSERT INTO WaterLogs (UserID, LogDate, OuncesConsumed)
                VALUES (%s, %s, %s)
            """, (session["user_id"], date_field("log_date"),
                  number_field("ounces", 1, 300, integer=True)))
        return redirect(url_for("dashboard"))
    return render_template("add_water.html")


@app.route("/add_goal", methods=["GET", "POST"])
@login_required
def add_goal():
    if request.method == "POST":
        start = date_field("start_date")
        target = date_field("target_date", required=False)
        if target is not None and target < start:
            abort(400, "Target date cannot be before the start date.")
        with cursor_for(write=True) as cursor:
            cursor.execute("""
                INSERT INTO Goals (UserID, GoalType, TargetValue, CurrentValue, StartDate, TargetDate, Notes)
                VALUES (%s, %s, %s, %s, %s, %s, %s)
            """, (session["user_id"], text_field("goal_type", 100),
                  number_field("target_value", 0, 99999999), number_field("current_value", 0, 99999999),
                  start, target, text_field("notes", 2000, required=False)))
        return redirect(url_for("dashboard"))
    return render_template("add_goal.html")


@app.post("/delete_goal/<int:goal_id>")
@login_required
def delete_goal(goal_id):
    with cursor_for(write=True) as cursor:
        cursor.execute("DELETE FROM Goals WHERE GoalID = %s AND UserID = %s",
                       (goal_id, session["user_id"]))
    return redirect(url_for("dashboard"))


@app.route("/profile", methods=["GET", "POST"])
@login_required
def profile():
    with cursor_for() as cursor:
        cursor.execute("SELECT FirstName, LastName, Email, DateOfBirth, Password FROM Users WHERE UserID=%s",
                       (session["user_id"],))
        user = cursor.fetchone()
    if not user:
        session.clear()
        return redirect(url_for("login"))
    error = None
    if request.method == "POST":
        first, last = text_field("first_name", 50), text_field("last_name", 50)
        email, dob = email_field(), date_field("dob")
        new_password = request.form.get("password", "")
        current_password = request.form.get("current_password", "")
        if (email != user[2] or new_password) and (
            len(current_password) > 256 or not verify_password(user[4], current_password)
        ):
            error = "Enter your current password to change your email or password."
        else:
            try:
                new_hash = hash_password(new_password) if new_password else user[4]
                with cursor_for(write=True) as cursor:
                    cursor.execute("""
                        UPDATE Users SET FirstName=%s, LastName=%s, Email=%s, DateOfBirth=%s, Password=%s
                        WHERE UserID=%s
                    """, (first, last, email, dob, new_hash, session["user_id"]))
                session["user_name"] = first
                return redirect(url_for("profile"))
            except ValueError as exc:
                error = str(exc)
            except IntegrityError as exc:
                if exc.errno != 1062:
                    raise
                error = "That email is already in use."
    return render_template("profile.html", user=user[:4], error=error)


@app.post("/logout")
@login_required
def logout():
    session.clear()
    return redirect(url_for("login"))


if __name__ == "__main__":
    app.run(host="127.0.0.1", debug=False)
