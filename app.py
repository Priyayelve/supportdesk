import csv
import io
import os
import random
import re
import secrets
import time
from datetime import datetime, timedelta

import click
import jwt
from flask import Flask, Response, abort, g, request, send_from_directory
from flask_limiter import Limiter
from flask_limiter.util import get_remote_address
from flask_sqlalchemy import SQLAlchemy
from sqlalchemy import UniqueConstraint, event
from sqlalchemy.engine import Engine
from werkzeug.exceptions import HTTPException
from werkzeug.middleware.proxy_fix import ProxyFix
from werkzeug.security import check_password_hash, generate_password_hash

import service

db = SQLAlchemy()
now = datetime.utcnow
roles = ["Admin", "Technician", "Employee"]
statuses = ["Open", "In Progress", "Resolved"]
priorities = ["Critical", "High", "Medium", "Low"]
categories = ["Networking", "Hardware", "Software", "VPN", "Account Access"]
articles = [
    (
        "Restore a dropped Wi-Fi connection",
        "Check airplane mode and reconnect to the approved network. If other devices work, forget the network and rejoin. Record the location and error if the issue persists.",
    ),
    (
        "External monitor shows no signal",
        "Select the matching input on the display. Reseat the video cable at both ends, then try connecting directly without the dock. Use Detect in display settings.",
    ),
    (
        "An application stops responding",
        "Save other work and reopen the affected app. Check the software center for updates. If the problem returns, include the app version and steps in a ticket.",
    ),
    (
        "Troubleshoot VPN connection failures",
        "Verify internet access with the VPN disconnected. Check the system clock and restart the VPN client. Select the approved gateway and approve only your own sign-in prompt.",
    ),
    (
        "Recover a locked account",
        "Use the organization’s verified self-service recovery portal. Stop repeated attempts and contact IT if recovery fails. Never share a password or verification code.",
    ),
]


@event.listens_for(Engine, "connect")
def foreign_keys(connection, record):
    if connection.__class__.__module__.startswith("sqlite3"):
        connection.execute("PRAGMA foreign_keys=ON")


class Space(db.Model):
    id = db.Column(db.String(64), primary_key=True)
    expires = db.Column(db.DateTime)


def scope():
    return db.Column(
        db.ForeignKey("space.id", ondelete="CASCADE"), nullable=False, index=True
    )


class User(db.Model):
    __table_args__ = (UniqueConstraint("space", "email"),)
    id = db.Column(db.Integer, primary_key=True)
    space = scope()
    name = db.Column(db.String(80), nullable=False)
    email = db.Column(db.String(180), nullable=False)
    role = db.Column(db.String(20), nullable=False)
    password = db.Column(db.Text)
    active = db.Column(db.Boolean, default=True)
    version = db.Column(db.Integer, default=0)


