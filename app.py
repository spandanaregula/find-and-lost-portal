
from flask import Flask, render_template, request, redirect, url_for, session, flash
from werkzeug.security import generate_password_hash, check_password_hash
from dotenv import load_dotenv
import sqlite3
import os
from functools import wraps

load_dotenv()

app = Flask(__name__)
app.secret_key = os.getenv("SECRET_KEY", "change-this-secret-key-before-deployment")

DB_NAME = "findit.db"

ADMIN_USERNAME = os.getenv("ADMIN_USERNAME", "admin")
ADMIN_PASSWORD = os.getenv("ADMIN_PASSWORD", "admin123")


def get_db():
    conn = sqlite3.connect(DB_NAME)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    conn = get_db()
    conn.execute("""
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT NOT NULL,
            email TEXT NOT NULL UNIQUE,
            password TEXT NOT NULL
        )
    """)
    conn.execute("""
        CREATE TABLE IF NOT EXISTS reports (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER,
            item_name TEXT NOT NULL,
            item_type TEXT NOT NULL CHECK(item_type IN ('Lost', 'Found')),
            location TEXT NOT NULL,
            description TEXT NOT NULL,
            contact TEXT NOT NULL,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY(user_id) REFERENCES users(id)
        )
    """)
    conn.execute("""
        CREATE TABLE IF NOT EXISTS claims (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            item_id INTEGER NOT NULL,
            claimant_username TEXT NOT NULL,
            message TEXT NOT NULL,
            status TEXT NOT NULL DEFAULT 'Pending',
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY(item_id) REFERENCES reports(id)
        )
    """)
    conn.commit()
    conn.close()


def login_required(route):
    @wraps(route)
    def wrapped(*args, **kwargs):
        if "user_id" not in session:
            flash("Please login first.", "warning")
            return redirect(url_for("login"))
        return route(*args, **kwargs)
    return wrapped


def admin_required(route):
    @wraps(route)
    def wrapped(*args, **kwargs):
        if not session.get("admin"):
            flash("Please login as admin.", "warning")
            return redirect(url_for("admin_login"))
        return route(*args, **kwargs)
    return wrapped


@app.route("/")
def home():
    conn = get_db()
    lost_items = conn.execute(
        "SELECT * FROM reports WHERE item_type='Lost' ORDER BY id DESC"
    ).fetchall()
    found_items = conn.execute(
        "SELECT * FROM reports WHERE item_type='Found' ORDER BY id DESC"
    ).fetchall()
    conn.close()
    return render_template("index.html", lost_items=lost_items, found_items=found_items)


@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        username = request.form["username"].strip()
        email = request.form["email"].strip().lower()
        password = request.form["password"]

        if not username or not email or not password:
            flash("Please fill in every field.", "danger")
            return redirect(url_for("register"))

        conn = get_db()
        try:
            conn.execute(
                "INSERT INTO users (username, email, password) VALUES (?, ?, ?)",
                (username, email, generate_password_hash(password))
            )
            conn.commit()
            flash("Registration successful. Please login.", "success")
            return redirect(url_for("login"))
        except sqlite3.IntegrityError:
            flash("This email is already registered. Please login.", "warning")
            return redirect(url_for("login"))
        finally:
            conn.close()

    return render_template("register.html")


@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        email = request.form["email"].strip().lower()
        password = request.form["password"]
        conn = get_db()
        user = conn.execute("SELECT * FROM users WHERE email=?", (email,)).fetchone()
        conn.close()

        if user and check_password_hash(user["password"], password):
            session.clear()
            session["user_id"] = user["id"]
            session["username"] = user["username"]
            return redirect(url_for("home"))

        flash("Invalid Email or Password!", "danger")

    return render_template("login.html")


@app.route("/logout")
def logout():
    session.clear()
    flash("You have been logged out.", "success")
    return redirect(url_for("home"))


@app.route("/report", methods=["GET", "POST"])
@login_required
def report():
    if request.method == "POST":
        item_name = request.form["item_name"].strip()
        item_type = request.form["item_type"]
        location = request.form["location"].strip()
        description = request.form["description"].strip()
        contact = request.form["contact"].strip()

        if not all([item_name, item_type, location, description, contact]):
            flash("Please complete all fields.", "danger")
            return redirect(url_for("report"))

        conn = get_db()
        conn.execute("""
            INSERT INTO reports (user_id, item_name, item_type, location, description, contact)
            VALUES (?, ?, ?, ?, ?, ?)
        """, (session["user_id"], item_name, item_type, location, description, contact))
        conn.commit()
        conn.close()
        flash("Your item report was submitted.", "success")
        return redirect(url_for("dashboard"))

    return render_template("report.html")


@app.route("/dashboard")
@login_required
def dashboard():
    conn = get_db()
    reports = conn.execute(
        "SELECT * FROM reports WHERE user_id=? ORDER BY id DESC",
        (session["user_id"],)
    ).fetchall()
    lost_count = sum(1 for row in reports if row["item_type"] == "Lost")
    found_count = sum(1 for row in reports if row["item_type"] == "Found")
    claims = conn.execute(
        "SELECT claims.*, reports.item_name FROM claims "
        "JOIN reports ON claims.item_id=reports.id "
        "WHERE claims.claimant_username=? ORDER BY claims.id DESC",
        (session["username"],)
    ).fetchall()
    conn.close()
    return render_template(
        "dashboard.html", reports=reports, lost_count=lost_count,
        found_count=found_count, claims=claims
    )


