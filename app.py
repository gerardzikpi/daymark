import hmac
import os
import secrets
from datetime import datetime, timezone
from functools import wraps

import click
from flask import (
    Flask,
    abort,
    flash,
    g,
    redirect,
    render_template,
    request,
    session,
    url_for,
)
from flask_sqlalchemy import SQLAlchemy
from werkzeug.security import check_password_hash, generate_password_hash


db = SQLAlchemy()


def load_or_create_secret_key(instance_path):
    key_path = os.path.join(instance_path, ".secret_key")
    try:
        with open(key_path, "r", encoding="utf-8") as key_file:
            secret_key = key_file.read().strip()
            if secret_key:
                return secret_key
            raise RuntimeError(f"Secret key file is empty: {key_path}")
    except FileNotFoundError:
        secret_key = secrets.token_hex(32)
        try:
            with open(key_path, "x", encoding="utf-8") as key_file:
                key_file.write(secret_key)
            return secret_key
        except FileExistsError:
            with open(key_path, "r", encoding="utf-8") as key_file:
                secret_key = key_file.read().strip()
                if secret_key:
                    return secret_key
                raise RuntimeError(f"Secret key file is empty: {key_path}")


class User(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    email = db.Column(db.String(254), unique=True, nullable=False, index=True)
    password_hash = db.Column(db.String(256), nullable=False)
    lists = db.relationship(
        "TodoList", back_populates="owner", cascade="all, delete-orphan"
    )

    def set_password(self, password):
        self.password_hash = generate_password_hash(password)

    def check_password(self, password):
        return check_password_hash(self.password_hash, password)


class TodoList(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(120), nullable=False)
    owner_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=False, index=True)
    created_at = db.Column(
        db.DateTime, nullable=False, default=lambda: datetime.now(timezone.utc)
    )
    owner = db.relationship("User", back_populates="lists")
    items = db.relationship(
        "TodoItem",
        back_populates="todo_list",
        cascade="all, delete-orphan",
        order_by=lambda: (TodoItem.is_done, TodoItem.created_at, TodoItem.id),
    )

    @property
    def open_count(self):
        return sum(not item.is_done for item in self.items)


