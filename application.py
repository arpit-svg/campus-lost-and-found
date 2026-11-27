# application.py
# Campus Lost and Found System - main Flask application
# (Elastic Beanstalk looks for a file named application.py with a variable named "application")

import uuid
from datetime import datetime
from functools import wraps

from flask import Flask, flash, jsonify, redirect, render_template, request, session, url_for
from werkzeug.security import check_password_hash, generate_password_hash

import aws_helper
import config

application = Flask(__name__)
application.secret_key = config.SECRET_KEY
application.config["MAX_CONTENT_LENGTH"] = config.MAX_IMAGE_SIZE_MB * 1024 * 1024
app = application  # shorter name to use in this file


# ---------------- helper functions ----------------

def login_required(f):
    @wraps(f)
    def wrapper(*args, **kwargs):
        if "email" not in session:
            flash("Please login first.", "warning")
            return redirect(url_for("login", next=request.path))
        return f(*args, **kwargs)
    return wrapper


def admin_required(f):
    @wraps(f)
    def wrapper(*args, **kwargs):
        if session.get("role") != "admin":
            flash("Only admin can open that page.", "danger")
            return redirect(url_for("index"))
        return f(*args, **kwargs)
    return wrapper


def allowed_file(filename):
    return "." in filename and filename.rsplit(".", 1)[1].lower() in config.ALLOWED_EXTENSIONS


def now():
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def can_edit(item):
    """Owner of the item or admin can edit / delete it."""
    return session.get("email") == item["posted_by"] or session.get("role") == "admin"


def add_image_urls(items):
    for item in items:
        item["image_url"] = aws_helper.get_image_url(item.get("image_key"))
    return items


def search_items(items, keyword="", category="", item_type="", status=""):
    """Simple search: filters the list of items in python."""
    keyword = keyword.lower().strip()
    result = []
    for item in items:
        if keyword:
            text = (item["title"] + " " + item["description"] + " " + item["location"]).lower()
            if keyword not in text:
                continue
        if category and item["category"] != category:
            continue
        if item_type and item["type"] != item_type:
            continue
        if status and item["status"] != status:
            continue
        result.append(item)
    return result


def get_stats(items):
    return {
        "total": len(items),
        "lost": len([i for i in items if i["type"] == "lost"]),
        "found": len([i for i in items if i["type"] == "found"]),
        "recovered": len([i for i in items if i["status"] == "recovered"]),
        "open": len([i for i in items if i["status"] == "open"]),
    }


def read_item_form():
    """Reads the report/edit form and returns (data, error)."""
    data = {
        "type": request.form.get("type", ""),
        "title": request.form.get("title", "").strip(),
        "description": request.form.get("description", "").strip(),
        "category": request.form.get("category", ""),
        "location": request.form.get("location", "").strip(),
        "date": request.form.get("date", ""),
        "contact_phone": request.form.get("contact_phone", "").strip(),
    }
    if data["type"] not in ("lost", "found"):
        return data, "Please select Lost or Found."
    if not data["title"] or not data["location"] or not data["date"]:
        return data, "Title, location and date are required."
    if data["category"] not in config.CATEGORIES:
        return data, "Please select a valid category."
    if data["date"] > datetime.now().strftime("%Y-%m-%d"):
        return data, "Date cannot be in the future."
    return data, None


# make some values available in every template
@app.context_processor
def inject_globals():
    return {"categories": config.CATEGORIES, "current_year": datetime.now().year}


# ---------------- home ----------------

@app.route("/")
def index():
    items = aws_helper.get_all_items()
    stats = get_stats(items)
    recent = [i for i in items if i["status"] == "open"][:6]
    return render_template("index.html", recent=add_image_urls(recent), stats=stats)


# ---------------- authentication ----------------

@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        name = request.form.get("name", "").strip()
        email = request.form.get("email", "").strip().lower()
        roll_no = request.form.get("roll_no", "").strip()
        phone = request.form.get("phone", "").strip()
        password = request.form.get("password", "")
        confirm = request.form.get("confirm_password", "")

        if not name or not email or not password:
            flash("Name, email and password are required.", "danger")
        elif len(password) < 6:
            flash("Password must be at least 6 characters.", "danger")
        elif password != confirm:
            flash("Passwords do not match.", "danger")
        elif aws_helper.get_user(email):
            flash("An account with this email already exists.", "danger")
        else:
            role = "admin" if email == config.ADMIN_EMAIL else "user"
            aws_helper.create_user({
                "email": email,
                "name": name,
                "roll_no": roll_no,
                "phone": phone,
                "password_hash": generate_password_hash(password),
                "role": role,
                "created_at": now(),
            })
            flash("Registration successful! Please login.", "success")
            return redirect(url_for("login"))
        return render_template("register.html", form=request.form)

    return render_template("register.html", form={})