class Ticket(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    space = scope()
    title = db.Column(db.String(140), nullable=False)
    description = db.Column(db.Text, nullable=False)
    category = db.Column(db.String(30), nullable=False)
    priority = db.Column(db.String(20), nullable=False)
    status = db.Column(db.String(20), default="Open")
    owner = db.Column(db.ForeignKey("user.id"), nullable=False)
    assigned = db.Column(db.ForeignKey("user.id"))
    created = db.Column(db.DateTime, default=now)
    responded = db.Column(db.DateTime)
    resolved = db.Column(db.DateTime)


class Entry(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    ticket = db.Column(db.ForeignKey("ticket.id", ondelete="CASCADE"), index=True)
    author = db.Column(db.ForeignKey("user.id"))
    kind = db.Column(db.String(20))
    body = db.Column(db.Text)
    created = db.Column(db.DateTime, default=now)


def serialize(row):
    result = {}
    for column in row.__table__.columns:
        col = column.name
        if col not in ("space", "password", "version"):
            value = getattr(row, col)
            result[col] = (
                value.isoformat() + "Z" if isinstance(value, datetime) else value
            )
    return result


def seed(key, expires=None):
    db.session.add(Space(id=key, expires=expires))
    db.session.flush()
    people = []
    for i, name in enumerate(
        [
            "Alex Morgan",
            "Jordan Lee",
            "Sam Rivera",
            "Maya Chen",
            "Taylor Reed",
            "Riley Brooks",
            "Jamie Park",
            "Avery Ellis",
        ]
    ):
        person = User(
            space=key,
            name=name,
            email=name.split()[0].lower() + "@example.invalid",
            role=roles[0 if not i else 1 if i < 4 else 2],
        )
        db.session.add(person)
        people.append(person)
    db.session.flush()
    rng = random.Random(72)
    titles = [
        "Unable to connect to office Wi-Fi",
        "External monitor not detected",
        "Outlook keeps crashing on startup",
        "VPN connection timing out",
        "Password reset request",
        "Slow network in conference room",
        "Printer offline on second floor",
        "Install design software",
        "Remote desktop unavailable over VPN",
        "Shared drive access needed",
    ]
    for i in reversed(range(128)):
        j = [3, 1, 4, 2, 0][i] if i < 5 else rng.randrange(10)
        created = now() - timedelta(
            minutes=[8, 24, 52, 90, 180][i] if i < 5 else rng.randint(240, 42000)
        )
        status = [0, 1, 2, 0, 1][i] if i < 5 else rng.choices(range(3), [22, 18, 60])[0]
        owner = people[4 + i % 4].id
        tech = people[1 + i % 3].id if status or i % 2 else None
        t = Ticket(
            space=key,
            title=titles[j],
            description=titles[j]
            + ". "
            + [
                "This started after switching networks.",
                "I tried restarting the device twice.",
                "The issue is blocking my afternoon work.",
                "The client disconnects before sign-in.",
                "Please help me regain access.",
            ][j % 5],
            category=categories[j % 5],
            priority=priorities[
                [1, 2, 3, 0, 2][i]
                if i < 5
                else rng.choices(range(4), [8, 23, 44, 25])[0]
            ],
            status=statuses[status],
            owner=owner,
            assigned=tech,
            created=created,
            responded=min(now(), created + timedelta(minutes=rng.randint(5, 115)))
            if status
            else None,
            resolved=min(now(), created + timedelta(minutes=rng.randint(120, 960)))
            if status == 2
            else None,
        )
        db.session.add(t)
        db.session.flush()
        db.session.add(
            Entry(
                ticket=t.id,
                author=owner,
                kind="Activity",
                body="Created ticket",
                created=created,
            )
        )
        if status:
            db.session.add(
                Entry(
                    ticket=t.id,
                    author=tech,
                    kind="Comment",
                    body="I’m investigating this request.",
                    created=t.responded,
                )
            )
            db.session.add(
                Entry(
                    ticket=t.id,
                    author=tech,
                    kind="Activity",
                    body="Status → " + t.status,
                    created=t.resolved or t.responded,
                )
            )
    db.session.commit()


def data(allowed):
    obj = request.get_json()
    if not isinstance(obj, dict) or set(obj) - set(allowed.split()):
        abort(400, "Unexpected fields")
    return obj


def field(obj, name, limit, choices=None):
    value = obj.get(name)
    if (
        not isinstance(value, str)
        or not 0 < len(value.strip()) <= limit
        or re.search(r"[\x00-\x08\x0b\x0c\x0e-\x1f\ud800-\udfff]", value)
    ):
        abort(400, f"Enter a valid {name} (1–{limit} characters)")
    value = value.strip()
    if choices and value not in choices:
        abort(400, "Invalid " + name)
    return value


def account(obj):
    email = field(obj, "email", 180).lower()
    if not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", email):
        abort(400, "Invalid email")
    return {
        "name": field(obj, "name", 80),
        "email": email,
        "role": field(obj, "role", 20, roles),
    }


def password(obj):
    value = field(obj, "password", 128)
    if len(value) < 12:
        abort(400, "Use at least 12 characters")
    return generate_password_hash(value, method="pbkdf2:sha256:1000000")


def create_app(test=None):
    app = Flask(__name__, static_folder=None)
    mode = os.getenv("SUPPORTDESK_ENV", "development")
    portfolio = mode == "portfolio"
    default_url = "sqlite:///portfolio.db" if portfolio else "sqlite:///support.db"
    url = os.getenv("DATABASE_URL", default_url)
    url = re.sub(r"^postgres(ql)?://", "postgresql+psycopg://", url)
    app.config.update(
        SQLALCHEMY_DATABASE_URI=url,
        MAX_CONTENT_LENGTH=32768,
        SECRET_KEY=os.getenv("SECRET_KEY"),
        PRODUCTION=mode == "production",
        PORTFOLIO=portfolio,
        SLA=service.targets(os.getenv("SLA_MINUTES", "{}")),
        LLM_URL=os.getenv("LLM_URL"),
        LLM_KEY=os.getenv("LLM_KEY"),
        LLM_MODEL=os.getenv("LLM_MODEL"),
        RATELIMIT_STORAGE_URI=os.getenv("LIMITER_URI", "memory://"),
    )
    app.config.update(test or {})
    if mode not in ("development", "production", "portfolio"):
        raise RuntimeError("Unknown SUPPORTDESK_ENV")
    if (app.config["PRODUCTION"] or portfolio) and (
        not app.secret_key
        or len(set(app.secret_key)) < 12
        or app.debug
        or app.config["TESTING"]
    ):
        raise RuntimeError(
            "Hosted mode requires a random SECRET_KEY, debug and testing off"
        )
    if portfolio:
        if app.config["SQLALCHEMY_DATABASE_URI"] != "sqlite:///portfolio.db":
            raise RuntimeError(
                "Unset DATABASE_URL for the temporary portfolio database"
            )
        app.config.update(LLM_URL=None, LLM_KEY=None, LLM_MODEL=None)
    if app.config["PRODUCTION"] and not app.config[
        "SQLALCHEMY_DATABASE_URI"
    ].startswith("postgresql+psycopg://"):
        raise RuntimeError("Production requires PostgreSQL")
    if not app.secret_key:
        if not url.startswith("sqlite") and not test:
            raise RuntimeError("Set SECRET_KEY")
        app.secret_key = secrets.token_hex(32)
    if len(app.secret_key) < 32:
        raise RuntimeError("Use a random SECRET_KEY of at least 32 characters")
    if os.getenv("TRUST_ONE_PROXY", "0") not in ("0", "1"):
        raise RuntimeError("TRUST_ONE_PROXY must be 0 or 1")
    if os.getenv("TRUST_ONE_PROXY") == "1":
        app.wsgi_app = ProxyFix(app.wsgi_app, x_for=1)
    db.init_app(app)
    limiter = Limiter(
        get_remote_address, app=app, application_limits=["180 per minute"]
    )
    with app.app_context():
        db.create_all()
        if not portfolio and not db.session.get(Space, "private"):
            db.session.add(Space(id="private"))
            db.session.commit()
        if not db.session.get(Space, "demo"):
            seed("demo")

    @app.get("/healthz")
    @limiter.exempt
    def health():
        try:
            ready = db.session.get(Space, "demo") is not None
        except db.exc.SQLAlchemyError:
            db.session.rollback()
            ready = False
        return ({"status": "ok"}, 200) if ready else ({"status": "unavailable"}, 503)

    @app.errorhandler(HTTPException)
    def error(exc):
        return {"error": exc.description}, exc.code

    @app.errorhandler(db.exc.IntegrityError)
    def conflict(exc):
        db.session.rollback()
        return {"error": "Conflicting records. Check the email or refresh."}, 409

    @app.after_request
    def headers(response):
        response.headers.update(
            {
                "Referrer-Policy": "no-referrer",
                "Cache-Control": "no-store",
                "X-Content-Type-Options": "nosniff",
                "Content-Security-Policy": "default-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; frame-ancestors 'none'",
            }
        )
        return response

    def purge():
        # Cascade entries before removing their authors, including on PostgreSQL.
        cutoff = now()
        expired = db.select(Space.id).where(Space.expires <= cutoff)
        Ticket.query.filter(Ticket.space.in_(expired)).delete(synchronize_session=False)
        Space.query.filter(Space.expires <= cutoff).delete()
        db.session.commit()

    @app.cli.command()
    def cleanup():
        purge()

    @app.cli.command()
    @click.argument("email")
    @click.password_option()
    def bootstrap(email, password):
        if portfolio:
            raise click.ClickException(
                "Private accounts are disabled in portfolio mode"
            )
        values = account({"name": "Administrator", "email": email, "role": "Admin"})
        db.session.add(
            User(space="private", password=hash_password(password), **values)
        )
        db.session.commit()

    def hash_password(value):
        return password({"password": value})

    def users():
        return User.query.filter_by(space=g.space.id)

    def tickets():
        q = Ticket.query.filter_by(space=g.space.id)
        if g.me.role == "Employee":
            return q.filter_by(owner=g.me.id)
        if g.me.role == "Technician":
            return q.filter_by(assigned=g.me.id)
        return q

    def admin():
        if g.me.role != "Admin":
            abort(403)

    def token(user):
        return {
            "token": jwt.encode(
                {
                    "sub": str(user.id),
                    "space": user.space,
                    "ver": user.version,
                    "exp": int(time.time())
                    + (86400 if user.space != "private" else 28800),
                },
                app.secret_key,
                algorithm="HS256",
            )
        }

    @app.before_request
    def authenticate():
        if not request.path.startswith("/api/") or request.endpoint in (
            "sandbox",
            "login",
        ):
            return
        header = request.headers.get("Authorization")
        if header is not None:
            if not header.startswith("Bearer ") or len(header) > 4096:
                abort(401)
            try:
                claims = jwt.decode(
                    header.removeprefix("Bearer "),
                    app.secret_key,
                    algorithms=["HS256"],
                    options={"require": ["exp", "sub", "space", "ver"]},
                )
            except (jwt.InvalidTokenError, ValueError, TypeError, OverflowError):
                abort(401, "Session expired")
            if (
                not isinstance(claims["sub"], str)
                or type(claims["exp"]) != int
                or not re.fullmatch("[1-9][0-9]{0,9}", claims["sub"])
                or int(claims["sub"]) > 2147483647
                or type(claims["ver"]) != int
            ):
                abort(401)
            g.me = db.session.get(User, int(claims["sub"]))
            if (
                not g.me
                or claims.get("space") != g.me.space
                or not g.me.active
                or claims["ver"] != g.me.version
            ):
                abort(401)
            g.space = db.session.get(Space, g.me.space)
            if g.space.expires and g.space.expires <= now():
                purge()
                abort(401, "Sandbox expired")
        else:
            if request.method != "GET" and request.endpoint != "assist":
                abort(403, "Start a sandbox to make changes")
            g.space = db.session.get(Space, "demo")
            g.me = users().filter_by(role="Admin").one()

    @app.post("/api/login")
    @limiter.limit("6 per minute")
    def login():
        if portfolio:
            abort(
                403,
                "Private sign-in is disabled in this portfolio. Start a sandbox to explore roles.",
            )
        obj = data("email password")
        user = User.query.filter_by(
            space="private", active=True, email=field(obj, "email", 180).lower()
        ).first()
        if not user or not check_password_hash(
            user.password, field(obj, "password", 128)
        ):
            abort(401, "Invalid credentials")
        return token(user)

    @app.post("/api/sandbox")
    @limiter.limit("4 per hour")
    def sandbox():
        purge()
        if Space.query.count() >= 102:
            abort(503, "Sandbox capacity reached")
        key = secrets.token_hex(24)
        seed(key, now() + timedelta(hours=24))
        return token(User.query.filter_by(space=key, role="Admin").one())

    @app.post("/api/switch")
    def switch():
        if not g.space.expires:
            abort(403)
        role = field(data("role"), "role", 20, roles)
        return token(
            users().filter_by(role=role, active=True).order_by(User.id).first_or_404()
        )

    @app.get("/api/state")
    def state():
        people = users()
        if g.me.role != "Admin":
            people = people.filter(
                User.id.in_(
                    [g.me.id]
                    + [uid for t in tickets() for uid in (t.owner, t.assigned) if uid]
                )
            )
        recent = Entry.query.filter(
            Entry.ticket.in_(tickets().with_entities(Ticket.id))
        )
        if g.me.role == "Employee":
            recent = recent.filter(Entry.kind != "Note")
        activity = [
            serialize(e)
            for e in recent.order_by(Entry.created.desc(), Entry.id.desc()).limit(10)
        ]
        return {
            "portfolio": portfolio,
            "activity": activity,
            "llm": g.space.id == "private"
            and g.me.role == "Admin"
            and all(app.config[k] for k in ("LLM_KEY", "LLM_URL", "LLM_MODEL")),
            "targets": app.config["SLA"],
            "me": serialize(g.me),
            "mode": "sandbox" if g.space.expires else g.space.id,
            "expires": serialize(g.space)["expires"],
            "users": [
                serialize(u)
                if g.me.role == "Admin" or u.id == g.me.id
                else {"name": u.name, "id": u.id}
                for u in people
            ],
            "categories": categories,
            "statuses": statuses,
            "priorities": priorities,
            "articles": [
                {"category": c, "title": a, "body": b}
                for c, (a, b) in zip(categories, articles)
            ],
        }

    @app.post("/api/users")
    @limiter.limit("15 per minute")
    def add_user():
        admin()
        if users().count() >= 100:
            abort(409, "User limit reached")
        obj = data("name email role password")
        user = User(
            space=g.space.id,
            **account(obj),
            password=None if g.space.expires else password(obj),
        )
        db.session.add(user)
        db.session.commit()
        return serialize(user), 201

    @app.patch("/api/users/<int:uid>")
    def edit_user(uid):
        admin()
        if uid > 2147483647:
            abort(404)
        user = users().filter_by(id=uid).first_or_404()
        obj = data("active role")
        role = field(obj, "role", 20, roles) if "role" in obj else user.role
        active = obj.get("active", user.active)
        if uid == g.me.id or type(active) != bool:
            abort(400, "Cannot change own access or invalid active flag")
        if user.active and (not active or role != user.role):
            if tickets().filter_by(assigned=uid).count():
                abort(409, "Reassign tickets first")
            if (
                g.space.expires
                and users().filter_by(role=user.role, active=True).count() == 1
            ):
                abort(409, "Keep one active account per sandbox role")
        user.active, user.role = active, role
        user.version += 1
        db.session.commit()
        return serialize(user)

    @app.post("/api/assist")
    @limiter.limit("25 per minute")
    def assist():
        obj = data("title description id refine")
        title = field(obj, "title", 140)
        description = field(obj, "description", 4000)
        tid = obj.get("id")
        if tid is not None:
            if type(tid) != int or not 0 < tid <= 2147483647:
                abort(400)
            tickets().filter_by(id=tid).first_or_404()
        if type(obj.get("refine", False)) != bool:
            abort(400)
        ranked, priority = service.classify(title + " " + description)
        category = ranked[0] if ranked else "Software"
        source = "Local rules"
        if obj.get("refine"):
            if g.space.id != "private" or g.me.role != "Admin":
                abort(403)
            try:
                if not all(app.config[k] for k in ("LLM_KEY", "LLM_MODEL", "LLM_URL")):
                    raise ValueError
                category, priority = service.refine(app.config, ranked, priority)
                source = "LLM classification · local guidance"
            except (
                ValueError,
                KeyError,
                TypeError,
                IndexError,
                OSError,
                AttributeError,
                RecursionError,
            ):
                source = "Local rules · LLM unavailable"
        result = {
            "source": source,
            "category": category,
            "priority": priority,
            "topics": list(dict.fromkeys([category] + ranked))[:3],
            "uncertain": not ranked,
            "duplicates": service.duplicates(title, description, tickets(), tid),
        }
        if g.me.role == "Admin":
            load = {u.id: 0 for u in users().filter_by(role="Technician", active=True)}
            for row in tickets().filter(Ticket.resolved.is_(None)):
                if row.assigned in load:
                    load[row.assigned] += 1
            if load:
                chosen = min(load, key=lambda uid: (load[uid], uid))
                result.update(assigned=chosen, workload=load[chosen])
        return result

    def ticket_json(t):
        return {**serialize(t), "sla": service.deadlines(t, app.config["SLA"], now())}

    @app.get("/api/tickets")
    def listing():
        return [ticket_json(t) for t in tickets().order_by(Ticket.created.desc())]

    def log(t, body, kind="Activity"):
        db.session.add(Entry(ticket=t.id, author=g.me.id, body=body, kind=kind))

    def technician(value):
        if value is None:
            return None
        if type(value) != int or not 0 < value < 2147483648:
            abort(400)
        return (
            users()
            .filter_by(id=value, role="Technician", active=True)
            .first_or_404()
            .id
        )

    fields = {
        "title": (140,),
        "description": (4000,),
        "category": (30, categories),
        "priority": (20, priorities),
    }

    @app.post("/api/tickets")
    def create():
        if g.me.role == "Technician":
            abort(403)
        if Ticket.query.filter_by(space=g.space.id).count() >= 2000:
            abort(409, "Ticket limit reached")
        obj = data(" ".join(fields) + (" assigned" if g.me.role == "Admin" else ""))
        if obj.get("category") == "Auto":
            ranked, _ = service.classify(
                field(obj, "title", 140) + " " + field(obj, "description", 4000)
            )
            obj["category"] = ranked[0] if ranked else "Software"
        t = Ticket(
            space=g.space.id,
            owner=g.me.id,
            assigned=technician(obj.get("assigned")),
            **{k: field(obj, k, *args) for k, args in fields.items()},
        )
        db.session.add(t)
        db.session.flush()
        log(t, "Created ticket")
        if t.assigned:
            log(t, "Assigned to " + db.session.get(User, t.assigned).name)
        db.session.commit()
        return ticket_json(t), 201

    @app.route("/api/tickets/<int:tid>", methods=["GET", "DELETE", "PATCH", "POST"])
    def detail(tid):
        if tid > 2147483647:
            abort(404)
        t = tickets().filter_by(id=tid).first_or_404()
        entries = Entry.query.filter_by(ticket=tid)
        if request.method in ("GET", "HEAD"):
            if g.me.role == "Employee":
                entries = entries.filter(Entry.kind != "Note")
            return {
                "ticket": ticket_json(t),
                "history": [
                    serialize(e)
                    for e in entries.order_by(Entry.created.desc(), Entry.id.desc())
                ],
            }
        if request.method == "DELETE":
            admin()
            db.session.delete(t)
            db.session.commit()
            return "", 204
        if entries.count() >= 500:
            abort(409, "History limit reached")
        if request.method == "POST":
            obj = data("kind body")
            kind = field(obj, "kind", 20, ["Comment", "Note"])
            if kind == "Note" and g.me.role == "Employee":
                abort(403)
            log(t, field(obj, "body", 2000), kind)
            if (
                kind == "Comment"
                and g.me.role != "Employee"
                and g.me.id != t.owner
                and not t.responded
            ):
                t.responded = now()
        else:
            if g.me.role == "Employee":
                abort(403)
            allowed = (
                dict(fields, status=(20, statuses))
                if g.me.role == "Admin"
                else {"status": (20, statuses)}
            )
            obj = data(
                " ".join(allowed) + (" assigned" if g.me.role == "Admin" else "")
            )
            for k in obj:
                old = getattr(t, k)
                value = (
                    technician(obj[k])
                    if k == "assigned"
                    else field(obj, k, *allowed[k])
                )
                if old == value:
                    continue
                setattr(t, k, value)
                if k == "status":
                    t.resolved = now() if value == "Resolved" else None
                if k == "assigned":

                    def label(uid):
                        return db.session.get(User, uid).name if uid else "Unassigned"

                    old, value = label(old), label(value)
                log(
                    t,
                    "Updated " + k
                    if k in ("title", "description")
                    else f"{k.title()}: {old} → {value}",
                )
        db.session.commit()
        return ticket_json(t)

    @app.get("/api/export")
    def export():
        if g.me.role == "Employee":
            abort(403)
        out = io.StringIO()
        writer = csv.writer(out)
        cols = [
            "id",
            "title",
            "category",
            "priority",
            "status",
            "owner",
            "assigned",
            "created",
            "responded",
            "resolved",
        ]
        writer.writerow(cols + ["response_sla", "resolution_sla"])
        for t in tickets():
            row = serialize(t)
            if t.title.startswith(tuple("=+-@")):
                row["title"] = "'" + t.title
            writer.writerow(
                [row[c] for c in cols]
                + [
                    item["status"]
                    for item in service.deadlines(t, app.config["SLA"], now()).values()
                ]
            )
        return Response(
            out.getvalue(),
            mimetype="text/csv",
            headers={"Content-Disposition": "attachment; filename=tickets.csv"},
        )

    @app.route("/")
    @app.route("/assets/<path:file>")
    def frontend(file=None):
        return send_from_directory("dist", "assets/" + file if file else "index.html")

    return app
