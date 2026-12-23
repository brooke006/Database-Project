# FitTrackDB

An individual Computer Science database project that I began in Spring 2026. FitTrackDB brings meal and nutrition records, workouts, recovery, body measurements, hydration and goals into one relational database. I built it because I wanted to understand how a database could connect information that usually lives in several different fitness apps.

## What it demonstrates

- A MySQL schema based on my original seven-table coursework design, expanded to nine tables to support the existing hydration and goals features.
- Primary and foreign keys, one-to-one meal nutrition, one-to-many workouts and exercises, indexes, check constraints, and cascading deletion.
- SQL joins, daily totals, weekly averages, and cross-table reports.
- A Python/Flask web interface, a local Python reporting script, and a Java JDBC console.
- Salted password hashing, environment-based database configuration, CSRF-protected forms, user-scoped queries, and transactional writes.

## Database relationships

```mermaid
erDiagram
    USERS ||--o{ MEALS : logs
    MEALS ||--|| MEALNUTRITION : has
    USERS ||--o{ WORKOUTS : logs
    WORKOUTS ||--o{ EXERCISES : includes
    USERS ||--o{ BODYMEASUREMENTS : records
    USERS ||--o{ RECOVERYLOGS : records
    USERS ||--o{ WATERLOGS : records
    USERS ||--o{ GOALS : sets
```

The schema enforces **at most one** nutrition row per meal using a unique foreign key; the web app creates the meal and its nutrition row together in a transaction.

| File | Purpose |
| --- | --- |
| [sql/schema.sql](sql/schema.sql) | Nine-table MySQL schema and data integrity constraints |
| [sql/analytics.sql](sql/analytics.sql) | Example SQL analyses using joins, aggregates and a CTE |
| [app.py](app.py) | Flask routes and form handling |
| [db.py](db.py), [auth.py](auth.py) | Shared database configuration and password handling |
| [templates/](templates/) | Existing HTML web interface |
| [seed_demo.py](seed_demo.py) | Three fictional accounts and four weeks of synthetic logs |
| [fittrack.py](fittrack.py), [FitTrackDB.java](FitTrackDB.java) | Python reports and authenticated Java console |
| [tests/](tests/) | Automated web, data integrity and authentication tests |

## Run locally

Requirements: Python 3.12, MySQL 8.0.16+ (8.4 recommended), and Java 17+ for the optional console. The environment variables below must be set in the terminal where the application runs.

### 1. Install Python dependencies

```bash
python -m venv .venv
# Windows PowerShell: .\.venv\Scripts\Activate.ps1
# macOS/Linux: source .venv/bin/activate
python -m pip install -r requirements.txt
```

### 2. Initialize a new local database

In MySQL Workbench or another trusted local database admin client, create a dedicated database and limited application user. Replace the placeholder with a unique local password rather than your MySQL root or personal account password.

```sql
CREATE DATABASE IF NOT EXISTS fittrackdb CHARACTER SET utf8mb4;
CREATE USER 'fittrack_app'@'localhost' IDENTIFIED BY '<choose-a-unique-local-password>';
GRANT SELECT, INSERT, UPDATE, DELETE ON fittrackdb.* TO 'fittrack_app'@'localhost';
USE fittrackdb;
```

With the database selected, open and run [sql/schema.sql](sql/schema.sql) as your database administrator. The script creates missing tables without deleting existing data. For a first run, use a new database, not an old copy of the coursework schema: this setup does not migrate existing schemas or existing plaintext passwords.

For command-line MySQL, after creating the database, use `mysql -u root -p fittrackdb < sql/schema.sql` in Bash or Windows Command Prompt.

### 3. Set configuration

The defaults use the local database host `127.0.0.1`, port `3306`, database `fittrackdb` and user `fittrack_app`. The database password and Flask signing secret have no defaults.

**Windows PowerShell**

```powershell
$env:FITTRACK_DB_PASSWORD = python -c "import getpass; print(getpass.getpass('Local database password: '))"
$env:FITTRACK_SECRET_KEY = python -c "import secrets; print(secrets.token_urlsafe(48))"
```

**macOS/Linux (Bash)**

```bash
read -rs -p "Local database password: " FITTRACK_DB_PASSWORD; echo
export FITTRACK_DB_PASSWORD
export FITTRACK_SECRET_KEY="$(python -c 'import secrets; print(secrets.token_urlsafe(48))')"
```

Optional settings: `FITTRACK_DB_HOST`, `FITTRACK_DB_PORT`, `FITTRACK_DB_USER`, `FITTRACK_DB_NAME`. Keep credentials outside Git. Generate a fresh signing secret for the local session, or store it privately using an appropriate secret manager. Use `FITTRACK_HTTPS=1` only when serving over HTTPS.

### 4. Explore the application

```bash
python seed_demo.py
python app.py
```

The optional seed prompts for a demo password, then creates `demo1@example.test`, `demo2@example.test` and `demo3@example.test`. All sample records are fictional and no shared password is stored in the repository. It refuses to overwrite existing demo users.

Visit **http://127.0.0.1:5000**. Sign in with a seeded account and the password you chose, or create a new account. Do not enter personal health data.

To run SQL reports, select a demo user's ID in MySQL and run:

```bash
python fittrack.py --user-id 1
```

Use the actual ID for that demo account; IDs may differ from 1. The Python report is a local database-operator tool, not a public user endpoint. For more queries, open [sql/analytics.sql](sql/analytics.sql) in MySQL Workbench.

### Optional: Java console

Download the official [MySQL Connector/J](https://dev.mysql.com/downloads/connector/j/) JDBC driver for your version and keep the JAR locally. Use the same environment variables as the web app. Run in an interactive terminal so the password is not echoed.

```bash
javac FitTrackDB.java
# macOS/Linux (replace the JAR filename with your downloaded version)
java -cp ".:mysql-connector-j-9.6.0.jar" FitTrackDB
# Windows
java -cp ".;mysql-connector-j-9.6.0.jar" FitTrackDB
```

The console verifies the same salted password hashes as Flask and scopes its queries to the authenticated account.

## Tests

```bash
python -m unittest discover -s tests -v
```

Local tests use an isolated SQLite adapter to exercise the Flask routes, authentication, validation and cascading foreign keys without touching the local MySQL installation. The GitHub Actions workflow runs the same tests against a fresh MySQL 8.4 service and checks Java/Python password compatibility.

## Security and project scope

This is a local educational prototype, not a production-ready health application. The security cleanup replaces embedded configuration with environment variables, rejects legacy plaintext login credentials and makes deletions/other writes CSRF-protected. The application binds to localhost and runs without debug mode.

Older commits may still contain obsolete development credentials or generated files. Rotate any exposed credentials that were ever used with real services. An existing database containing plaintext passwords requires a planned password reset and schema migration; do not blindly apply a fresh schema over it. Production use would also require a dedicated deployment review, HTTPS, rate limits, recovery flows and privacy controls.

For future improvements, I want to add exercise entry in the web interface, richer analytics and deployment documentation.
