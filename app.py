
from flask import (
    Flask, render_template, request, redirect,
    url_for, session, flash
)
from werkzeug.security import generate_password_hash, check_password_hash
from functools import wraps
from psycopg2 import connect, IntegrityError
from psycopg2.extras import RealDictCursor
import os

app = Flask(__name__)

app.secret_key = os.getenv("SECRET_KEY", "temporary-secret-key")

DATABASE_URL = os.getenv("DATABASE_URL")


# ---------------- DATABASE ----------------

class Database:
    def __init__(self):
        if not DATABASE_URL:
            raise RuntimeError("DATABASE_URL is not configured.")

        self.connection = connect(
            DATABASE_URL,
            sslmode="require",
            cursor_factory=RealDictCursor,
            connect_timeout=10
        )

    def execute(self, query, params=()):
        cursor = self.connection.cursor()
        cursor.execute(query.replace("?", "%s"), params)
        return cursor

    def commit(self):
        self.connection.commit()

    def rollback(self):
        self.connection.rollback()

    def close(self):
        self.connection.close()


def get_db():
    return Database()


# ---------------- LOGIN DECORATORS ----------------

def login_required(func):
    @wraps(func)
    def wrapper(*args, **kwargs):
        if "user_id" not in session:
            flash("Please login first.")
            return redirect(url_for("login"))
        return func(*args, **kwargs)
    return wrapper


def admin_required(func):
    @wraps(func)
    def wrapper(*args, **kwargs):
        if not session.get("admin"):
            flash("Admin login required.")
            return redirect(url_for("admin_login"))
        return func(*args, **kwargs)
    return wrapper


# ---------------- HOME ----------------

@app.route("/")
def index():
    conn = get_db()

    reports = conn.execute(
        "SELECT reports.*, users.username FROM reports "
        "LEFT JOIN users ON reports.user_id = users.id "
        "ORDER BY reports.id DESC"
    ).fetchall()

    conn.close()

    return render_template("index.html", reports=reports)


# ---------------- REGISTER ----------------

@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        username = request.form.get("username", "").strip()
        email = request.form.get("email", "").strip()
        password = request.form.get("password", "")

        if not username or not email or not password:
            flash("Please fill all fields.")
            return redirect(url_for("register"))

        hashed_password = generate_password_hash(password)

        conn = get_db()

        try:
            conn.execute(
                "INSERT INTO users (username, email, password) "
                "VALUES (?, ?, ?)",
                (username, email, hashed_password)
            )

            conn.commit()
            flash("Registration successful. Please login.")
            return redirect(url_for("login"))

        except IntegrityError:
            conn.rollback()
            flash("Email already registered.")

        finally:
            conn.close()

    return render_template("register.html")


# ---------------- LOGIN ----------------

@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        email = request.form.get("email", "").strip()
        password = request.form.get("password", "")

        conn = get_db()

        user = conn.execute(
            "SELECT * FROM users WHERE email = ?",
            (email,)
        ).fetchone()

        conn.close()

        if user and check_password_hash(user["password"], password):
            session["user_id"] = user["id"]
            session["username"] = user["username"]
            session["role"] = user["role"]

            flash("Login successful.")
            return redirect(url_for("index"))

        flash("Invalid email or password.")

    return render_template("login.html")


# ---------------- LOGOUT ----------------

@app.route("/logout")
def logout():
    session.clear()
    flash("Logged out successfully.")
    return redirect(url_for("index"))


# ---------------- REPORT ITEM ----------------

