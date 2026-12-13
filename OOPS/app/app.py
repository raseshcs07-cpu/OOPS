"""Student Management System - Streamlit + SQLite
Run:  pip install streamlit pandas
      streamlit run app.py
"""
import sqlite3
import pandas as pd
import streamlit as st

DB = "students.db"
COURSES = ["B.Tech CSE", "B.Tech ECE", "B.Tech ME", "BCA", "MCA", "B.Com", "BBA", "B.Sc"]

st.set_page_config(page_title="Student Management", page_icon="🎓", layout="wide")


# ---------- Database ----------
def conn():
    return sqlite3.connect(DB)


def init_db():
    with conn() as c:
        c.execute(
            """CREATE TABLE IF NOT EXISTS students (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                roll_no TEXT UNIQUE NOT NULL,
                name TEXT NOT NULL,
                email TEXT,
                phone TEXT,
                course TEXT,
                year INTEGER,
                gpa REAL,
                attendance REAL,
                status TEXT DEFAULT 'Active'
            )"""
        )


def load_students():
    with conn() as c:
        return pd.read_sql_query("SELECT * FROM students ORDER BY roll_no", c)


def add_student(d):
    try:
        with conn() as c:
            c.execute(
                """INSERT INTO students (roll_no,name,email,phone,course,year,gpa,attendance,status)
                   VALUES (:roll_no,:name,:email,:phone,:course,:year,:gpa,:attendance,:status)""",
                d,
            )
        return True, "Student added successfully."
    except sqlite3.IntegrityError:
        return False, "Roll number already exists."


def update_student(sid, d):
    d["id"] = sid
    with conn() as c:
        c.execute(
            """UPDATE students SET name=:name,email=:email,phone=:phone,course=:course,
               year=:year,gpa=:gpa,attendance=:attendance,status=:status WHERE id=:id""",
            d,
        )


def delete_student(sid):
    with conn() as c:
        c.execute("DELETE FROM students WHERE id=?", (sid,))


# ---------- Pages ----------
def dashboard():
    st.title("📊 Dashboard")
    df = load_students()
    if df.empty:
        st.info("No students yet. Add some from the sidebar.")
        return
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Total Students", len(df))
    c2.metric("Active", int((df.status == "Active").sum()))
    c3.metric("Average GPA", f"{df.gpa.mean():.2f}")
    c4.metric("Avg Attendance", f"{df.attendance.mean():.1f}%")

    left, right = st.columns(2)
    with left:
        st.subheader("Students per course")
        st.bar_chart(df.course.value_counts())
    with right:
        st.subheader("Average GPA per course")
        st.bar_chart(df.groupby("course").gpa.mean())

    st.subheader("🏆 Top 5 students")
    st.dataframe(
        df.nlargest(5, "gpa")[["roll_no", "name", "course", "gpa"]],
        hide_index=True, use_container_width=True,
    )
    low = df[df.attendance < 75]
    if not low.empty:
        st.subheader("⚠️ Low attendance (<75%)")
        st.dataframe(low[["roll_no", "name", "course", "attendance"]],
                     hide_index=True, use_container_width=True)


def view_students():
    st.title("📋 All Students")
    df = load_students()
    if df.empty:
        st.info("No records found.")
        return
    c1, c2, c3 = st.columns([2, 1, 1])
    q = c1.text_input("Search by name / roll no / email")
    course = c2.selectbox("Course", ["All"] + sorted(df.course.dropna().unique().tolist()))
    status = c3.selectbox("Status", ["All", "Active", "Inactive", "Graduated"])
    if q:
        m = (df.name.str.contains(q, case=False, na=False)
             | df.roll_no.str.contains(q, case=False, na=False)
             | df.email.str.contains(q, case=False, na=False))
        df = df[m]
    if course != "All":
        df = df[df.course == course]
    if status != "All":
        df = df[df.status == status]

    st.caption(f"{len(df)} record(s)")
    st.dataframe(df.drop(columns="id"), hide_index=True, use_container_width=True)
    st.download_button("⬇️ Export CSV", df.to_csv(index=False).encode(),
                       "students.csv", "text/csv")


def form_fields(s=None):
    s = s or {}
    c1, c2 = st.columns(2)
    name = c1.text_input("Full name", s.get("name", ""))
    email = c2.text_input("Email", s.get("email", "") or "")
    phone = c1.text_input("Phone", s.get("phone", "") or "")
    course = c2.selectbox("Course", COURSES,
                          index=COURSES.index(s["course"]) if s.get("course") in COURSES else 0)
    year = c1.number_input("Year", 1, 5, int(s.get("year", 1) or 1))
    status = c2.selectbox("Status", ["Active", "Inactive", "Graduated"],
                          index=["Active", "Inactive", "Graduated"].index(s.get("status", "Active")))
    gpa = c1.slider("GPA", 0.0, 10.0, float(s.get("gpa", 7.0) or 7.0), 0.1)
    att = c2.slider("Attendance %", 0.0, 100.0, float(s.get("attendance", 85.0) or 85.0), 1.0)
    return dict(name=name.strip(), email=email.strip(), phone=phone.strip(), course=course,
                year=int(year), gpa=gpa, attendance=att, status=status)


def add_page():
    st.title("➕ Add Student")
    with st.form("add_form", clear_on_submit=True):
        roll = st.text_input("Roll number")
        data = form_fields()
        if st.form_submit_button("Save", type="primary"):
            if not roll.strip() or not data["name"]:
                st.error("Roll number and name are required.")
            else:
                data["roll_no"] = roll.strip()
                ok, msg = add_student(data)
                (st.success if ok else st.error)(msg)


def edit_page():
    st.title("✏️ Edit / Delete Student")
    df = load_students()
    if df.empty:
        st.info("No records to edit.")
        return
    options = {f"{r.roll_no} - {r.name}": r.id for r in df.itertuples()}
    choice = st.selectbox("Select student", list(options))
    sid = options[choice]
    s = df[df.id == sid].iloc[0].to_dict()

    with st.form("edit_form"):
        data = form_fields(s)
        if st.form_submit_button("Update", type="primary"):
            update_student(sid, data)
            st.success("Updated.")
            st.rerun()

    st.divider()
    if st.checkbox("I want to delete this student"):
        if st.button("🗑️ Delete permanently"):
            delete_student(sid)
            st.success("Deleted.")
            st.rerun()


# ---------- Main ----------
init_db()
page = st.sidebar.radio("Navigation", ["Dashboard", "View Students", "Add Student", "Edit / Delete"])
st.sidebar.caption("🎓 Student Management System")
{"Dashboard": dashboard, "View Students": view_students,
 "Add Student": add_page, "Edit / Delete": edit_page}[page]()