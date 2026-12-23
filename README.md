# FitTrackDB

An individual Computer Science database project (2026) that brings daily health and fitness records into a relational database. The idea is to make information from meals, workouts, body measurements, sleep, water intake and goals easier to store and query in one place.

## What the application does

- Create a user account, log in and manage a profile.
- Record meals and nutrition, workouts, body measurements, recovery and water intake.
- Add and review fitness goals.
- Retrieve and summarize records with SQL joins, filters and aggregations.

## Database and application design

I designed the MySQL relational database using normalization through Third Normal Form (3NF), foreign keys and integrity constraints. The Flask web application handles user-facing pages and database queries; a Java console program provides another way to retrieve records using JDBC.

| File | Purpose |
| --- | --- |
| `app.py` | Flask routes, forms, sessions and parameterized database queries |
| `templates/` | HTML templates for the web interface |
| `fittrack.py` | Python database connectivity and query examples |
| `FitTrackDB.java` | JDBC console interface |

## Local development

Requirements: MySQL 8.x, Python 3, Flask, MySQL Connector/Python, Java JDK 17+ and a MySQL Connector/J JDBC driver.

Install the Python dependencies in a virtual environment:

```bash
python -m venv .venv
# Activate the virtual environment for your platform.
python -m pip install flask mysql-connector-python
```

Before starting the application, create the local `fittrackdb` database with the required project schema and configure the database connection for your development environment. The SQL schema/seed script is not currently included in this repository, so a fresh setup is not yet reproducible from the repository alone.

Once that local database is ready, launch the Flask application with:

```bash
python app.py
```

This is a classroom prototype, not a production-ready health application. Use synthetic data only. Production use would require externalized configuration, secure authentication and session handling, authorization checks, and reproducible schema migrations.

## Next steps

- Add the schema and synthetic sample data.
- Move development configuration out of source code.
- Expand test coverage and add screenshots or a short demo.