@app.route("/report", methods=["GET", "POST"])
@login_required
def report():
    if request.method == "POST":
        title = request.form.get("title", "").strip()
        description = request.form.get("description", "").strip()
        location = request.form.get("location", "").strip()
        date = request.form.get("date", "")
        category = request.form.get("category", "").strip()
        item_type = request.form.get("type", "").strip()
        image = request.form.get("image", "").strip()

        if not title:
            flash("Item title is required.")
            return redirect(url_for("report"))

        conn = get_db()

        try:
            conn.execute("""
                INSERT INTO reports
                (user_id, title, description, location, date,
                 category, type, image)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                session["user_id"], title, description, location,
                date, category, item_type, image
            ))

            conn.commit()

        finally:
            conn.close()

        flash("Report submitted successfully.")
        return redirect(url_for("index"))

    return render_template("report.html")


# ---------------- DASHBOARD ----------------

@app.route("/dashboard")
@login_required
def dashboard():
    conn = get_db()

    reports = conn.execute(
        "SELECT * FROM reports WHERE user_id = ? ORDER BY id DESC",
        (session["user_id"],)
    ).fetchall()

    claims = conn.execute("""
        SELECT claims.*, reports.title
        FROM claims
        JOIN reports ON claims.item_id = reports.id
        WHERE claims.user_id = ?
        ORDER BY claims.id DESC
    """, (session["user_id"],)).fetchall()

    conn.close()

    return render_template(
        "dashboard.html",
        reports=reports,
        claims=claims
    )


# ---------------- EDIT REPORT ----------------

@app.route("/edit/<int:report_id>", methods=["GET", "POST"])
@login_required
def edit(report_id):
    conn = get_db()

    item = conn.execute(
        "SELECT * FROM reports WHERE id = ? AND user_id = ?",
        (report_id, session["user_id"])
    ).fetchone()

    if not item:
        conn.close()
        flash("Report not found.")
        return redirect(url_for("dashboard"))

    if request.method == "POST":
        conn.execute("""
            UPDATE reports
            SET title = ?, description = ?, location = ?,
                date = ?, category = ?, type = ?, image = ?
            WHERE id = ? AND user_id = ?
        """, (
            request.form.get("title", ""),
            request.form.get("description", ""),
            request.form.get("location", ""),
            request.form.get("date", ""),
            request.form.get("category", ""),
            request.form.get("type", ""),
            request.form.get("image", ""),
            report_id,
            session["user_id"]
        ))

        conn.commit()
        conn.close()

        flash("Report updated successfully.")
        return redirect(url_for("dashboard"))

    conn.close()
    return render_template("edit.html", item=item)


# ---------------- DELETE REPORT ----------------

@app.route("/delete/<int:report_id>", methods=["POST"])
@login_required
def delete(report_id):
    conn = get_db()

    item = conn.execute(
        "SELECT id FROM reports WHERE id = ? AND user_id = ?",
        (report_id, session["user_id"])
    ).fetchone()

    if item:
        conn.execute(
            "DELETE FROM claims WHERE item_id = ?",
            (report_id,)
        )

        conn.execute(
            "DELETE FROM reports WHERE id = ? AND user_id = ?",
            (report_id, session["user_id"])
        )

        conn.commit()
        flash("Report deleted successfully.")
    else:
        flash("Report not found.")

    conn.close()
    return redirect(url_for("dashboard"))


# ---------------- CLAIM ITEM ----------------

@app.route("/claim/<int:item_id>", methods=["GET", "POST"])
@login_required
def claim(item_id):
    conn = get_db()

    item = conn.execute(
        "SELECT * FROM reports WHERE id = ?",
        (item_id,)
    ).fetchone()

    if not item:
        conn.close()
        flash("Item not found.")
        return redirect(url_for("index"))

    if item["user_id"] == session["user_id"]:
        conn.close()
        flash("You cannot claim your own report.")
        return redirect(url_for("index"))

    if request.method == "POST":
        message = request.form.get("message", "").strip()

        existing = conn.execute(
            "SELECT id FROM claims WHERE item_id = ? AND user_id = ?",
            (item_id, session["user_id"])
        ).fetchone()

        if existing:
            flash("You have already submitted a claim.")
        else:
            conn.execute("""
                INSERT INTO claims (item_id, user_id, message)
                VALUES (?, ?, ?)
            """, (item_id, session["user_id"], message))

            conn.commit()
            flash("Claim submitted successfully.")

        conn.close()
        return redirect(url_for("dashboard"))

    conn.close()
    return render_template("claim.html", item=item)


# ---------------- ADMIN LOGIN ----------------

@app.route("/admin", methods=["GET", "POST"])
@app.route("/admin/login", methods=["GET", "POST"])
def admin_login():
    if request.method == "POST":
        username = request.form.get("username", "")
        password = request.form.get("password", "")

        admin_username = os.getenv("ADMIN_USERNAME")
        admin_password = os.getenv("ADMIN_PASSWORD")

        if (
            admin_username
            and admin_password
            and username == admin_username
            and password == admin_password
        ):
            session["admin"] = True
            flash("Admin login successful.")
            return redirect(url_for("admin_dashboard"))

        flash("Invalid admin credentials.")

    return render_template("admin_login.html")


# ---------------- ADMIN DASHBOARD ----------------

@app.route("/admin/dashboard")
@admin_required
def admin_dashboard():
    conn = get_db()

    users = conn.execute(
        "SELECT * FROM users ORDER BY id DESC"
    ).fetchall()

    reports = conn.execute("""
        SELECT reports.*, users.username
        FROM reports
        LEFT JOIN users ON reports.user_id = users.id
        ORDER BY reports.id DESC
    """).fetchall()

    claims = conn.execute("""
        SELECT claims.*, reports.title, users.username
        FROM claims
        LEFT JOIN reports ON claims.item_id = reports.id
        LEFT JOIN users ON claims.user_id = users.id
        ORDER BY claims.id DESC
    """).fetchall()

    conn.close()

    return render_template(
        "admin_dashboard.html",
        users=users,
        reports=reports,
        claims=claims
    )


# ---------------- APPROVE CLAIM ----------------

@app.route("/admin/approve-claim/<int:claim_id>", methods=["POST"])
@admin_required
def approve_claim(claim_id):
    conn = get_db()

    claim_data = conn.execute(
        "SELECT item_id FROM claims WHERE id = ?",
        (claim_id,)
    ).fetchone()

    if claim_data:
        conn.execute(
            "UPDATE claims SET status = 'Approved' WHERE id = ?",
            (claim_id,)
        )

        conn.execute(
            "UPDATE reports SET status = 'Claimed' WHERE id = ?",
            (claim_data["item_id"],)
        )

        conn.commit()
        flash("Claim approved.")
    else:
        flash("Claim not found.")

    conn.close()
    return redirect(url_for("admin_dashboard"))


# ---------------- REJECT CLAIM ----------------

@app.route("/admin/reject-claim/<int:claim_id>", methods=["POST"])
@admin_required
def reject_claim(claim_id):
    conn = get_db()

    conn.execute(
        "UPDATE claims SET status = 'Rejected' WHERE id = ?",
        (claim_id,)
    )

    conn.commit()
    conn.close()

    flash("Claim rejected.")
    return redirect(url_for("admin_dashboard"))


# ---------------- ADMIN DELETE USER ----------------

@app.route("/admin/delete-user/<int:user_id>", methods=["POST"])
@admin_required
def admin_delete_user(user_id):
    conn = get_db()

    conn.execute(
        "DELETE FROM claims WHERE user_id = ? OR item_id IN "
        "(SELECT id FROM reports WHERE user_id = ?)",
        (user_id, user_id)
    )

    conn.execute(
        "DELETE FROM reports WHERE user_id = ?",
        (user_id,)
    )

    conn.execute(
        "DELETE FROM users WHERE id = ?",
        (user_id,)
    )

    conn.commit()
    conn.close()

    flash("User deleted successfully.")
    return redirect(url_for("admin_dashboard"))


# ---------------- ADMIN DELETE REPORT ----------------

@app.route("/admin/delete-report/<int:report_id>", methods=["POST"])
@admin_required
def admin_delete_report(report_id):
    conn = get_db()

    conn.execute(
        "DELETE FROM claims WHERE item_id = ?",
        (report_id,)
    )

    conn.execute(
        "DELETE FROM reports WHERE id = ?",
        (report_id,)
    )

    conn.commit()
    conn.close()

    flash("Report deleted successfully.")
    return redirect(url_for("admin_dashboard"))


# ---------------- ADMIN LOGOUT ----------------

@app.route("/admin/logout")
@admin_required
def admin_logout():
    session.pop("admin", None)
    flash("Admin logged out.")
    return redirect(url_for("admin_login"))


# ---------------- RUN APP ----------------

if __name__ == "__main__":
    app.run(debug=True)
