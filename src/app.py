"""
High School Management System API

A super simple FastAPI application that allows students to view and sign up
for extracurricular activities at Mergington High School.
"""

from fastapi import FastAPI, HTTPException
from fastapi.staticfiles import StaticFiles
from fastapi.responses import RedirectResponse
import sqlite3
import os
from pathlib import Path

app = FastAPI(title="Mergington High School API",
              description="API for viewing and signing up for extracurricular activities")

# Mount the static files directory
current_dir = Path(__file__).parent
app.mount("/static", StaticFiles(directory=os.path.join(Path(__file__).parent,
          "static")), name="static")

# Seed data used when the database is empty.
SEED_ACTIVITIES = {
    "Chess Club": {
        "description": "Learn strategies and compete in chess tournaments",
        "schedule": "Fridays, 3:30 PM - 5:00 PM",
        "max_participants": 12,
        "participants": ["michael@mergington.edu", "daniel@mergington.edu"]
    },
    "Programming Class": {
        "description": "Learn programming fundamentals and build software projects",
        "schedule": "Tuesdays and Thursdays, 3:30 PM - 4:30 PM",
        "max_participants": 20,
        "participants": ["emma@mergington.edu", "sophia@mergington.edu"]
    },
    "Gym Class": {
        "description": "Physical education and sports activities",
        "schedule": "Mondays, Wednesdays, Fridays, 2:00 PM - 3:00 PM",
        "max_participants": 30,
        "participants": ["john@mergington.edu", "olivia@mergington.edu"]
    },
    "Soccer Team": {
        "description": "Join the school soccer team and compete in matches",
        "schedule": "Tuesdays and Thursdays, 4:00 PM - 5:30 PM",
        "max_participants": 22,
        "participants": ["liam@mergington.edu", "noah@mergington.edu"]
    },
    "Basketball Team": {
        "description": "Practice and play basketball with the school team",
        "schedule": "Wednesdays and Fridays, 3:30 PM - 5:00 PM",
        "max_participants": 15,
        "participants": ["ava@mergington.edu", "mia@mergington.edu"]
    },
    "Art Club": {
        "description": "Explore your creativity through painting and drawing",
        "schedule": "Thursdays, 3:30 PM - 5:00 PM",
        "max_participants": 15,
        "participants": ["amelia@mergington.edu", "harper@mergington.edu"]
    },
    "Drama Club": {
        "description": "Act, direct, and produce plays and performances",
        "schedule": "Mondays and Wednesdays, 4:00 PM - 5:30 PM",
        "max_participants": 20,
        "participants": ["ella@mergington.edu", "scarlett@mergington.edu"]
    },
    "Math Club": {
        "description": "Solve challenging problems and participate in math competitions",
        "schedule": "Tuesdays, 3:30 PM - 4:30 PM",
        "max_participants": 10,
        "participants": ["james@mergington.edu", "benjamin@mergington.edu"]
    },
    "Debate Team": {
        "description": "Develop public speaking and argumentation skills",
        "schedule": "Fridays, 4:00 PM - 5:30 PM",
        "max_participants": 12,
        "participants": ["charlotte@mergington.edu", "henry@mergington.edu"]
    }
}

DATA_DIR = current_dir / "data"
DB_PATH = DATA_DIR / "activities.sqlite"


