"""Create explicitly synthetic records using locally chosen demo credentials."""

from datetime import date, timedelta
from getpass import getpass

from auth import hash_password
from db import cursor_for


def seed(password):
    if not 12 <= len(password) <= 256:
        raise ValueError("Choose a password with 12–256 characters.")
    start = date(2025, 1, 6)
    emails = tuple(f"demo{i}@example.test" for i in range(1, 4))
    with cursor_for(write=True) as cur:
        cur.execute("SELECT UserID FROM Users WHERE Email IN (%s, %s, %s)", emails)
        if cur.fetchall():
            raise ValueError("Demo accounts already exist. No records were changed.")
        for i, email in enumerate(emails, start=1):
            cur.execute(
                "INSERT INTO Users (FirstName, LastName, Email, DateOfBirth, Password) VALUES (%s,%s,%s,%s,%s)",
                ("Demo", f"User {i}", email, date(2000, 1, 1), hash_password(password)),
            )
            user_id = cur.lastrowid
            for day in range(28):
                when = start + timedelta(days=day)
                for meal, kind, calories, protein, carbs, fat in (
                    ("Oatmeal", "Breakfast", 320, 12, 48, 9),
                    ("Chicken and rice", "Lunch", 510, 35, 57, 15),
                    ("Bean and vegetable bowl", "Dinner", 480, 21, 65, 15),
                ):
                    cur.execute("INSERT INTO Meals (UserID,MealName,MealDate,MealType) VALUES (%s,%s,%s,%s)",
                                (user_id, meal, when, kind))
                    cur.execute("INSERT INTO MealNutrition (MealID,Calories,ProteinG,CarbsG,FatG) VALUES (%s,%s,%s,%s,%s)",
                                (cur.lastrowid, calories + i * 10, protein, carbs, fat))
                cur.execute("INSERT INTO RecoveryLogs (UserID,LogDate,SleepHours,EnergyLevel) VALUES (%s,%s,%s,%s)",
                            (user_id, when, 7 + (day % 3) * .5, 6 + day % 4))
                cur.execute("INSERT INTO WaterLogs (UserID,LogDate,OuncesConsumed) VALUES (%s,%s,%s)",
                            (user_id, when, 50 + day % 4 * 5))
                if day % 2 == 0:
                    cur.execute("INSERT INTO Workouts (UserID,WorkoutDate,WorkoutType,DurationMin) VALUES (%s,%s,%s,%s)",
                                (user_id, when, "Strength", 35 + day % 3 * 5))
                    workout_id = cur.lastrowid
                    cur.execute("INSERT INTO Exercises (WorkoutID,ExerciseName,Sets,Reps,WeightLbs) VALUES (%s,%s,%s,%s,%s)",
                                (workout_id, "Sample lift", 3, 10, 20 + day))
                if day % 7 == 0:
                    cur.execute("INSERT INTO BodyMeasurements (UserID,MeasurementDate,WeightLbs) VALUES (%s,%s,%s)",
                                (user_id, when, 150 + i * 10 + day / 10))
            cur.execute("INSERT INTO Goals (UserID,GoalType,TargetValue,CurrentValue,StartDate) VALUES (%s,%s,%s,%s,%s)",
                        (user_id, "Weekly Workouts", 4, 2, start))
    return emails


if __name__ == "__main__":
    try:
        password = getpass("Choose a local demo login password (12+ characters): ")
        if password != getpass("Confirm demo login password: "):
            raise ValueError("Passwords do not match.")
        emails = seed(password)
        print("Created synthetic demo accounts:", ", ".join(emails))
    except ValueError as exc:
        raise SystemExit(str(exc))
