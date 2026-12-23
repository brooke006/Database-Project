import java.io.Console;
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.sql.*;
import java.util.Arrays;
import java.util.HexFormat;
import javax.crypto.SecretKeyFactory;
import javax.crypto.spec.PBEKeySpec;

public class FitTrackDB {
    private static String setting(String name, String fallback) {
        return System.getenv().getOrDefault(name, fallback);
    }

    // Same salted PBKDF2-SHA256 format used by the Flask application.
    static boolean verifyPassword(String stored, char[] password) {
        if (stored == null || password.length > 256) return false;
        String[] parts = stored.split("\\$", -1);
        if (parts.length != 3 || !parts[0].equals("pbkdf2:sha256:600000")) return false;
        PBEKeySpec spec = null;
        try {
            byte[] expected = HexFormat.of().parseHex(parts[2]);
            if (expected.length != 32) return false;
            spec = new PBEKeySpec(password, parts[1].getBytes(StandardCharsets.UTF_8), 600000, 256);
            byte[] actual = SecretKeyFactory.getInstance("PBKDF2WithHmacSHA256")
                .generateSecret(spec).getEncoded();
            return MessageDigest.isEqual(expected, actual);
        } catch (Exception ex) {
            return false;
        } finally {
            if (spec != null) spec.clearPassword();
        }
    }

    private static void report(Connection conn, int userID, String sql, String[] labels)
            throws SQLException {
        try (PreparedStatement stmt = conn.prepareStatement(sql)) {
            stmt.setInt(1, userID);
            try (ResultSet rows = stmt.executeQuery()) {
                boolean any = false;
                while (rows.next()) {
                    any = true;
                    for (int i = 0; i < labels.length; i++) {
                        if (i != 0) System.out.print(" | ");
                        System.out.print(labels[i] + ": " + rows.getString(i + 1));
                    }
                    System.out.println();
                }
                if (!any) System.out.println("No records found.");
            }
        }
    }

    public static void main(String[] args) {
        String dbPassword = System.getenv("FITTRACK_DB_PASSWORD");
        if (dbPassword == null || dbPassword.isBlank()) {
            System.err.println("Set FITTRACK_DB_PASSWORD before connecting.");
            return;
        }
        String url = "jdbc:mysql://" + setting("FITTRACK_DB_HOST", "127.0.0.1") + ":"
            + setting("FITTRACK_DB_PORT", "3306") + "/" + setting("FITTRACK_DB_NAME", "fittrackdb");

        Console console = System.console();
        if (console == null) {
            System.err.println("Run FitTrackDB in an interactive terminal for secure password entry.");
            return;
        }
        String email = console.readLine("Enter your email: ");
        char[] password = console.readPassword("Enter your password: ");
        if (email == null || password == null) return;

        try (Connection conn = DriverManager.getConnection(url,
                setting("FITTRACK_DB_USER", "fittrack_app"), dbPassword)) {
            int userID;
            String name;
            try (PreparedStatement stmt = conn.prepareStatement(
                    "SELECT UserID, FirstName, Password FROM Users WHERE Email = ?")) {
                stmt.setString(1, email.strip().toLowerCase(java.util.Locale.ROOT));
                try (ResultSet rs = stmt.executeQuery()) {
                    if (!rs.next() || !verifyPassword(rs.getString("Password"), password)) {
                        System.out.println("Invalid email or password.");
                        return;
                    }
                    userID = rs.getInt("UserID");
                    name = rs.getString("FirstName");
                }
            } finally {
                Arrays.fill(password, (char) 0);
            }

            System.out.println("\nWelcome, " + name + "!");
            while (true) {
                System.out.println("\n1. Daily Calorie Totals\n2. Workout History\n3. Weight Trend\n4. Sleep Log\n5. Exit");
                String choice = console.readLine("Choose (1-5): ");
                if (choice == null || choice.equals("5")) break;
                switch (choice) {
                    case "1":
                        report(conn, userID,
                            "SELECT MealDate, SUM(Calories) FROM Meals JOIN MealNutrition "
                            + "ON Meals.MealID=MealNutrition.MealID WHERE Meals.UserID=? GROUP BY MealDate ORDER BY MealDate",
                            new String[]{"Date", "Calories"});
                        break;
                    case "2":
                        report(conn, userID,
                            "SELECT WorkoutDate, WorkoutType, ExerciseName, Sets, Reps, WeightLbs "
                            + "FROM Workouts JOIN Exercises ON Workouts.WorkoutID=Exercises.WorkoutID "
                            + "WHERE Workouts.UserID=? ORDER BY WorkoutDate",
                            new String[]{"Date", "Type", "Exercise", "Sets", "Reps", "Weight (lbs)"});
                        break;
                    case "3":
                        report(conn, userID,
                            "SELECT MeasurementDate, WeightLbs FROM BodyMeasurements WHERE UserID=? ORDER BY MeasurementDate",
                            new String[]{"Date", "Weight (lbs)"});
                        break;
                    case "4":
                        report(conn, userID,
                            "SELECT LogDate, SleepHours, EnergyLevel FROM RecoveryLogs WHERE UserID=? ORDER BY LogDate",
                            new String[]{"Date", "Hours", "Energy"});
                        break;
                    default:
                        System.out.println("Invalid choice.");
                }
            }
            System.out.println("Goodbye, " + name + "!");
        } catch (SQLException ex) {
            System.err.println("Unable to connect or retrieve records. Check the local database configuration.");
        } finally {
            Arrays.fill(password, (char) 0);
        }
    }
}
