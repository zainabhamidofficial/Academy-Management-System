# =====================================================================
# ACADEMY MANAGEMENT SYSTEM  (practice app - fake data only)
# ---------------------------------------------------------------------
# ONE file holds the whole app. Streamlit runs it from top to bottom
# every time you click something, so the order of the code matters.
#
# Labeled blocks:
#   1. SETUP       - imports and page settings
#   2. DATABASE    - creating the database + small helper functions
#   3. SIDEBAR     - "Load demo data" button and record counts
#   4. MAIN PAGE   - title and the 4 tabs
#        TAB 1: Students Admission
#        TAB 2: Fees Record
#        TAB 3: Tests & Marks
#        TAB 4: Attendance
# =====================================================================


# =====================================================================
# 1. SETUP
# =====================================================================
import os                                   # to find where this file lives
import sqlite3                              # built-in database (no install needed)
from datetime import date, datetime, timedelta   # to work with dates
import pandas as pd                         # to build and show tables
import streamlit as st                      # the app/website builder

# Browser tab title and icon. Must be the FIRST Streamlit command.
st.set_page_config(page_title="Academy Management System", page_icon="🎓")


# =====================================================================
# 2. DATABASE
# =====================================================================

# The database is one file (academy.db) stored next to app.py.
DB_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "academy.db")


def get_connection():
    """Open a connection to the database file."""
    return sqlite3.connect(DB_FILE)


