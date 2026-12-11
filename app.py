# =====================================================================
# ACADEMY MANAGEMENT SYSTEM  (practice app - fake data only)
# ---------------------------------------------------------------------
# This is ONE file that holds the whole app.
# Streamlit runs this file from top to bottom every time you click
# something, so the order of the code matters.
#
# The file is split into labeled blocks:
#   1. SETUP      - imports and page settings
#   2. DATABASE   - creating the database and helper functions
#   3. SIDEBAR    - the note and the "Load demo data" button
#   4. MAIN PAGE  - title and the 4 tabs
# =====================================================================


# =====================================================================
# 1. SETUP
# =====================================================================

# Import the tools (libraries) we need.
import os                       # to find where this file lives
import sqlite3                  # the built-in database (no install needed)
from datetime import date, timedelta   # to work with dates
import pandas as pd             # to show data as tables
import streamlit as st          # the app/website builder

# Page settings: the browser tab title and icon.
# This must be the FIRST Streamlit command in the file.
st.set_page_config(page_title="Academy Management System", page_icon="🎓")


# =====================================================================
# 2. DATABASE
# =====================================================================

# The database is just one file called academy.db.
# We store it next to app.py. If it does not exist, SQLite creates it.
DB_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "academy.db")


def get_connection():
    """Open a connection to the database file.
    We open one every time we need it and close it when finished."""
    return sqlite3.connect(DB_FILE)


def create_tables():
    """Create the 5 tables if they are missing.
    'IF NOT EXISTS' means it is safe to run on every click:
    it will never erase data that is already there."""
    conn = get_connection()
    conn.executescript(
        """
        -- The students table is the MASTER list.
        -- Other tabs pick students from here instead of re-typing details.
        CREATE TABLE IF NOT EXISTS students (
            roll_no TEXT PRIMARY KEY,
            name TEXT NOT NULL,
            father_name TEXT,
            class TEXT NOT NULL,
            section TEXT NOT NULL,
            gender TEXT,
            phone TEXT,
            admission_date TEXT,
            monthly_fee INTEGER,
            status TEXT DEFAULT 'Active'
        );

        -- One row per student per month. UNIQUE stops duplicates.
        CREATE TABLE IF NOT EXISTS fees (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            roll_no TEXT,
            month TEXT,
            amount_due INTEGER,
            amount_paid INTEGER DEFAULT 0,
            paid_date TEXT,
            UNIQUE(roll_no, month)
        );

        -- One row per test that a teacher creates.
        CREATE TABLE IF NOT EXISTS tests (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            class TEXT,
            section TEXT,
            subject TEXT,
            title TEXT,
            test_date TEXT,
            total_marks INTEGER
        );

        -- One row per student per test.
        CREATE TABLE IF NOT EXISTS marks (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            test_id INTEGER,
            roll_no TEXT,
            marks_obtained REAL,
            UNIQUE(test_id, roll_no)
        );

        -- One row per student per day.
        CREATE TABLE IF NOT EXISTS attendance (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            roll_no TEXT,
            date TEXT,
            status TEXT,
            UNIQUE(roll_no, date)
        );
        """
    )
    conn.commit()
    conn.close()


def run_query(sql, params=()):
    """Run a SELECT (reading) query and give back a table (DataFrame).
    The ? marks in the SQL are filled from 'params'. This keeps the
    database safe from bad input."""
    conn = get_connection()
    table = pd.read_sql_query(sql, conn, params=params)
    conn.close()
    return table


def count_rows(table_name):
    """Count how many rows a table has (used to show the numbers in the sidebar).
    Only our own 5 table names are allowed, so this is safe."""
    allowed = ["students", "fees", "tests", "marks", "attendance"]
    if table_name not in allowed:
        return 0
    result = run_query("SELECT COUNT(*) AS n FROM " + table_name)
    return int(result.iloc[0]["n"])


