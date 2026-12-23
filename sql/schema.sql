-- FitTrackDB: original seven-table coursework design plus WaterLogs and Goals.
-- Run against a new, selected MySQL 8.0.16+ database. Existing data is never dropped.
CREATE TABLE IF NOT EXISTS Users (
    UserID INT AUTO_INCREMENT PRIMARY KEY,
    FirstName VARCHAR(50) NOT NULL,
    LastName VARCHAR(50) NOT NULL,
    Email VARCHAR(100) NOT NULL UNIQUE,
    DateOfBirth DATE NOT NULL,
    CreatedAt TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    Password VARCHAR(255) NOT NULL COMMENT 'Salted password hash only'
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS Meals (
    MealID INT AUTO_INCREMENT PRIMARY KEY,
    UserID INT NOT NULL,
    MealName VARCHAR(100) NOT NULL,
    MealDate DATE NOT NULL,
    MealType ENUM('Breakfast','Lunch','Dinner','Snack') NOT NULL,
    INDEX idx_meal_user_date (UserID, MealDate),
    FOREIGN KEY (UserID) REFERENCES Users(UserID) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS MealNutrition (
    NutritionID INT AUTO_INCREMENT PRIMARY KEY,
    MealID INT NOT NULL UNIQUE,
    Calories INT NOT NULL CHECK (Calories >= 0),
    ProteinG INT NOT NULL CHECK (ProteinG >= 0),
    CarbsG INT NOT NULL CHECK (CarbsG >= 0),
    FatG INT NOT NULL CHECK (FatG >= 0),
    FiberG INT CHECK (FiberG >= 0),
    SodiumMG INT CHECK (SodiumMG >= 0),
    FOREIGN KEY (MealID) REFERENCES Meals(MealID) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS Workouts (
    WorkoutID INT AUTO_INCREMENT PRIMARY KEY,
    UserID INT NOT NULL,
    WorkoutDate DATE NOT NULL,
    WorkoutType VARCHAR(50) NOT NULL,
    DurationMin INT NOT NULL CHECK (DurationMin BETWEEN 1 AND 1440),
    Notes TEXT,
    INDEX idx_workout_user_date (UserID, WorkoutDate),
    FOREIGN KEY (UserID) REFERENCES Users(UserID) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS Exercises (
    ExerciseID INT AUTO_INCREMENT PRIMARY KEY,
    WorkoutID INT NOT NULL,
    ExerciseName VARCHAR(100) NOT NULL,
    Sets INT NOT NULL CHECK (Sets > 0),
    Reps INT NOT NULL CHECK (Reps > 0),
    WeightLbs DECIMAL(6,2) NOT NULL CHECK (WeightLbs >= 0),
    FOREIGN KEY (WorkoutID) REFERENCES Workouts(WorkoutID) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS BodyMeasurements (
    MeasurementID INT AUTO_INCREMENT PRIMARY KEY,
    UserID INT NOT NULL,
    MeasurementDate DATE NOT NULL,
    WeightLbs DECIMAL(6,2) NOT NULL CHECK (WeightLbs > 0),
    WaistIn DECIMAL(5,2) CHECK (WaistIn > 0),
    HipsIn DECIMAL(5,2) CHECK (HipsIn > 0),
    ArmsIn DECIMAL(5,2) CHECK (ArmsIn > 0),
    ThighsIn DECIMAL(5,2) CHECK (ThighsIn > 0),
    Notes TEXT,
    INDEX idx_measurement_user_date (UserID, MeasurementDate),
    FOREIGN KEY (UserID) REFERENCES Users(UserID) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS RecoveryLogs (
    RecoveryID INT AUTO_INCREMENT PRIMARY KEY,
    UserID INT NOT NULL,
    LogDate DATE NOT NULL,
    SleepHours DECIMAL(4,2) NOT NULL CHECK (SleepHours BETWEEN 0 AND 24),
    RestingHR INT CHECK (RestingHR > 0),
    EnergyLevel INT NOT NULL CHECK (EnergyLevel BETWEEN 1 AND 10),
    Notes TEXT,
    INDEX idx_recovery_user_date (UserID, LogDate),
    FOREIGN KEY (UserID) REFERENCES Users(UserID) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS WaterLogs (
    WaterLogID INT AUTO_INCREMENT PRIMARY KEY,
    UserID INT NOT NULL,
    LogDate DATE NOT NULL,
    OuncesConsumed INT NOT NULL CHECK (OuncesConsumed BETWEEN 1 AND 300),
    INDEX idx_water_user_date (UserID, LogDate),
    FOREIGN KEY (UserID) REFERENCES Users(UserID) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE IF NOT EXISTS Goals (
    GoalID INT AUTO_INCREMENT PRIMARY KEY,
    UserID INT NOT NULL,
    GoalType VARCHAR(100) NOT NULL,
    TargetValue DECIMAL(10,2) NOT NULL CHECK (TargetValue >= 0),
    CurrentValue DECIMAL(10,2) NOT NULL CHECK (CurrentValue >= 0),
    StartDate DATE NOT NULL,
    TargetDate DATE,
    Notes TEXT,
    CHECK (TargetDate IS NULL OR TargetDate >= StartDate),
    INDEX idx_goal_user_date (UserID, StartDate),
    FOREIGN KEY (UserID) REFERENCES Users(UserID) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