def create_tables():
    """Create the 5 tables if they are missing.
    'IF NOT EXISTS' makes this safe to run on every click:
    it never erases data that is already there."""
    conn = get_connection()
    conn.executescript(
        """
        -- The students table is the MASTER list. Other tabs pick students
        -- from here instead of re-typing their details.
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

        -- One row per test a teacher creates.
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
    """Run a SELECT (reading) query and return the result as a table.
    The ? marks in the SQL are filled from 'params' - this keeps the
    database safe from bad input."""
    conn = get_connection()
    table = pd.read_sql_query(sql, conn, params=params)
    conn.close()
    return table


def run_write(sql, params=()):
    """Run one INSERT / UPDATE (writing) command and save it."""
    conn = get_connection()
    conn.execute(sql, params)
    conn.commit()
    conn.close()


def count_rows(table_name):
    """Count the rows in one of our 5 tables (shown in the sidebar)."""
    allowed = ["students", "fees", "tests", "marks", "attendance"]
    if table_name not in allowed:
        return 0
    result = run_query("SELECT COUNT(*) AS n FROM " + table_name)
    return int(result.iloc[0]["n"])


def next_roll_no():
    """Work out the next roll number, like AC-2026-001, AC-2026-002 ...
    It looks at the highest number used this year and adds 1."""
    prefix = "AC-" + str(date.today().year) + "-"
    found = run_query(
        "SELECT roll_no FROM students WHERE roll_no LIKE ? ORDER BY roll_no DESC LIMIT 1",
        (prefix + "%",),
    )
    if found.empty:
        return prefix + "001"
    last_number = int(found.iloc[0]["roll_no"].split("-")[-1])
    return prefix + str(last_number + 1).zfill(3)


def get_active_students():
    """Return all students whose status is Active (the people we work with daily)."""
    return run_query(
        "SELECT * FROM students WHERE status = 'Active' ORDER BY class, section, roll_no"
    )


def sort_numbers_first(values):
    """Sort class names so 2, 9, 10 come in number order (not 10, 2, 9)."""
    def key(x):
        text = str(x)
        if text.isdigit():
            return (0, int(text), text)
        return (1, 0, text)
    return sorted(values, key=key)


def get_class_list():
    """All class names that have at least one active student."""
    df = run_query("SELECT DISTINCT class FROM students WHERE status = 'Active'")
    return sort_numbers_first(df["class"].astype(str).tolist())


def get_section_list():
    """All section names that have at least one active student."""
    df = run_query("SELECT DISTINCT section FROM students WHERE status = 'Active'")
    return sorted(df["section"].astype(str).tolist())


def fee_status(amount_due, amount_paid):
    """Work out Paid / Partial / Unpaid automatically (nobody types it)."""
    if amount_paid >= amount_due:
        return "Paid"
    if amount_paid <= 0:
        return "Unpaid"
    return "Partial"


def is_valid_month(text):
    """Check that a month was typed like 2026-12 (year-month)."""
    try:
        datetime.strptime(text, "%Y-%m")
        return True
    except ValueError:
        return False


def flash(kind, message):
    """Remember a message to show AFTER the page refreshes.
    (Needed because some actions refresh the page and would erase the message.)"""
    st.session_state["flash"] = (kind, message)


def show_flash():
    """Show the remembered message (if any), once, then forget it."""
    if "flash" in st.session_state:
        kind, message = st.session_state.pop("flash")
        if kind == "success":
            st.success(message)
        elif kind == "warning":
            st.warning(message)
        else:
            st.error(message)


def load_demo_data():
    """Fill the database with FAKE records so you can test quickly.
    Safe to click more than once: 'INSERT OR IGNORE' skips anything
    that already exists, so nothing gets doubled."""
    conn = get_connection()
    today = date.today()
    this_month = today.strftime("%Y-%m")

    # The 4 class/section combinations we spread students across.
    groups = [("9", "A"), ("9", "B"), ("10", "A"), ("10", "B")]

    # ---- 10 fake students ----
    students = []
    for i in range(10):
        roll_no = "AC-" + str(today.year) + "-" + str(i + 1).zfill(3)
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
            paid = fee
        elif i % 3 == 1:
            paid = fee // 2
        else:
            paid = 0
        paid_date = today.isoformat() if paid > 0 else None
        conn.execute(
            """INSERT OR IGNORE INTO fees
               (roll_no, month, amount_due, amount_paid, paid_date)
               VALUES (?, ?, ?, ?, ?)""",
            (roll_no, this_month, fee, paid, paid_date),
        )

    # ---- One test per class/section, with marks ----
    for (class_name, section) in groups:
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
                marks = 20 + (i * 7) % 30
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


# Create the tables every time the app runs. If something goes wrong,
# show a friendly message instead of a scary error.
try:
    create_tables()
except Exception:
    st.error("Could not set up the database. Please refresh the page.")
    st.stop()


# =====================================================================
# 3. SIDEBAR  (the panel on the left)
# =====================================================================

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
st.write("Manage students, fees, tests and attendance in one place.")

# Show a saved message (from an action that refreshed the page), if there is one.
show_flash()

# st.tabs makes the 4 clickable tabs, in exactly this order.
tab1, tab2, tab3, tab4 = st.tabs(
    ["🎓 Students Admission", "💰 Fees Record", "📝 Tests & Marks", "📅 Attendance"]
)


# ---------------------------------------------------------------------
# TAB 1: STUDENTS ADMISSION  (student information only)
# ---------------------------------------------------------------------
with tab1:
    st.subheader("Admit a new student")

    # Show the roll number the next student will get.
    st.caption("Roll number is created automatically. Next one will be: **" + next_roll_no() + "**")

    # A form collects all the fields first, then submits them together.
    with st.form("admission_form"):
        name = st.text_input("Full Name *")
        father_name = st.text_input("Father's Name")
        col_a, col_b = st.columns(2)
        class_name = col_a.text_input("Class *", placeholder="e.g. 9")
        section = col_b.text_input("Section *", placeholder="e.g. A")
        gender = st.selectbox("Gender", ["Male", "Female", "Other"])
        phone = st.text_input("Phone (digits only)")
        admission_date = st.date_input("Admission Date", value=date.today())
        monthly_fee = st.number_input("Monthly Fee", min_value=0, step=100, value=0)
        save_student = st.form_submit_button("Save Student")

    # This code runs only after the "Save Student" button is clicked.
    if save_student:
        name = name.strip()
        father_name = father_name.strip()
        class_name = class_name.strip()
        section = section.strip().upper()
        phone = phone.strip()

        # Check the rules one by one. Stop at the first problem.
        if name == "" or class_name == "" or section == "":
            st.error("Please fill Full Name, Class and Section (they are required).")
        elif phone != "" and not phone.isdigit():
            st.error("Phone must contain digits only (no spaces, dashes or letters).")
        else:
            # Is there already a student with the same name, father, class and section?
            same = run_query(
                """SELECT roll_no FROM students
                   WHERE LOWER(name) = ? AND LOWER(IFNULL(father_name, '')) = ?
                   AND class = ? AND section = ?""",
                (name.lower(), father_name.lower(), class_name, section),
            )
            if not same.empty:
                st.warning("This student already exists with roll no " + same.iloc[0]["roll_no"] + ". Not saved.")
            else:
                try:
                    new_roll = next_roll_no()
                    run_write(
                        """INSERT INTO students
                           (roll_no, name, father_name, class, section, gender, phone,
                            admission_date, monthly_fee, status)
                           VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 'Active')""",
                        (new_roll, name, father_name, class_name, section, gender,
                         phone, admission_date.isoformat(), int(monthly_fee)),
                    )
                    st.success("Student saved! Roll number: " + new_roll)
                except Exception:
                    st.error("Could not save the student. Please try again.")

    # ---- Student list ----
    st.divider()
    st.subheader("All students")

    all_students = run_query(
        """SELECT roll_no, name, father_name, class, section, phone, status
           FROM students ORDER BY roll_no"""
    )
    all_students = all_students.rename(columns={
        "roll_no": "Roll No", "name": "Name", "father_name": "Father's Name",
        "class": "Class", "section": "Section", "phone": "Phone", "status": "Status",
    })

    # Little summary numbers.
    m1, m2, m3 = st.columns(3)
    m1.metric("Total students", len(all_students))
    m2.metric("Active", int((all_students["Status"] == "Active").sum()))
    m3.metric("Left", int((all_students["Status"] == "Left").sum()))

    # Search box and status filter.
    f1, f2 = st.columns([2, 1])
    search_text = f1.text_input("Search by name or roll no", key="student_search")
    status_filter = f2.selectbox("Status", ["All", "Active", "Left"], key="student_status_filter")

    shown = all_students
    if search_text.strip() != "":
        word = search_text.strip().lower()
        match_name = shown["Name"].str.lower().str.contains(word, regex=False)
        match_roll = shown["Roll No"].str.lower().str.contains(word, regex=False)
        shown = shown[match_name | match_roll]
    if status_filter != "All":
        shown = shown[shown["Status"] == status_filter]

    if shown.empty:
        st.info("No students to show. Add one above or click 'Load demo data' in the sidebar.")
    else:
        st.dataframe(shown, hide_index=True)

    # ---- Mark as Left (we never delete anyone) ----
    st.divider()
    st.subheader("Mark a student as Left")
    active_now = get_active_students()
    if active_now.empty:
        st.info("No active students.")
    else:
        left_options = [r["roll_no"] + " - " + r["name"] for _, r in active_now.iterrows()]
        left_pick = st.selectbox("Choose student", left_options, key="left_pick")
        left_sure = st.checkbox("Yes, I am sure this student has left", key="left_sure")
        if st.button("Mark as Left", key="left_button"):
            if not left_sure:
                st.warning("Please tick the box to confirm first.")
            else:
                try:
                    left_roll = left_pick.split(" - ")[0]
                    run_write("UPDATE students SET status = 'Left' WHERE roll_no = ?", (left_roll,))
                    flash("success", left_pick + " is now marked as Left.")
                    st.rerun()
                except Exception:
                    st.error("Could not update the student. Please try again.")


# ---------------------------------------------------------------------
# TAB 2: FEES RECORD
# ---------------------------------------------------------------------
with tab2:
    st.subheader("Fees")
    active = get_active_students()

    if active.empty:
        st.info("No students yet. Add students in the first tab or click 'Load demo data'.")
    else:
        # Pick a student and a month.
        options = [r["roll_no"] + " - " + r["name"] for _, r in active.iterrows()]
        f_col1, f_col2 = st.columns(2)
        fee_pick = f_col1.selectbox("Student", options, key="fee_student")
        fee_month = f_col2.text_input(
            "Month (YYYY-MM)", value=date.today().strftime("%Y-%m"), key="fee_month"
        ).strip()

        if not is_valid_month(fee_month):
            st.error("Please type the month like this: 2026-12")
        else:
            fee_roll = fee_pick.split(" - ")[0]
            student_row = active[active["roll_no"] == fee_roll].iloc[0]
            student_fee = 0 if pd.isna(student_row["monthly_fee"]) else int(student_row["monthly_fee"])

            # ---- Create this month's fee ----
            st.write("**Step 1: Create the fee for this month**")
            st.caption("Monthly fee of this student: " + str(student_fee))
            if st.button("Create fee for this month", key="create_fee"):
                existing = run_query(
                    "SELECT id FROM fees WHERE roll_no = ? AND month = ?", (fee_roll, fee_month)
                )
                if not existing.empty:
                    st.warning("A fee for this student and month already exists.")
                elif student_fee <= 0:
                    st.warning("This student's monthly fee is 0. Fee not created.")
                else:
                    try:
                        run_write(
                            """INSERT INTO fees (roll_no, month, amount_due, amount_paid)
                               VALUES (?, ?, ?, 0)""",
                            (fee_roll, fee_month, student_fee),
                        )
                        st.success("Fee created: " + str(student_fee) + " for " + fee_month)
                    except Exception:
                        st.error("Could not create the fee. Please try again.")

            # ---- Record a payment ----
            st.write("**Step 2: Record a payment**")
            record = run_query(
                "SELECT id, amount_due, amount_paid FROM fees WHERE roll_no = ? AND month = ?",
                (fee_roll, fee_month),
            )
            if record.empty:
                st.info("No fee exists for this student in " + fee_month + ". Create it first.")
            else:
                due = int(record.iloc[0]["amount_due"])
                paid = int(record.iloc[0]["amount_paid"])
                balance = due - paid
                r1, r2, r3, r4 = st.columns(4)
                r1.metric("Due", due)
                r2.metric("Paid", paid)
                r3.metric("Balance", balance)
                r4.metric("Status", fee_status(due, paid))

                if balance <= 0:
                    st.success("This month is fully paid.")
                else:
                    pay_now = st.number_input(
                        "Amount paying now", min_value=0, max_value=balance, step=100,
                        value=0, key="pay_now_" + fee_roll + "_" + fee_month,
                    )
                    if st.button("Record payment", key="record_payment"):
                        if pay_now <= 0:
                            st.warning("Please enter an amount greater than 0.")
                        elif pay_now > balance:
                            st.error("You cannot pay more than the balance (" + str(balance) + ").")
                        else:
                            try:
                                run_write(
                                    "UPDATE fees SET amount_paid = amount_paid + ?, paid_date = ? WHERE id = ?",
                                    (int(pay_now), date.today().isoformat(), int(record.iloc[0]["id"])),
                                )
                                flash("success", "Payment of " + str(int(pay_now)) + " recorded.")
                                st.rerun()
                            except Exception:
                                st.error("Could not record the payment. Please try again.")

            # ---- Month summary and defaulters ----
            st.divider()
            st.subheader("Summary for " + fee_month)
            month_fees = run_query(
                """SELECT f.roll_no, s.name, s.class, s.section, s.phone,
                          f.amount_due, f.amount_paid
                   FROM fees f LEFT JOIN students s ON s.roll_no = f.roll_no
                   WHERE f.month = ? ORDER BY f.roll_no""",
                (fee_month,),
            )
            if month_fees.empty:
                st.info("No fee records for this month yet.")
            else:
                month_fees["Balance"] = month_fees["amount_due"] - month_fees["amount_paid"]
                month_fees["Status"] = [
                    fee_status(d, p) for d, p in zip(month_fees["amount_due"], month_fees["amount_paid"])
                ]
                s1, s2, s3 = st.columns(3)
                s1.metric("Total due", int(month_fees["amount_due"].sum()))
                s2.metric("Collected", int(month_fees["amount_paid"].sum()))
                s3.metric("Pending", int(month_fees["Balance"].sum()))

                st.write("**Defaulters** (Unpaid or Partial)")
                defaulters = month_fees[month_fees["Status"] != "Paid"][
                    ["roll_no", "name", "class", "section", "phone", "amount_due", "amount_paid", "Balance", "Status"]
                ].rename(columns={
                    "roll_no": "Roll No", "name": "Name", "class": "Class", "section": "Section",
                    "phone": "Phone", "amount_due": "Due", "amount_paid": "Paid",
                })
                if defaulters.empty:
                    st.success("Nobody owes anything for this month.")
                else:
                    st.dataframe(defaulters, hide_index=True)

            # ---- All fee records ----
            st.divider()
            st.subheader("All fee records")
            all_fees = run_query(
                """SELECT f.roll_no, s.name, f.month, f.amount_due, f.amount_paid, f.paid_date
                   FROM fees f LEFT JOIN students s ON s.roll_no = f.roll_no
                   ORDER BY f.month DESC, f.roll_no"""
            )
            if all_fees.empty:
                st.info("No fee records yet.")
            else:
                all_fees["Balance"] = all_fees["amount_due"] - all_fees["amount_paid"]
                all_fees["Status"] = [
                    fee_status(d, p) for d, p in zip(all_fees["amount_due"], all_fees["amount_paid"])
                ]
                all_fees = all_fees.rename(columns={
                    "roll_no": "Roll No", "name": "Name", "month": "Month", "amount_due": "Due",
                    "amount_paid": "Paid", "paid_date": "Paid Date",
                })
                st.dataframe(all_fees, hide_index=True)


# ---------------------------------------------------------------------
# TAB 3: TESTS & MARKS
# ---------------------------------------------------------------------
with tab3:
    st.subheader("Create a test")
    class_list = get_class_list()
    section_list = get_section_list()

    if not class_list:
        st.info("No students yet. Add students first, or click 'Load demo data'.")
    else:
        with st.form("test_form"):
            t1, t2 = st.columns(2)
            test_class = t1.selectbox("Class", class_list)
            test_section = t2.selectbox("Section", section_list)
            test_subject = st.text_input("Subject *")
            test_title = st.text_input("Test Title *")
            test_date = st.date_input("Test Date", value=date.today())
            test_total = st.number_input("Total Marks", min_value=1, value=50, step=1)
            create_test = st.form_submit_button("Create Test")

        if create_test:
            if test_subject.strip() == "" or test_title.strip() == "":
                st.error("Please fill Subject and Test Title.")
            else:
                try:
                    run_write(
                        """INSERT INTO tests (class, section, subject, title, test_date, total_marks)
                           VALUES (?, ?, ?, ?, ?, ?)""",
                        (test_class, test_section, test_subject.strip(), test_title.strip(),
                         test_date.isoformat(), int(test_total)),
                    )
                    st.success("Test created. Scroll down to enter marks.")
                except Exception:
                    st.error("Could not create the test. Please try again.")

        # ---- Pick a test and enter marks ----
        st.divider()
        st.subheader("Enter marks")
        all_tests = run_query("SELECT * FROM tests ORDER BY test_date DESC, id DESC")

        if all_tests.empty:
            st.info("No tests yet. Create one above.")
        else:
            test_labels = [
                str(r["id"]) + " - Class " + str(r["class"]) + "-" + str(r["section"]) + " - "
                + str(r["subject"]) + " - " + str(r["title"]) + " (" + str(r["test_date"]) + ")"
                for _, r in all_tests.iterrows()
            ]
            test_pick = st.selectbox("Choose a test", test_labels, key="marks_test_pick")
            test_id = int(test_pick.split(" - ")[0])
            test_row = all_tests[all_tests["id"] == test_id].iloc[0]
            total_marks = int(test_row["total_marks"])

            # Students of that class and section.
            class_students = run_query(
                """SELECT roll_no, name FROM students
                   WHERE class = ? AND section = ? AND status = 'Active' ORDER BY roll_no""",
                (str(test_row["class"]), str(test_row["section"])),
            )

            if class_students.empty:
                st.warning("This class and section has no active students.")
            else:
                st.caption("Total marks: " + str(total_marks) + ". Leave Marks blank if the student was absent.")
                saved_marks = run_query(
                    "SELECT roll_no, marks_obtained FROM marks WHERE test_id = ?", (test_id,)
                )
                # Join students with any marks already saved.
                table = class_students.merge(saved_marks, on="roll_no", how="left")
                table.columns = ["Roll No", "Name", "Marks"]

                # An editable table: only the Marks column can be changed.
                edited = st.data_editor(
                    table,
                    hide_index=True,
                    disabled=["Roll No", "Name"],
                    column_config={
                        "Marks": st.column_config.NumberColumn(
                            "Marks", min_value=0, max_value=total_marks, step=0.5
                        )
                    },
                    key="marks_editor_" + str(test_id),
                )

                if st.button("Save Marks", key="save_marks"):
                    values = pd.to_numeric(edited["Marks"], errors="coerce")
                    too_big_or_small = values[(values < 0) | (values > total_marks)]
                    if len(too_big_or_small) > 0:
                        st.error("Marks must be between 0 and " + str(total_marks) + ". Please fix and save again.")
                    else:
                        try:
                            conn = get_connection()
                            for i in edited.index:
                                roll = edited.loc[i, "Roll No"]
                                value = values.loc[i]
                                if pd.isna(value):
                                    # blank = absent, so remove any old mark
                                    conn.execute(
                                        "DELETE FROM marks WHERE test_id = ? AND roll_no = ?", (test_id, roll)
                                    )
                                else:
                                    # insert, or update if it already exists
                                    conn.execute(
                                        """INSERT INTO marks (test_id, roll_no, marks_obtained)
                                           VALUES (?, ?, ?)
                                           ON CONFLICT(test_id, roll_no)
                                           DO UPDATE SET marks_obtained = excluded.marks_obtained""",
                                        (test_id, roll, float(value)),
                                    )
                            conn.commit()
                            conn.close()
                            st.success("Marks saved!")
                        except Exception:
                            st.error("Could not save the marks. Please try again.")

                # ---- Results ----
                st.divider()
                st.subheader("Results")
                results = run_query(
                    """SELECT m.roll_no, s.name, m.marks_obtained
                       FROM marks m JOIN students s ON s.roll_no = m.roll_no
                       WHERE m.test_id = ?""",
                    (test_id,),
                )
                if results.empty:
                    st.info("No marks saved for this test yet.")
                else:
                    results["Percentage"] = (results["marks_obtained"] / total_marks * 100).round(1)
                    results["Rank"] = results["Percentage"].rank(ascending=False, method="min").astype(int)
                    results["Result"] = ["Pass" if p >= 40 else "Fail" for p in results["Percentage"]]
                    results = results.sort_values("Rank").rename(columns={
                        "roll_no": "Roll No", "name": "Name", "marks_obtained": "Marks"
                    })

                    q1, q2, q3, q4 = st.columns(4)
                    q1.metric("Class average", str(round(results["Percentage"].mean(), 1)) + "%")
                    q2.metric("Highest", str(results["Percentage"].max()) + "%")
                    q3.metric("Lowest", str(results["Percentage"].min()) + "%")
                    q4.metric("Passed", str(int((results["Result"] == "Pass").sum())) + " / " + str(len(results)))
                    st.dataframe(results, hide_index=True)


# ---------------------------------------------------------------------
# TAB 4: ATTENDANCE
# ---------------------------------------------------------------------
with tab4:
    st.subheader("Mark attendance")
    att_classes = get_class_list()
    att_sections = get_section_list()

    if not att_classes:
        st.info("No students yet. Add students first, or click 'Load demo data'.")
    else:
        a1, a2, a3 = st.columns(3)
        att_class = a1.selectbox("Class", att_classes, key="att_class")
        att_section = a2.selectbox("Section", att_sections, key="att_section")
        att_date = a3.date_input("Date", value=date.today(), key="att_date")
        att_day = att_date.isoformat()

        att_students = run_query(
            """SELECT roll_no, name FROM students
               WHERE class = ? AND section = ? AND status = 'Active' ORDER BY roll_no""",
            (att_class, att_section),
        )

        if att_students.empty:
            st.warning("No active students in this class and section.")
        else:
            # Remember "Mark all present" clicks between page refreshes.
            if "att_version" not in st.session_state:
                st.session_state["att_version"] = 0
            this_choice = att_class + "|" + att_section + "|" + att_day

            if st.button("Mark all present", key="att_all_present_button"):
                st.session_state["att_version"] += 1
                st.session_state["att_all_present_for"] = this_choice

            # Start from what is already saved for this date (if anything).
            saved = run_query("SELECT roll_no, status FROM attendance WHERE date = ?", (att_day,))
            att_table = att_students.merge(saved, on="roll_no", how="left")
            att_table.columns = ["Roll No", "Name", "Status"]
            att_table["Status"] = att_table["Status"].fillna("Present")
            if st.session_state.get("att_all_present_for") == this_choice:
                att_table["Status"] = "Present"

            edited_att = st.data_editor(
                att_table,
                hide_index=True,
                disabled=["Roll No", "Name"],
                column_config={
                    "Status": st.column_config.SelectboxColumn(
                        "Status", options=["Present", "Absent", "Late"], required=True
                    )
                },
                key="att_editor_" + this_choice + "_" + str(st.session_state["att_version"]),
            )

            if st.button("Save attendance", key="att_save"):
                try:
                    conn = get_connection()
                    for i in edited_att.index:
                        # insert, or update if this student+date already exists
                        conn.execute(
                            """INSERT INTO attendance (roll_no, date, status) VALUES (?, ?, ?)
                               ON CONFLICT(roll_no, date) DO UPDATE SET status = excluded.status""",
                            (edited_att.loc[i, "Roll No"], att_day, edited_att.loc[i, "Status"]),
                        )
                    conn.commit()
                    conn.close()
                    st.session_state["att_all_present_for"] = None
                    st.success("Attendance saved for " + att_day + ".")
                except Exception:
                    st.error("Could not save attendance. Please try again.")

            # ---- Monthly report ----
            st.divider()
            st.subheader("Monthly report")
            report_month = st.text_input(
                "Month (YYYY-MM)", value=att_day[:7], key="att_report_month"
            ).strip()

            if not is_valid_month(report_month):
                st.error("Please type the month like this: 2026-12")
            else:
                records = run_query(
                    """SELECT a.roll_no, a.status FROM attendance a
                       JOIN students s ON s.roll_no = a.roll_no
                       WHERE s.class = ? AND s.section = ? AND SUBSTR(a.date, 1, 7) = ?""",
                    (att_class, att_section, report_month),
                )
                report_rows = []
                for _, student in att_students.iterrows():
                    mine = records[records["roll_no"] == student["roll_no"]]
                    present = int((mine["status"] == "Present").sum())
                    absent = int((mine["status"] == "Absent").sum())
                    late = int((mine["status"] == "Late").sum())
                    total_days = present + absent + late
                    if total_days > 0:
                        percent = round((present + late) / total_days * 100, 1)
                    else:
                        percent = None
                    report_rows.append({
                        "Roll No": student["roll_no"], "Name": student["name"],
                        "Present": present, "Absent": absent, "Late": late,
                        "Attendance %": percent,
                    })
                report = pd.DataFrame(report_rows)

                st.caption("Late counts as attended. Students below 75% are highlighted in red.")

                def highlight_low(row):
                    """Color the whole row red if attendance is below 75%."""
                    value = row["Attendance %"]
                    if pd.notna(value) and value < 75:
                        return ["background-color: #7a1f1f"] * len(row)
                    return [""] * len(row)

                st.dataframe(report.style.apply(highlight_low, axis=1), hide_index=True)

            # ---- Class summary for the chosen date ----
            st.divider()
            st.subheader("Summary for " + att_day)
            day_records = run_query(
                """SELECT a.status FROM attendance a
                   JOIN students s ON s.roll_no = a.roll_no
                   WHERE s.class = ? AND s.section = ? AND a.date = ?""",
                (att_class, att_section, att_day),
            )
            if day_records.empty:
                st.info("No attendance saved for this date yet.")
            else:
                total_marked = len(day_records)
                present_count = int((day_records["status"] == "Present").sum())
                absent_count = int((day_records["status"] == "Absent").sum())
                late_count = int((day_records["status"] == "Late").sum())
                d1, d2, d3, d4 = st.columns(4)
                d1.metric("Present %", str(round(present_count / total_marked * 100, 1)) + "%")
                d2.metric("Present", present_count)
                d3.metric("Absent", absent_count)
                d4.metric("Late", late_count)