@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        user = aws_helper.get_user(email)

        if user and check_password_hash(user["password_hash"], password):
            session["email"] = user["email"]
            session["name"] = user["name"]
            session["role"] = user["role"]
            flash(f"Welcome back, {user['name']}!", "success")
            next_page = request.args.get("next")
            if next_page and next_page.startswith("/"):
                return redirect(next_page)
            return redirect(url_for("dashboard"))

        flash("Invalid email or password.", "danger")
    return render_template("login.html")


@app.route("/logout")
def logout():
    session.clear()
    flash("You have been logged out.", "info")
    return redirect(url_for("index"))


# ---------------- items ----------------

@app.route("/items")
def browse_items():
    keyword = request.args.get("q", "")
    category = request.args.get("category", "")
    item_type = request.args.get("type", "")
    status = request.args.get("status", "")

    items = aws_helper.get_all_items()
    items = search_items(items, keyword, category, item_type, status)
    return render_template(
        "items.html",
        items=add_image_urls(items),
        q=keyword, category=category, item_type=item_type, status=status,
    )


@app.route("/report", methods=["GET", "POST"])
@login_required
def report_item():
    if request.method == "POST":
        data, error = read_item_form()

        image = request.files.get("image")
        if not error and image and image.filename and not allowed_file(image.filename):
            error = "Only image files (png, jpg, jpeg, gif, webp) are allowed."

        if error:
            flash(error, "danger")
            return render_template("report.html", form=data, edit=False)

        image_key = ""
        if image and image.filename:
            image_key = aws_helper.upload_image(image)

        item = data
        item.update({
            "item_id": uuid.uuid4().hex[:12],
            "image_key": image_key,
            "status": "open",
            "posted_by": session["email"],
            "posted_by_name": session["name"],
            "created_at": now(),
        })
        aws_helper.add_item(item)
        flash("Your report has been posted!", "success")
        return redirect(url_for("item_detail", item_id=item["item_id"]))

    default_type = request.args.get("type", "lost")
    return render_template("report.html", form={"type": default_type}, edit=False)


@app.route("/items/<item_id>")
def item_detail(item_id):
    item = aws_helper.get_item(item_id)
    if not item:
        return render_template("404.html"), 404

    item["image_url"] = aws_helper.get_image_url(item.get("image_key"))

    messages = []
    if session.get("email"):
        all_messages = aws_helper.get_messages_for_item(item_id)
        if can_edit(item):
            messages = all_messages  # owner / admin sees every message
        else:
            messages = [m for m in all_messages if m["sender_email"] == session["email"]]

    return render_template("item_detail.html", item=item, messages=messages, can_edit=can_edit(item))


@app.route("/items/<item_id>/edit", methods=["GET", "POST"])
@login_required
def edit_item(item_id):
    item = aws_helper.get_item(item_id)
    if not item:
        return render_template("404.html"), 404
    if not can_edit(item):
        flash("You can only edit your own reports.", "danger")
        return redirect(url_for("item_detail", item_id=item_id))

    if request.method == "POST":
        data, error = read_item_form()
        image = request.files.get("image")
        if not error and image and image.filename and not allowed_file(image.filename):
            error = "Only image files (png, jpg, jpeg, gif, webp) are allowed."
        if error:
            flash(error, "danger")
            data["item_id"] = item_id
            return render_template("report.html", form=data, edit=True)

        if image and image.filename:
            aws_helper.delete_image(item.get("image_key"))   # remove old image from S3
            data["image_key"] = aws_helper.upload_image(image)

        aws_helper.update_item(item_id, data)
        flash("Report updated.", "success")
        return redirect(url_for("item_detail", item_id=item_id))

    return render_template("report.html", form=item, edit=True)


@app.route("/items/<item_id>/status", methods=["POST"])
@login_required
def change_status(item_id):
    item = aws_helper.get_item(item_id)
    if not item or not can_edit(item):
        flash("Not allowed.", "danger")
        return redirect(url_for("index"))

    if item["status"] == "open":
        aws_helper.update_item(item_id, {"status": "recovered", "recovered_at": now()})
        flash("Great! Item marked as recovered.", "success")
    else:
        aws_helper.update_item(item_id, {"status": "open"})
        flash("Item marked as open again.", "info")
    return redirect(request.referrer or url_for("item_detail", item_id=item_id))