def get_db_connection() -> sqlite3.Connection:
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db() -> None:
    DATA_DIR.mkdir(parents=True, exist_ok=True)

    with get_db_connection() as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS activities (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL UNIQUE,
                description TEXT NOT NULL,
                schedule TEXT NOT NULL,
                max_participants INTEGER NOT NULL
            )
            """
        )
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS students (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                email TEXT NOT NULL UNIQUE
            )
            """
        )
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS registrations (
                activity_id INTEGER NOT NULL,
                student_id INTEGER NOT NULL,
                PRIMARY KEY (activity_id, student_id),
                FOREIGN KEY (activity_id) REFERENCES activities(id) ON DELETE CASCADE,
                FOREIGN KEY (student_id) REFERENCES students(id) ON DELETE CASCADE
            )
            """
        )

        activity_count = conn.execute("SELECT COUNT(*) AS count FROM activities").fetchone()["count"]
        if activity_count == 0:
            seed_database(conn)


def seed_database(conn: sqlite3.Connection) -> None:
    for activity_name, activity in SEED_ACTIVITIES.items():
        conn.execute(
            """
            INSERT INTO activities (name, description, schedule, max_participants)
            VALUES (?, ?, ?, ?)
            """,
            (
                activity_name,
                activity["description"],
                activity["schedule"],
                activity["max_participants"],
            ),
        )

        activity_id = conn.execute(
            "SELECT id FROM activities WHERE name = ?",
            (activity_name,),
        ).fetchone()["id"]

        for email in activity["participants"]:
            conn.execute(
                "INSERT OR IGNORE INTO students (email) VALUES (?)",
                (email,),
            )
            student_id = conn.execute(
                "SELECT id FROM students WHERE email = ?",
                (email,),
            ).fetchone()["id"]
            conn.execute(
                "INSERT OR IGNORE INTO registrations (activity_id, student_id) VALUES (?, ?)",
                (activity_id, student_id),
            )


def fetch_activity(activity_name: str) -> sqlite3.Row | None:
    with get_db_connection() as conn:
        return conn.execute(
            "SELECT id, name FROM activities WHERE name = ?",
            (activity_name,),
        ).fetchone()


@app.on_event("startup")
def startup() -> None:
    init_db()


@app.get("/")
def root():
    return RedirectResponse(url="/static/index.html")


@app.get("/activities")
def get_activities():
    with get_db_connection() as conn:
        rows = conn.execute(
            """
            SELECT
                a.name,
                a.description,
                a.schedule,
                a.max_participants,
                s.email AS participant_email
            FROM activities a
            LEFT JOIN registrations r ON r.activity_id = a.id
            LEFT JOIN students s ON s.id = r.student_id
            ORDER BY a.name, s.email
            """
        ).fetchall()

    activities: dict[str, dict] = {}
    for row in rows:
        activity_name = row["name"]
        if activity_name not in activities:
            activities[activity_name] = {
                "description": row["description"],
                "schedule": row["schedule"],
                "max_participants": row["max_participants"],
                "participants": [],
            }

        if row["participant_email"]:
            activities[activity_name]["participants"].append(row["participant_email"])

    return activities


@app.post("/activities/{activity_name}/signup")
def signup_for_activity(activity_name: str, email: str):
    """Sign up a student for an activity"""
    activity = fetch_activity(activity_name)
    if not activity:
        raise HTTPException(status_code=404, detail="Activity not found")

    with get_db_connection() as conn:
        conn.execute(
            "INSERT OR IGNORE INTO students (email) VALUES (?)",
            (email,),
        )
        student_id = conn.execute(
            "SELECT id FROM students WHERE email = ?",
            (email,),
        ).fetchone()["id"]

        existing_registration = conn.execute(
            """
            SELECT 1
            FROM registrations
            WHERE activity_id = ? AND student_id = ?
            """,
            (activity["id"], student_id),
        ).fetchone()

        if existing_registration:
            raise HTTPException(
                status_code=400,
                detail="Student is already signed up"
            )

        conn.execute(
            "INSERT INTO registrations (activity_id, student_id) VALUES (?, ?)",
            (activity["id"], student_id),
        )

    return {"message": f"Signed up {email} for {activity_name}"}


@app.delete("/activities/{activity_name}/unregister")
def unregister_from_activity(activity_name: str, email: str):
    """Unregister a student from an activity"""
    activity = fetch_activity(activity_name)
    if not activity:
        raise HTTPException(status_code=404, detail="Activity not found")

    with get_db_connection() as conn:
        student_row = conn.execute(
            "SELECT id FROM students WHERE email = ?",
            (email,),
        ).fetchone()

        if not student_row:
            raise HTTPException(
                status_code=400,
                detail="Student is not signed up for this activity"
            )

        result = conn.execute(
            """
            DELETE FROM registrations
            WHERE activity_id = ? AND student_id = ?
            """,
            (activity["id"], student_row["id"]),
        )

        if result.rowcount == 0:
            raise HTTPException(
                status_code=400,
                detail="Student is not signed up for this activity"
            )

    return {"message": f"Unregistered {email} from {activity_name}"}
