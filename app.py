import os
from functools import wraps
from datetime import date
from flask import Flask, render_template, request, redirect, url_for, flash, session, abort
from werkzeug.security import generate_password_hash, check_password_hash
from database import get_db, init_db

app = Flask(__name__)
app.config["SECRET_KEY"] = os.environ.get("SECRET_KEY", "change-this-development-key")
app.config["DATABASE"] = os.environ.get("DATABASE_PATH", "/app/data/fittrack.db")

def db():
    return get_db(app.config["DATABASE"])

@app.before_request
def prepare():
    init_db(app.config["DATABASE"])
    # Seed a configurable administrator for first launch.
    conn = db()
    email = os.environ.get("ADMIN_EMAIL", "admin@fittrack.local").lower()
    password = os.environ.get("ADMIN_PASSWORD", "FitTrack@123")
    existing = conn.execute("SELECT id FROM users WHERE email=?", (email,)).fetchone()
    if not existing:
        conn.execute("INSERT INTO users(name,email,password_hash,role) VALUES(?,?,?,?)",
                     ("FitTrack Admin", email, generate_password_hash(password), "admin"))
        conn.commit()
    conn.close()

def login_required(fn):
    @wraps(fn)
    def wrapped(*args, **kwargs):
        if "user_id" not in session:
            return redirect(url_for("login"))
        return fn(*args, **kwargs)
    return wrapped

def admin_required(fn):
    @wraps(fn)
    @login_required
    def wrapped(*args, **kwargs):
        if session.get("role") != "admin":
            abort(403)
        return fn(*args, **kwargs)
    return wrapped

@app.route("/")
def index():
    return redirect(url_for("dashboard") if session.get("user_id") else url_for("login"))

@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        name = request.form.get("name", "").strip()
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        if not name or not email or len(password) < 8:
            flash("Enter your name, a valid email, and a password of at least 8 characters.", "danger")
        else:
            conn = db()
            try:
                conn.execute("INSERT INTO users(name,email,password_hash,role) VALUES(?,?,?,?)",
                             (name, email, generate_password_hash(password), "member"))
                conn.commit()
                flash("Account created. You can now sign in.", "success")
                return redirect(url_for("login"))
            except Exception:
                flash("That email may already be registered.", "danger")
            finally:
                conn.close()
    return render_template("register.html")

@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        conn = db()
        user = conn.execute("SELECT * FROM users WHERE email=?", (email,)).fetchone()
        conn.close()
        if user and check_password_hash(user["password_hash"], password):
            session.clear()
            session.update(user_id=user["id"], name=user["name"], role=user["role"])
            return redirect(url_for("dashboard"))
        flash("Email or password is incorrect.", "danger")
    return render_template("login.html")

@app.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("login"))

@app.route("/dashboard")
@login_required
def dashboard():
    conn = db()
    if session["role"] == "admin":
        stats = {
            "members": conn.execute("SELECT COUNT(*) FROM users WHERE role='member'").fetchone()[0],
            "trainers": conn.execute("SELECT COUNT(*) FROM trainers").fetchone()[0],
            "plans": conn.execute("SELECT COUNT(*) FROM plans").fetchone()[0],
            "payments": conn.execute("SELECT COALESCE(SUM(amount),0) FROM payments").fetchone()[0],
        }
        recent = conn.execute("""SELECT a.checkin_date,u.name FROM attendance a
                               JOIN users u ON u.id=a.user_id ORDER BY a.id DESC LIMIT 6""").fetchall()
    else:
        stats = {"members": 1, "trainers": conn.execute("SELECT COUNT(*) FROM trainers").fetchone()[0],
                 "plans": conn.execute("SELECT COUNT(*) FROM plans").fetchone()[0], "payments": 0}
        recent = conn.execute("SELECT checkin_date FROM attendance WHERE user_id=? ORDER BY id DESC LIMIT 6",
                              (session["user_id"],)).fetchall()
    conn.close()
    return render_template("dashboard.html", stats=stats, recent=recent)

@app.route("/members", methods=["GET", "POST"])
@admin_required
def members():
    conn = db()
    if request.method == "POST":
        name, email = request.form.get("name","").strip(), request.form.get("email","").strip().lower()
        password = request.form.get("password","Member@123")
        if name and email:
            try:
                conn.execute("INSERT INTO users(name,email,password_hash,role) VALUES(?,?,?,'member')",
                             (name,email,generate_password_hash(password)))
                conn.commit()
                flash("Member added.", "success")
            except Exception:
                flash("Could not add member. Check whether the email already exists.", "danger")
        return redirect(url_for("members"))
    q = request.args.get("q","").strip()
    rows = conn.execute("SELECT id,name,email,created_at FROM users WHERE role='member' AND (name LIKE ? OR email LIKE ?) ORDER BY id DESC",
                        (f"%{q}%",f"%{q}%")).fetchall()
    conn.close()
    return render_template("members.html", members=rows, q=q)

@app.route("/members/delete/<int:user_id>", methods=["POST"])
@admin_required
def delete_member(user_id):
    conn = db()
    conn.execute("DELETE FROM users WHERE id=? AND role='member'", (user_id,))
    conn.commit()
    conn.close()
    flash("Member removed.", "success")
    return redirect(url_for("members"))