@app.route("/items/<item_id>/delete", methods=["POST"])
@login_required
def delete_item(item_id):
    item = aws_helper.get_item(item_id)
    if not item or not can_edit(item):
        flash("Not allowed.", "danger")
        return redirect(url_for("index"))

    aws_helper.delete_image(item.get("image_key"))
    aws_helper.delete_messages_for_item(item_id)
    aws_helper.delete_item(item_id)
    flash("Report deleted.", "info")

    if session.get("role") == "admin" and item["posted_by"] != session["email"]:
        return redirect(url_for("admin_panel"))
    return redirect(url_for("dashboard"))


@app.route("/items/<item_id>/message", methods=["POST"])
@login_required
def send_message(item_id):
    item = aws_helper.get_item(item_id)
    if not item:
        return render_template("404.html"), 404

    text = request.form.get("text", "").strip()
    if not text:
        flash("Message cannot be empty.", "danger")
    else:
        aws_helper.add_message({
            "item_id": item_id,
            # time first so that messages come sorted by time from DynamoDB
            "message_id": datetime.now().strftime("%Y%m%d%H%M%S") + "-" + uuid.uuid4().hex[:6],
            "sender_email": session["email"],
            "sender_name": session["name"],
            "text": text,
            "created_at": now(),
        })
        flash("Message sent to the person who posted this item.", "success")
    return redirect(url_for("item_detail", item_id=item_id))


# ---------------- user dashboard ----------------

@app.route("/dashboard")
@login_required
def dashboard():
    my_items = aws_helper.get_items_by_user(session["email"])
    for item in my_items:
        item["message_count"] = len(aws_helper.get_messages_for_item(item["item_id"]))
    user = aws_helper.get_user(session["email"])
    return render_template("dashboard.html", items=add_image_urls(my_items), stats=get_stats(my_items), user=user)


# ---------------- admin ----------------

@app.route("/admin")
@login_required
@admin_required
def admin_panel():
    items = aws_helper.get_all_items()
    users = aws_helper.get_all_users()
    users.sort(key=lambda u: u.get("created_at", ""), reverse=True)

    category_counts = {}
    for item in items:
        category_counts[item["category"]] = category_counts.get(item["category"], 0) + 1

    return render_template(
        "admin.html",
        items=items, users=users, stats=get_stats(items),
        category_counts=category_counts,
    )


@app.route("/admin/users/<email>/delete", methods=["POST"])
@login_required
@admin_required
def admin_delete_user(email):
    if email == session["email"]:
        flash("You cannot delete your own admin account.", "danger")
        return redirect(url_for("admin_panel"))

    # delete all reports of this user also
    for item in aws_helper.get_items_by_user(email):
        aws_helper.delete_image(item.get("image_key"))
        aws_helper.delete_messages_for_item(item["item_id"])
        aws_helper.delete_item(item["item_id"])
    aws_helper.delete_user(email)
    flash(f"User {email} and their reports were removed.", "info")
    return redirect(url_for("admin_panel"))


# ---------------- REST API (JSON) ----------------
# Example: /api/items?type=lost&category=Electronics&q=phone

def item_to_json(item):
    return {
        "item_id": item["item_id"],
        "type": item["type"],
        "title": item["title"],
        "description": item["description"],
        "category": item["category"],
        "location": item["location"],
        "date": item["date"],
        "status": item["status"],
        "posted_by_name": item["posted_by_name"],
        "created_at": item["created_at"],
        "image_url": aws_helper.get_image_url(item.get("image_key")),
    }


@app.route("/api/items")
def api_items():
    items = search_items(
        aws_helper.get_all_items(),
        request.args.get("q", ""),
        request.args.get("category", ""),
        request.args.get("type", ""),
        request.args.get("status", ""),
    )
    return jsonify({"count": len(items), "items": [item_to_json(i) for i in items]})


@app.route("/api/items/<item_id>")
def api_item(item_id):
    item = aws_helper.get_item(item_id)
    if not item:
        return jsonify({"error": "Item not found"}), 404
    return jsonify(item_to_json(item))


@app.route("/api/stats")
def api_stats():
    return jsonify(get_stats(aws_helper.get_all_items()))


@app.route("/health")
def health():
    # used to check if the server is running
    return jsonify({"status": "ok", "time": now()})


# ---------------- errors ----------------

@app.errorhandler(404)
def not_found(e):
    return render_template("404.html"), 404


@app.errorhandler(413)
def too_large(e):
    flash(f"Image is too big. Maximum size is {config.MAX_IMAGE_SIZE_MB} MB.", "danger")
    return redirect(request.referrer or url_for("index"))


if __name__ == "__main__":
    app.run(debug=True)