def load_demo_data():
    """Fill the database with FAKE records so you can test quickly.
    Safe to click more than once: 'INSERT OR IGNORE' skips anything
    that already exists, so nothing gets doubled."""
    conn = get_connection()
    today = date.today()
    this_month = today.strftime("%Y-%m")        # example: 2026-12

    # The 4 class/section combinations we will spread students across.
    groups = [("9", "A"), ("9", "B"), ("10", "A"), ("10", "B")]

    # ---- 10 fake students ----
    students = []   # we remember them to use in fees, marks and attendance
    for i in range(10):
        roll_no = "AC-" + str(today.year) + "-" + str(i + 1).zfill(3)   # AC-2026-001
        class_name, section = groups[i % 4]
        fee = 2000 if class_name == "9" else 2500
        gender = "Male" if i % 2 == 0 else "Female"
        conn.execute(
            """INSERT OR IGNORE INTO students
               (roll_no, name, father_name, class, section, gender, phone,
                admission_date, monthly_fee, status)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 'Active')""",
            (roll_no, "Demo Student " + str(i + 1).zfill(2),
             "Demo Father " + str(i + 1).zfill(2), class_name, section,
             gender, "0300000" + str(i + 1).zfill(4), today.isoformat(), fee),
        )
        students.append((roll_no, class_name, section, fee))

    # ---- Fees for this month: some paid, some partial, some unpaid ----
    for i, (roll_no, class_name, section, fee) in enumerate(students):
        if i % 3 == 0:
            paid = fee               # fully paid
        elif i % 3 == 1:
            paid = fee // 2          # half paid (partial)
        else:
            paid = 0                 # nothing paid (unpaid)
        paid_date = today.isoformat() if paid > 0 else None
        conn.execute(
            """INSERT OR IGNORE INTO fees
               (roll_no, month, amount_due, amount_paid, paid_date)
               VALUES (?, ?, ?, ?, ?)""",
            (roll_no, this_month, fee, paid, paid_date),
        )

    # ---- One test for each class/section, with marks ----
    for (class_name, section) in groups:
        # Skip if this demo test is already there (so clicking twice is safe).
        already = conn.execute(
            "SELECT id FROM tests WHERE class=? AND section=? AND title=?",
            (class_name, section, "Demo Math Quiz"),
        ).fetchone()
        if already:
            continue
        cursor = conn.execute(
            """INSERT INTO tests (class, section, subject, title, test_date, total_marks)
               VALUES (?, ?, 'Math', 'Demo Math Quiz', ?, 50)""",
            (class_name, section, (today - timedelta(days=7)).isoformat()),
        )
        test_id = cursor.lastrowid
        for i, (roll_no, c, s, fee) in enumerate(students):
            if c == class_name and s == section:
                marks = 20 + (i * 7) % 30        # a made-up mark between 20 and 49
                conn.execute(
                    "INSERT OR IGNORE INTO marks (test_id, roll_no, marks_obtained) VALUES (?, ?, ?)",
                    (test_id, roll_no, marks),
                )

    # ---- Attendance for the last 5 days ----
    pattern = ["Present", "Present", "Present", "Present", "Absent", "Late", "Present"]
    for days_back in range(5):
        day = (today - timedelta(days=days_back)).isoformat()
        for i, (roll_no, class_name, section, fee) in enumerate(students):
            status = pattern[(i * 3 + days_back) % 7]
            conn.execute(
                "INSERT OR IGNORE INTO attendance (roll_no, date, status) VALUES (?, ?, ?)",
                (roll_no, day, status),
            )

    conn.commit()
    conn.close()


# Create the tables right away, every time the app runs.
# If something goes wrong, show a friendly message instead of a scary error.
try:
    create_tables()
except Exception:
    st.error("Could not set up the database. Please refresh the page.")
    st.stop()


# =====================================================================
# 3. SIDEBAR  (the panel on the left)
# =====================================================================

st.sidebar.info("Practice app, use fake data only.")

# When this button is clicked, we load the fake records.
if st.sidebar.button("Load demo data"):
    try:
        load_demo_data()
        st.sidebar.success("Demo data loaded!")
    except Exception:
        st.sidebar.error("Could not load demo data. Please try again.")

# Show how many records exist, so you can SEE the button worked.
st.sidebar.write("**Records in database**")
st.sidebar.write("Students:", count_rows("students"))
st.sidebar.write("Fee records:", count_rows("fees"))
st.sidebar.write("Tests:", count_rows("tests"))
st.sidebar.write("Marks:", count_rows("marks"))
st.sidebar.write("Attendance:", count_rows("attendance"))


# =====================================================================
# 4. MAIN PAGE  (title + 4 tabs)
# =====================================================================

st.title("🎓 Academy Management System")
st.write("A simple practice app to manage students, fees, tests and attendance.")

# st.tabs makes the 4 clickable tabs, in exactly this order.
tab1, tab2, tab3, tab4 = st.tabs(
    ["🎓 Students Admission", "💰 Fees Record", "📝 Tests & Marks", "📅 Attendance"]
)

# ---------------------------------------------------------------------
# TAB 1: STUDENTS ADMISSION
# ---------------------------------------------------------------------
with tab1:
    st.info("Coming in Step 2.")

# ---------------------------------------------------------------------
# TAB 2: FEES RECORD
# ---------------------------------------------------------------------
with tab2:
    st.info("Coming in Step 3.")

# ---------------------------------------------------------------------
# TAB 3: TESTS & MARKS
# ---------------------------------------------------------------------
with tab3:
    st.info("Coming in Step 4.")

# ---------------------------------------------------------------------
# TAB 4: ATTENDANCE
# ---------------------------------------------------------------------
with tab4:
    st.info("Coming in Step 5.")