@app.route("/trainers", methods=["GET", "POST"])
@admin_required
def trainers():
    conn = db()
    if request.method == "POST":
        conn.execute("INSERT INTO trainers(name,specialty,email) VALUES(?,?,?)",
                     (request.form.get("name","").strip(), request.form.get("specialty","").strip(),
                      request.form.get("email","").strip()))
        conn.commit()
        flash("Trainer added.", "success")
        return redirect(url_for("trainers"))
    rows = conn.execute("SELECT * FROM trainers ORDER BY id DESC").fetchall()
    conn.close()
    return render_template("trainers.html", trainers=rows)

@app.route("/trainers/delete/<int:trainer_id>", methods=["POST"])
@admin_required
def delete_trainer(trainer_id):
    conn = db()
    conn.execute("DELETE FROM trainers WHERE id=?", (trainer_id,))
    conn.commit()
    conn.close()
    return redirect(url_for("trainers"))

@app.route("/plans", methods=["GET", "POST"])
@login_required
def plans():
    conn = db()
    if request.method == "POST":
        if session["role"] != "admin":
            abort(403)
        conn.execute("INSERT INTO plans(name,duration,price,description) VALUES(?,?,?,?)",
                     (request.form.get("name","").strip(), request.form.get("duration","").strip(),
                      float(request.form.get("price",0) or 0), request.form.get("description","").strip()))
        conn.commit()
        flash("Membership plan added.", "success")
        return redirect(url_for("plans"))
    rows = conn.execute("SELECT * FROM plans ORDER BY price").fetchall()
    conn.close()
    return render_template("plans.html", plans=rows)

@app.route("/plans/delete/<int:plan_id>", methods=["POST"])
@admin_required
def delete_plan(plan_id):
    conn = db()
    conn.execute("DELETE FROM plans WHERE id=?", (plan_id,))
    conn.commit()
    conn.close()
    return redirect(url_for("plans"))

@app.route("/attendance", methods=["GET", "POST"])
@login_required
def attendance():
    conn = db()
    if request.method == "POST":
        uid = request.form.get("user_id") if session["role"] == "admin" else session["user_id"]
        if uid:
            conn.execute("INSERT INTO attendance(user_id,checkin_date) VALUES(?,?)", (uid, date.today().isoformat()))
            conn.commit()
            flash("Attendance recorded.", "success")
        return redirect(url_for("attendance"))
    if session["role"] == "admin":
        rows = conn.execute("""SELECT a.id,u.name,a.checkin_date FROM attendance a JOIN users u ON u.id=a.user_id
                               ORDER BY a.id DESC LIMIT 100""").fetchall()
        people = conn.execute("SELECT id,name FROM users WHERE role='member' ORDER BY name").fetchall()
    else:
        rows = conn.execute("SELECT id,checkin_date FROM attendance WHERE user_id=? ORDER BY id DESC LIMIT 50",
                            (session["user_id"],)).fetchall()
        people = []
    conn.close()
    return render_template("attendance.html", rows=rows, people=people)

@app.route("/payments", methods=["GET", "POST"])
@admin_required
def payments():
    conn = db()
    if request.method == "POST":
        conn.execute("INSERT INTO payments(user_id,amount,note,paid_on) VALUES(?,?,?,?)",
                     (request.form.get("user_id"), float(request.form.get("amount",0) or 0),
                      request.form.get("note","").strip(), date.today().isoformat()))
        conn.commit()
        flash("Payment recorded.", "success")
        return redirect(url_for("payments"))
    rows = conn.execute("""SELECT p.*,u.name FROM payments p JOIN users u ON u.id=p.user_id ORDER BY p.id DESC""").fetchall()
    people = conn.execute("SELECT id,name FROM users WHERE role='member' ORDER BY name").fetchall()
    conn.close()
    return render_template("payments.html", payments=rows, people=people)

@app.route("/workouts", methods=["GET", "POST"])
@login_required
def workouts():
    conn = db()
    if request.method == "POST":
        if session["role"] != "admin":
            abort(403)
        conn.execute("INSERT INTO workouts(user_id,title,details) VALUES(?,?,?)",
                     (request.form.get("user_id"), request.form.get("title","").strip(),
                      request.form.get("details","").strip()))
        conn.commit()
        flash("Workout plan assigned.", "success")
        return redirect(url_for("workouts"))
    if session["role"] == "admin":
        rows = conn.execute("""SELECT w.*,u.name FROM workouts w JOIN users u ON u.id=w.user_id ORDER BY w.id DESC""").fetchall()
        people = conn.execute("SELECT id,name FROM users WHERE role='member' ORDER BY name").fetchall()
    else:
        rows = conn.execute("SELECT * FROM workouts WHERE user_id=? ORDER BY id DESC", (session["user_id"],)).fetchall()
        people = []
    conn.close()
    return render_template("workouts.html", workouts=rows, people=people)

@app.errorhandler(403)
def forbidden(_):
    return render_template("error.html", code=403, message="You do not have permission to view this page."), 403

@app.errorhandler(404)
def not_found(_):
    return render_template("error.html", code=404, message="The page you're looking for doesn't exist."), 404

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000, debug=False)
