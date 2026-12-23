-- Read-only examples. Replace the demo email with the intended local sample account.
SET @user_id = (SELECT UserID FROM Users WHERE Email = 'demo1@example.test');

-- Daily calorie totals: join meals to their one-to-one nutrition records.
SELECT m.MealDate, SUM(n.Calories) AS DailyCalories
FROM Meals m JOIN MealNutrition n ON m.MealID = n.MealID
WHERE m.UserID = @user_id
GROUP BY m.MealDate
ORDER BY m.MealDate;

-- Weekly average of daily protein totals, rather than an average per meal.
WITH daily AS (
    SELECT m.MealDate, SUM(n.ProteinG) AS DailyProtein
    FROM Meals m JOIN MealNutrition n ON m.MealID = n.MealID
    WHERE m.UserID = @user_id
    GROUP BY m.MealDate
)
SELECT YEARWEEK(MealDate, 3) AS ISOYearWeek, AVG(DailyProtein) AS AvgDailyProteinG
FROM daily GROUP BY YEARWEEK(MealDate, 3) ORDER BY ISOYearWeek;

-- Exercises and sets recorded within each workout.
SELECT w.WorkoutDate, w.WorkoutType, e.ExerciseName, e.Sets, e.Reps, e.WeightLbs
FROM Workouts w JOIN Exercises e ON w.WorkoutID=e.WorkoutID
WHERE w.UserID=@user_id
ORDER BY w.WorkoutDate, e.ExerciseID;

-- Weight history in date order.
SELECT MeasurementDate, WeightLbs FROM BodyMeasurements
WHERE UserID=@user_id ORDER BY MeasurementDate;

-- Average sleep on workout days versus days with no logged workout.
SELECT CASE WHEN EXISTS (
    SELECT 1 FROM Workouts w WHERE w.UserID=r.UserID AND w.WorkoutDate=r.LogDate
) THEN 'Workout day' ELSE 'No workout logged' END AS DayType,
AVG(r.SleepHours) AS AvgSleepHours
FROM RecoveryLogs r
WHERE r.UserID=@user_id
GROUP BY DayType;