class TodoItem(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    text = db.Column(db.String(500), nullable=False)
    is_done = db.Column(db.Boolean, nullable=False, default=False)
    list_id = db.Column(db.Integer, db.ForeignKey("todo_list.id"), nullable=False, index=True)
    created_at = db.Column(
        db.DateTime, nullable=False, default=lambda: datetime.now(timezone.utc)
    )
    todo_list = db.relationship("TodoList", back_populates="items")


def create_app(test_config=None):
    app = Flask(__name__, instance_relative_config=True)
    os.makedirs(app.instance_path, exist_ok=True)
    configured_secret = os.environ.get("SECRET_KEY") or (test_config or {}).get(
        "SECRET_KEY"
    )
    app.config.from_mapping(
        SECRET_KEY=configured_secret or load_or_create_secret_key(app.instance_path),
        SQLALCHEMY_DATABASE_URI=os.environ.get(
            "DATABASE_URL", "sqlite:///minitodo.sqlite3"
        ),
        SQLALCHEMY_TRACK_MODIFICATIONS=False,
        SESSION_COOKIE_HTTPONLY=True,
        SESSION_COOKIE_SAMESITE="Lax",
        PERMANENT_SESSION_LIFETIME=60 * 60 * 24 * 30,
    )
    if test_config:
        app.config.update(test_config)

    db.init_app(app)

    @app.before_request
    def protect_forms():
        if request.method == "POST":
            submitted = request.form.get("csrf_token", "")
            expected = session.get("_csrf_token", "")
            if not expected or not hmac.compare_digest(submitted, expected):
                abort(400, description="Your form has expired. Refresh the page and try again.")

    @app.context_processor
    def inject_template_values():
        if "_csrf_token" not in session:
            session["_csrf_token"] = secrets.token_urlsafe(32)
        return {"csrf_token": session["_csrf_token"], "current_user": g.get("user")}

    @app.before_request
    def load_user():
        user_id = session.get("user_id")
        g.user = db.session.get(User, user_id) if user_id else None
        if user_id and g.user is None:
            session.clear()

    def login_required(view):
        @wraps(view)
        def wrapped(*args, **kwargs):
            if g.user is None:
                flash("Please log in to view your lists.", "info")
                return redirect(url_for("login", next=request.path))
            return view(*args, **kwargs)

        return wrapped

    def owned_list(list_id):
        todo_list = db.session.scalar(
            db.select(TodoList).where(
                TodoList.id == list_id, TodoList.owner_id == g.user.id
            )
        )
        if todo_list is None:
            abort(404)
        return todo_list

    def owned_item(item_id):
        item = db.session.scalar(
            db.select(TodoItem)
            .join(TodoList)
            .where(TodoItem.id == item_id, TodoList.owner_id == g.user.id)
        )
        if item is None:
            abort(404)
        return item

    @app.get("/")
    def index():
        if g.user is None:
            return redirect(url_for("login"))
        lists = db.session.scalars(
            db.select(TodoList)
            .where(TodoList.owner_id == g.user.id)
            .order_by(TodoList.created_at.desc(), TodoList.id.desc())
        ).all()
        return render_template("index.html", lists=lists)

    @app.route("/signup", methods=["GET", "POST"])
    def signup():
        if g.user is not None:
            return redirect(url_for("index"))
        if request.method == "POST":
            email = request.form.get("email", "").strip().lower()
            password = request.form.get("password", "")
            if not email or not password:
                flash("Enter both your email and password.", "error")
            elif len(email) > 254 or "@" not in email:
                flash("Enter a valid email address.", "error")
            elif len(password) < 8:
                flash("Password must be at least 8 characters.", "error")
            elif db.session.scalar(db.select(User.id).where(User.email == email)):
                flash("An account with that email already exists.", "error")
            else:
                user = User(email=email)
                user.set_password(password)
                db.session.add(user)
                db.session.commit()
                session.clear()
                session["user_id"] = user.id
                session.permanent = True
                flash("Your account is ready. Create your first list.", "success")
                return redirect(url_for("index"))
        return render_template("auth.html", mode="signup")

    @app.route("/login", methods=["GET", "POST"])
    def login():
        if g.user is not None:
            return redirect(url_for("index"))
        if request.method == "POST":
            email = request.form.get("email", "").strip().lower()
            password = request.form.get("password", "")
            user = db.session.scalar(db.select(User).where(User.email == email))
            if not email or not password:
                flash("Enter both your email and password.", "error")
            elif user is None or not user.check_password(password):
                flash("Email or password is incorrect.", "error")
            else:
                session.clear()
                session["user_id"] = user.id
                session.permanent = True
                flash("Welcome back.", "success")
                destination = request.args.get("next")
                if destination and destination.startswith("/") and not destination.startswith("//"):
                    return redirect(destination)
                return redirect(url_for("index"))
        return render_template("auth.html", mode="login")

    @app.post("/logout")
    @login_required
    def logout():
        session.clear()
        flash("You have been logged out.", "info")
        return redirect(url_for("login"))

    @app.post("/lists")
    @login_required
    def create_list():
        name = request.form.get("name", "").strip()
        if not name:
            flash("Give your list a name.", "error")
            return redirect(url_for("index"))
        if len(name) > 120:
            flash("List names must be 120 characters or fewer.", "error")
            return redirect(url_for("index"))
        todo_list = TodoList(name=name, owner_id=g.user.id)
        db.session.add(todo_list)
        db.session.commit()
        flash("List created.", "success")
        return redirect(url_for("list_detail", list_id=todo_list.id))

    @app.get("/lists/<int:list_id>")
    @login_required
    def list_detail(list_id):
        todo_list = owned_list(list_id)
        return render_template("list_detail.html", todo_list=todo_list)

    @app.post("/lists/<int:list_id>/rename")
    @login_required
    def rename_list(list_id):
        todo_list = owned_list(list_id)
        name = request.form.get("name", "").strip()
        if not name:
            flash("List name cannot be empty.", "error")
        elif len(name) > 120:
            flash("List names must be 120 characters or fewer.", "error")
        else:
            todo_list.name = name
            db.session.commit()
            flash("List renamed.", "success")
        return redirect(url_for("list_detail", list_id=list_id))

    @app.post("/lists/<int:list_id>/delete")
    @login_required
    def delete_list(list_id):
        todo_list = owned_list(list_id)
        db.session.delete(todo_list)
        db.session.commit()
        flash("List and its items deleted.", "success")
        return redirect(url_for("index"))

    @app.post("/lists/<int:list_id>/items")
    @login_required
    def create_item(list_id):
        todo_list = owned_list(list_id)
        text = request.form.get("text", "").strip()
        if not text:
            flash("Item text cannot be empty.", "error")
        elif len(text) > 500:
            flash("Items must be 500 characters or fewer.", "error")
        else:
            db.session.add(TodoItem(text=text, todo_list=todo_list))
            db.session.commit()
            flash("Item added.", "success")
        return redirect(url_for("list_detail", list_id=list_id))

    @app.post("/items/<int:item_id>/edit")
    @login_required
    def edit_item(item_id):
        item = owned_item(item_id)
        text = request.form.get("text", "").strip()
        if not text:
            flash("Item text cannot be empty.", "error")
        elif len(text) > 500:
            flash("Items must be 500 characters or fewer.", "error")
        else:
            item.text = text
            db.session.commit()
            flash("Item updated.", "success")
        return redirect(url_for("list_detail", list_id=item.list_id))

    @app.post("/items/<int:item_id>/toggle")
    @login_required
    def toggle_item(item_id):
        item = owned_item(item_id)
        item.is_done = not item.is_done
        db.session.commit()
        return redirect(url_for("list_detail", list_id=item.list_id))

    @app.post("/items/<int:item_id>/delete")
    @login_required
    def delete_item(item_id):
        item = owned_item(item_id)
        list_id = item.list_id
        db.session.delete(item)
        db.session.commit()
        flash("Item deleted.", "success")
        return redirect(url_for("list_detail", list_id=list_id))

    @app.cli.command("init-db")
    def init_db():
        db.create_all()
        click.echo("Database tables created.")

    with app.app_context():
        db.create_all()

    return app


app = create_app()


if __name__ == "__main__":
    from waitress import serve

    serve(app, host="0.0.0.0", port=int(os.environ.get("PORT", "5000")))