@app.route("/edit/<int:item_id>", methods=["GET", "POST"])
@login_required
def edit(item_id):
    conn = get_db()
    item = conn.execute(
        "SELECT * FROM reports WHERE id=? AND user_id=?",
        (item_id, session["user_id"])
    ).fetchone()

    if item is None:
        conn.close()
        flash("Report not found or you do not own it.", "danger")
        return redirect(url_for("dashboard"))

    if request.method == "POST":
        conn.execute("""
            UPDATE reports
            SET item_name=?, item_type=?, location=?, description=?, contact=?
            WHERE id=? AND user_id=?
        """, (
            request.form["item_name"].strip(),
            request.form["item_type"],
            request.form["location"].strip(),
            request.form["description"].strip(),
            request.form["contact"].strip(),
            item_id, session["user_id"]
        ))
        conn.commit()
        conn.close()
        flash("Report updated successfully.", "success")
        return redirect(url_for("dashboard"))

    conn.close()
    return render_template("edit.html", item=item)


@app.route("/delete/<int:item_id>", methods=["POST"])
@login_required
def delete(item_id):
    conn = get_db()
    conn.execute("DELETE FROM claims WHERE item_id=?", (item_id,))
    conn.execute(
        "DELETE FROM reports WHERE id=? AND user_id=?",
        (item_id, session["user_id"])
    )
    conn.commit()
    conn.close()
    flash("Report deleted.", "success")
    return redirect(url_for("dashboard"))


@app.route("/claim/<int:item_id>", methods=["GET", "POST"])
@login_required
def claim_item(item_id):
    conn = get_db()
    item = conn.execute(
        "SELECT * FROM reports WHERE id=? AND item_type='Found'",
        (item_id,)
    ).fetchone()

    if item is None:
        conn.close()
        flash("Found item not available.", "danger")
        return redirect(url_for("home"))

    if request.method == "POST":
        message = request.form["message"].strip()
        if not message:
            flash("Please explain why this item belongs to you.", "danger")
            conn.close()
            return redirect(url_for("claim_item", item_id=item_id))

        conn.execute("""
            INSERT INTO claims (item_id, claimant_username, message)
            VALUES (?, ?, ?)
        """, (item_id, session["username"], message))
        conn.commit()
        conn.close()
        flash("Claim submitted. Admin will review your request.", "success")
        return redirect(url_for("dashboard"))

    conn.close()
    return render_template("claim.html", item=item)


@app.route("/admin-login", methods=["GET", "POST"])
def admin_login():
    if request.method == "POST":
        username = request.form["username"].strip()
        password = request.form["password"]
        if username == ADMIN_USERNAME and password == ADMIN_PASSWORD:
            session.clear()
            session["admin"] = True
            return redirect(url_for("admin_dashboard"))
        flash("Invalid admin username or password.", "danger")
    return render_template("admin_login.html")


@app.route("/admin-dashboard")
@admin_required
def admin_dashboard():
    conn = get_db()
    users = conn.execute("SELECT id, username, email FROM users ORDER BY id DESC").fetchall()
    reports = conn.execute("SELECT * FROM reports ORDER BY id DESC").fetchall()
    claims = conn.execute("""
        SELECT claims.*, reports.item_name, reports.location
        FROM claims JOIN reports ON claims.item_id=reports.id
        ORDER BY claims.id DESC
    """).fetchall()
    stats = {
        "users": len(users),
        "reports": len(reports),
        "lost": sum(1 for r in reports if r["item_type"] == "Lost"),
        "found": sum(1 for r in reports if r["item_type"] == "Found"),
        "pending": sum(1 for c in claims if c["status"] == "Pending")
    }
    conn.close()
    return render_template(
        "admin_dashboard.html", users=users, reports=reports,
        claims=claims, stats=stats
    )


@app.route("/admin/delete-user/<int:user_id>", methods=["POST"])
@admin_required
def admin_delete_user(user_id):
    conn = get_db()
    conn.execute("DELETE FROM claims WHERE claimant_username IN "
                 "(SELECT username FROM users WHERE id=?)", (user_id,))
    conn.execute("DELETE FROM reports WHERE user_id=?", (user_id,))
    conn.execute("DELETE FROM users WHERE id=?", (user_id,))
    conn.commit()
    conn.close()
    flash("User and their reports deleted.", "success")
    return redirect(url_for("admin_dashboard"))


@app.route("/admin/delete-report/<int:item_id>", methods=["POST"])
@admin_required
def admin_delete_report(item_id):
    conn = get_db()
    conn.execute("DELETE FROM claims WHERE item_id=?", (item_id,))
    conn.execute("DELETE FROM reports WHERE id=?", (item_id,))
    conn.commit()
    conn.close()
    flash("Report deleted by admin.", "success")
    return redirect(url_for("admin_dashboard"))


@app.route("/admin/claim/<int:claim_id>/<action>", methods=["POST"])
@admin_required
def admin_update_claim(claim_id, action):
    if action not in ("approve", "reject"):
        flash("Invalid claim action.", "danger")
        return redirect(url_for("admin_dashboard"))

    new_status = "Approved" if action == "approve" else "Rejected"
    conn = get_db()
    conn.execute("UPDATE claims SET status=? WHERE id=?", (new_status, claim_id))
    conn.commit()
    conn.close()
    flash(f"Claim {new_status.lower()}.", "success")
    return redirect(url_for("admin_dashboard"))


@app.route("/admin-logout")
def admin_logout():
    session.clear()
    return redirect(url_for("admin_login"))


if __name__ == "__main__":
    init_db()
    app.run(debug=True)
