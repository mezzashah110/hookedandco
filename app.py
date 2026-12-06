import os
from functools import wraps
from flask import Flask, render_template, request, redirect, url_for, session, flash
from dotenv import load_dotenv
from supabase import create_client, Client
from werkzeug.security import generate_password_hash, check_password_hash

load_dotenv(override=True)

app = Flask(__name__)
app.secret_key = os.environ.get("SECRET_KEY", "dev-secret-change-me")

SUPABASE_URL = os.environ.get("SUPABASE_URL", "").strip()
SUPABASE_KEY = os.environ.get("SUPABASE_KEY", "").strip()

supabase: Client | None = (
    create_client(SUPABASE_URL, SUPABASE_KEY)
    if SUPABASE_URL and SUPABASE_KEY
    else None
)


def login_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if not session.get("user_id"):
            flash("Please log in to your Hooked & Co. journal first.")
            return redirect(url_for("login"))
        return f(*args, **kwargs)
    return decorated_function


@app.route("/")
def index():
    if session.get("user_id"):
        return redirect(url_for("dashboard"))
    return redirect(url_for("login"))


@app.route("/signup", methods=["GET", "POST"])
def signup():
    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")

        if not email or not password:
            flash("Please fill in both email and password.")
            return redirect(url_for("signup"))

        existing = supabase.table("users").select("id").eq("email", email).execute()
        if existing.data:
            flash("An account with that email already exists.")
            return redirect(url_for("signup"))

        password_hash = generate_password_hash(password)
        created = supabase.table("users").insert({
            "email": email,
            "password_hash": password_hash
        }).execute()

        if created.data:
            session["user_id"] = created.data[0]["id"]
            session["user_email"] = created.data[0]["email"]
            return redirect(url_for("dashboard"))

        flash("Could not create account. Please try again.")
        return redirect(url_for("signup"))

    return render_template("signup.html")


@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")

        result = supabase.table("users").select("*").eq("email", email).execute()
        if not result.data:
            flash("Invalid email or password.")
            return redirect(url_for("login"))

        user = result.data[0]
        if not check_password_hash(user["password_hash"], password):
            flash("Invalid email or password.")
            return redirect(url_for("login"))

        session["user_id"] = user["id"]
        session["user_email"] = user["email"]
        return redirect(url_for("dashboard"))

    return render_template("login.html")


@app.route("/logout")
def logout():
    session.clear()
    flash("You have logged out.")
    return redirect(url_for("login"))


@app.route("/dashboard")
@login_required
def dashboard():
    user_id = session["user_id"]
    items = (
        supabase.table("items")
        .select("*")
        .eq("user_id", user_id)
        .order("id", desc=True)
        .execute()
    )
    return render_template(
        "dashboard.html",
        items=items.data or [],
        user_email=session.get("user_email")
    )


@app.route("/add", methods=["POST"])
@login_required
def add_item():
    title = request.form.get("title", "").strip()
    if title:
        supabase.table("items").insert({
            "user_id": session["user_id"],
            "title": title,
            "is_done": False
        }).execute()
    return redirect(url_for("dashboard"))


@app.route("/toggle/<int:item_id>", methods=["POST"])
@login_required
def toggle_item(item_id):
    user_id = session["user_id"]
    current = (
        supabase.table("items")
        .select("is_done")
        .eq("id", item_id)
        .eq("user_id", user_id)
        .execute()
    )
    if current.data:
        new_status = not current.data[0]["is_done"]
        supabase.table("items").update({"is_done": new_status}).eq("id", item_id).eq("user_id", user_id).execute()
    return redirect(url_for("dashboard"))


@app.route("/delete/<int:item_id>", methods=["POST"])
@login_required
def delete_item(item_id):
    user_id = session["user_id"]
    supabase.table("items").delete().eq("id", item_id).eq("user_id", user_id).execute()
    return redirect(url_for("dashboard"))


if __name__ == "__main__":
    app.run(debug=True)