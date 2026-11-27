"""Rakesh Yadav - Freelance Software Engineer | AI & Automation (Flask + SQLite)."""
import hashlib
import json
import os
import re
import secrets
import smtplib
import sqlite3
import time
import urllib.parse
import urllib.request
from datetime import datetime, timedelta
from email.message import EmailMessage
from functools import wraps

from flask import (Flask, abort, flash, g, redirect, render_template, request,
                   send_from_directory, session, url_for)
from werkzeug.security import check_password_hash, generate_password_hash
from werkzeug.utils import secure_filename

BASE = os.path.abspath(os.path.dirname(__file__))


def load_env(path=os.path.join(BASE, ".env")):
    if os.path.exists(path):
        with open(path, encoding="utf-8") as fh:
            for line in fh:
                line = line.strip()
                if line and not line.startswith("#") and "=" in line:
                    k, v = line.split("=", 1)
                    os.environ.setdefault(k.strip(), v.strip().strip('"').strip("'"))


load_env()

# On Render, set DATA_ROOT to the persistent disk mount path (e.g. /var/data).
# Locally it falls back to the project folder, so nothing changes for development.
DATA_ROOT = os.getenv("DATA_ROOT") or BASE
try:
    os.makedirs(DATA_ROOT, exist_ok=True)
    if not os.access(DATA_ROOT, os.W_OK):
        raise PermissionError(DATA_ROOT)
except OSError:
    # Disk not attached / not writable: don't crash, but warn loudly (data is NOT persistent here).
    print(f"[WARNING] DATA_ROOT '{DATA_ROOT}' is not writable. Falling back to project folder; "
          "data will be lost on redeploy. Attach a Render Disk at that path to persist data.")
    DATA_ROOT = BASE
DATA_DIR = os.path.join(DATA_ROOT, "data")
UPLOAD_DIR = os.path.join(DATA_ROOT, "uploads")
VAULT_DIR = os.path.join(DATA_ROOT, "vault")      # private admin files, never served statically
DB_PATH = os.path.join(DATA_DIR, "app.db")
os.makedirs(DATA_DIR, exist_ok=True)
os.makedirs(UPLOAD_DIR, exist_ok=True)
os.makedirs(VAULT_DIR, exist_ok=True)


def get_secret_key():
    key = os.getenv("SECRET_KEY")
    if key and key != "change-this-to-a-long-random-string":
        return key
    path = os.path.join(DATA_DIR, "secret.key")
    if not os.path.exists(path):
        with open(path, "w") as fh:
            fh.write(secrets.token_hex(32))
    with open(path) as fh:
        return fh.read().strip()


app = Flask(__name__)
# Render terminates HTTPS at its proxy: trust X-Forwarded-* so url_for(_external=True)
# (password-reset links, OAuth callbacks) produce https:// URLs with the right host.
from werkzeug.middleware.proxy_fix import ProxyFix
app.wsgi_app = ProxyFix(app.wsgi_app, x_for=1, x_proto=1, x_host=1)
app.config.update(
    SECRET_KEY=get_secret_key(),
    MAX_CONTENT_LENGTH=25 * 1024 * 1024,
    SESSION_COOKIE_HTTPONLY=True,
    SESSION_COOKIE_SAMESITE="Lax",
    SESSION_COOKIE_SECURE=bool(os.getenv("RENDER")),   # Render sets RENDER=true; keeps local http working
    PERMANENT_SESSION_LIFETIME=timedelta(days=30),
)

ALLOWED_EXT = {"pdf", "doc", "docx", "xls", "xlsx", "csv", "ppt", "pptx", "txt", "md",
               "png", "jpg", "jpeg", "gif", "webp", "zip", "json", "py", "ipynb"}
VAULT_EXT = {"pdf", "png", "jpg", "jpeg", "gif", "webp", "doc", "docx", "xls", "xlsx", "csv",
             "ppt", "pptx", "txt", "zip"}
VAULT_PREVIEW = {"pdf", "png", "jpg", "jpeg", "gif", "webp"}   # safe to show inline in the browser
VAULT_CATEGORIES = ["Identity", "Education", "Certificates", "Finance", "Work", "Medical", "Personal", "Other"]
SERVICES = ["AI Chatbot / LLM App", "Business Automation", "Web App Development",
            "API & Integrations", "Data / ML Solution", "Consulting", "Other"]
EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


def site():
    e = os.getenv
    return {
        "owner": e("OWNER_NAME", "Rakesh Yadav"),
        "role": e("OWNER_ROLE", "Software Engineer | Full Stack Web Developer | AI & Automation"),
        "email": e("CONTACT_EMAIL", "ry7955724@gmail.com"),
        "phone": e("CONTACT_PHONE", "+91 9930988307"),
        "email2": e("CONTACT_EMAIL_2", "ry257365@gmail.com"),
        "whatsapp": e("WHATSAPP_NUMBER", "919930988307"),
        "linkedin": e("LINKEDIN_URL", "https://www.linkedin.com/in/rakesh-yadav-646363329"),
        "github": e("GITHUB_URL", "https://github.com/rakesh-yadav-12"),
        "instagram": e("INSTAGRAM_URL", ""),
        "twitter": e("TWITTER_URL", ""),
        "youtube": e("YOUTUBE_URL", ""),
        "facebook": e("FACEBOOK_URL", ""),
        "location": e("OWNER_LOCATION", "Borivali East, Mumbai – 400066, Maharashtra, India"),
    }


# ----------------------------------------------------------------- database
def db():
    if "db" not in g:
        g.db = sqlite3.connect(DB_PATH)
        g.db.row_factory = sqlite3.Row
    return g.db


@app.teardown_appcontext
def close_db(_exc):
    conn = g.pop("db", None)
    if conn is not None:
        conn.close()


def now():
    return datetime.now().strftime("%Y-%m-%d %H:%M")


def init_db():
    conn = sqlite3.connect(DB_PATH)
    conn.executescript("""
    CREATE TABLE IF NOT EXISTS users(
        id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT NOT NULL,
        email TEXT NOT NULL UNIQUE, phone TEXT DEFAULT '',
        password_hash TEXT NOT NULL, is_admin INTEGER DEFAULT 0, created_at TEXT);
    CREATE TABLE IF NOT EXISTS documents(
        id INTEGER PRIMARY KEY AUTOINCREMENT, title TEXT NOT NULL,
        category TEXT DEFAULT 'General', description TEXT DEFAULT '',
        filename TEXT, original_name TEXT, link TEXT, created_at TEXT);
    CREATE TABLE IF NOT EXISTS enquiries(
        id INTEGER PRIMARY KEY AUTOINCREMENT, user_id INTEGER, name TEXT, email TEXT,
        phone TEXT, service TEXT, budget TEXT, message TEXT,
        google_status TEXT DEFAULT 'pending', created_at TEXT);
    CREATE TABLE IF NOT EXISTS password_resets(
        id INTEGER PRIMARY KEY AUTOINCREMENT, user_id INTEGER, token_hash TEXT,
        expires REAL, used INTEGER DEFAULT 0);
    CREATE TABLE IF NOT EXISTS login_attempts(ident TEXT, ts REAL);
    CREATE TABLE IF NOT EXISTS vault_files(
        id INTEGER PRIMARY KEY AUTOINCREMENT, user_id INTEGER NOT NULL, title TEXT NOT NULL,
        category TEXT DEFAULT 'Other', filename TEXT NOT NULL, original_name TEXT,
        ext TEXT DEFAULT '', size INTEGER DEFAULT 0, created_at TEXT);
    """)
    if not conn.execute("SELECT 1 FROM users WHERE is_admin=1").fetchone():
        email = os.getenv("ADMIN_EMAIL", "admin@example.com").lower()
        pwd = os.getenv("ADMIN_PASSWORD", "ChangeMe@123")
        conn.execute(
            "INSERT OR IGNORE INTO users(name,email,password_hash,is_admin,created_at) VALUES(?,?,?,1,?)",
            (os.getenv("ADMIN_NAME", "Rakesh Yadav"), email, generate_password_hash(pwd), now()))
        conn.commit()
        print(f"[setup] Admin created -> {email}")
    conn.commit()
    conn.close()


init_db()


# ------------------------------------------------------------ auth helpers
@app.before_request
def load_user():
    g.user = None
    uid = session.get("uid")
    if uid:
        g.user = db().execute("SELECT * FROM users WHERE id=?", (uid,)).fetchone()
        if g.user is None:
            session.clear()
    if request.method == "POST":
        token = request.form.get("csrf", "")
        if not token or token != session.get("csrf"):
            abort(400, "Session expired. Please reload the page and try again.")


def csrf_token():
    if "csrf" not in session:
        session["csrf"] = secrets.token_hex(16)
    return session["csrf"]


@app.context_processor
def inject():
    return {"csrf_token": csrf_token, "site": site(), "services": SERVICES,
            "now_year": datetime.now().strftime("%B %Y"), "year": datetime.now().year}


@app.after_request
def security_headers(resp):
    resp.headers.setdefault("X-Content-Type-Options", "nosniff")
    resp.headers.setdefault("X-Frame-Options", "SAMEORIGIN")
    resp.headers.setdefault("Referrer-Policy", "same-origin")
    return resp


def login_required(fn):
    @wraps(fn)
    def wrapper(*a, **kw):
        if g.user is None:
            return redirect(url_for("login", next=request.path))
        return fn(*a, **kw)
    return wrapper


def admin_required(fn):
    @wraps(fn)
    def wrapper(*a, **kw):
        if g.user is None:
            return redirect(url_for("login", next=request.path))
        if not g.user["is_admin"]:
            abort(403)
        return fn(*a, **kw)
    return wrapper


def safe_next(url):
    return url if url and url.startswith("/") and not url.startswith("//") else url_for("home")


# -------------------------------------------------------------------- auth
MAX_FAILS, LOCK_MIN = 5, 10
OAUTH = {
    "github": {"auth": "https://github.com/login/oauth/authorize",
               "token": "https://github.com/login/oauth/access_token", "scope": "read:user user:email"},
    "google": {"auth": "https://accounts.google.com/o/oauth2/v2/auth",
               "token": "https://oauth2.googleapis.com/token", "scope": "openid email profile"},
}


def enabled_providers():
    return [p for p in OAUTH if os.getenv(p.upper() + "_CLIENT_ID") and os.getenv(p.upper() + "_CLIENT_SECRET")]


def auth_page(mode, **kw):
    return render_template("auth.html", mode=mode, providers=enabled_providers(), form=request.form, **kw)


def client_ip():
    return (request.headers.get("X-Forwarded-For") or request.remote_addr or "").split(",")[0].strip()


def is_locked(email):
    since = time.time() - LOCK_MIN * 60
    q = lambda ident: db().execute("SELECT COUNT(*) FROM login_attempts WHERE ts>? AND ident=?",
                                   (since, ident)).fetchone()[0]
    return q("e:" + email) >= MAX_FAILS or q("i:" + client_ip()) >= MAX_FAILS * 4


def record_fail(email):
    for ident in ("e:" + email, "i:" + client_ip()):
        db().execute("INSERT INTO login_attempts(ident,ts) VALUES(?,?)", (ident, time.time()))
    db().execute("DELETE FROM login_attempts WHERE ts<?", (time.time() - 3600,))
    db().commit()


def start_session(uid, remember):
    session.clear()
    session["uid"] = uid
    session["csrf"] = secrets.token_hex(16)
    session.permanent = bool(remember)


def password_errors(pwd, confirm):
    errs = []
    if len(pwd) < 8:
        errs.append("Password needs at least 8 characters.")
    if pwd != confirm:
        errs.append("Passwords do not match.")
    return errs


def send_email(to, subject, body):
    """Send via SMTP if configured, otherwise print to the server console."""
    host = os.getenv("SMTP_HOST", "").strip()
    if not host:
        print(f"\n[mail - SMTP not configured] To: {to}\nSubject: {subject}\n{body}\n")
        return False
    try:
        msg = EmailMessage()
        msg["From"] = os.getenv("SMTP_FROM") or os.getenv("SMTP_USER") or "noreply@localhost"
        msg["To"], msg["Subject"] = to, subject
        msg.set_content(body)
        with smtplib.SMTP(host, int(os.getenv("SMTP_PORT", 587)), timeout=10) as smtp:
            smtp.starttls()
            if os.getenv("SMTP_USER"):
                smtp.login(os.getenv("SMTP_USER"), os.getenv("SMTP_PASSWORD", ""))
            smtp.send_message(msg)
        return True
    except Exception as exc:
        print("[mail] sending failed:", exc)
        return False


@app.route("/login", methods=["GET", "POST"])
def login():
    if g.user:
        return redirect(url_for("home"))
    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()
        pwd = request.form.get("password", "")
        if is_locked(email):
            flash(f"Too many failed attempts. Try again in {LOCK_MIN} minutes or reset your password.", "error")
            return auth_page("login"), 429
        user = db().execute("SELECT * FROM users WHERE email=?", (email,)).fetchone()
        if user and check_password_hash(user["password_hash"], pwd):
            db().execute("DELETE FROM login_attempts WHERE ident=?", ("e:" + email,))
            db().commit()
            start_session(user["id"], request.form.get("remember"))
            flash(f"Welcome back, {user['name'].split()[0]}!", "success")
            if user["is_admin"] and not request.args.get("next"):
                return redirect(url_for("admin"))
            return redirect(safe_next(request.args.get("next")))
        record_fail(email)
        flash("Email or password is incorrect.", "error")
        return auth_page("login"), 401
    return auth_page("login")


@app.route("/register", methods=["GET", "POST"])
def register():
    if g.user:
        return redirect(url_for("home"))
    if request.method == "POST":
        name = request.form.get("name", "").strip()
        email = request.form.get("email", "").strip().lower()
        phone = request.form.get("phone", "").strip()
        pwd = request.form.get("password", "")
        errors = []
        if len(name) < 2:
            errors.append("Enter your full name.")
        if not EMAIL_RE.match(email):
            errors.append("Enter a valid email address.")
        errors += password_errors(pwd, request.form.get("confirm", ""))
        if not request.form.get("terms"):
            errors.append("Please accept the Terms and Privacy Policy to continue.")
        if not errors and db().execute("SELECT 1 FROM users WHERE email=?", (email,)).fetchone():
            errors.append("This email is already registered. Try signing in.")
        if errors:
            for e in errors:
                flash(e, "error")
            return auth_page("register"), 400
        cur = db().execute(
            "INSERT INTO users(name,email,phone,password_hash,created_at) VALUES(?,?,?,?,?)",
            (name, email, phone, generate_password_hash(pwd), now()))
        db().commit()
        start_session(cur.lastrowid, True)
        flash("Account created. Welcome aboard!", "success")
        return redirect(safe_next(request.args.get("next")))
    return auth_page("register")


@app.route("/logout", methods=["POST"])
@login_required
def logout():
    session.clear()
    flash("You have been signed out.", "success")
    return redirect(url_for("login"))


@app.route("/forgot", methods=["GET", "POST"])
def forgot():
    if g.user:
        return redirect(url_for("home"))
    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()
        user = db().execute("SELECT * FROM users WHERE email=?", (email,)).fetchone()
        if user:
            recent = db().execute("SELECT COUNT(*) FROM password_resets WHERE user_id=? AND expires>?",
                                  (user["id"], time.time() + 1800 - 3600)).fetchone()[0]
            if recent < 3:
                token = secrets.token_urlsafe(32)
                db().execute("INSERT INTO password_resets(user_id,token_hash,expires) VALUES(?,?,?)",
                             (user["id"], hashlib.sha256(token.encode()).hexdigest(), time.time() + 1800))
                db().commit()
                link = url_for("reset", token=token, _external=True)
                send_email(user["email"], "Reset your password",
                           f"Hi {user['name'].split()[0]},\n\nUse this link to choose a new password "
                           f"(valid for 30 minutes):\n{link}\n\nIf you did not ask for this, ignore this email.")
        flash("If that email is registered, a reset link is on its way. It expires in 30 minutes.", "success")
        return redirect(url_for("login"))
    return auth_page("forgot")


def find_reset(token):
    h = hashlib.sha256(token.encode()).hexdigest()
    return db().execute("SELECT * FROM password_resets WHERE token_hash=? AND used=0 AND expires>?",
                        (h, time.time())).fetchone()


@app.route("/reset/<token>", methods=["GET", "POST"])
def reset(token):
    row = find_reset(token)
    if not row:
        flash("This reset link is invalid or has expired. Request a new one.", "error")
        return redirect(url_for("forgot"))
    if request.method == "POST":
        pwd = request.form.get("password", "")
        errs = password_errors(pwd, request.form.get("confirm", ""))
        if errs:
            for e in errs:
                flash(e, "error")
            return auth_page("reset", token=token), 400
        db().execute("UPDATE users SET password_hash=? WHERE id=?", (generate_password_hash(pwd), row["user_id"]))
        db().execute("UPDATE password_resets SET used=1 WHERE user_id=?", (row["user_id"],))
        db().commit()
        flash("Password updated. You can sign in now.", "success")
        return redirect(url_for("login"))
    return auth_page("reset", token=token)


# --------------------------------------------- social sign-in (optional)
def http_json(url, data=None, headers=None):
    body = urllib.parse.urlencode(data).encode() if data else None
    req = urllib.request.Request(url, data=body, headers={"Accept": "application/json",
                                 "User-Agent": "rakesh-hub", **(headers or {})})
    with urllib.request.urlopen(req, timeout=10) as r:
        return json.loads(r.read().decode())


@app.route("/oauth/<provider>")
def oauth_start(provider):
    if provider not in enabled_providers():
        abort(404)
    session["oauth_state"] = secrets.token_urlsafe(16)
    params = {"client_id": os.getenv(provider.upper() + "_CLIENT_ID"),
              "redirect_uri": url_for("oauth_callback", provider=provider, _external=True),
              "scope": OAUTH[provider]["scope"], "state": session["oauth_state"]}
    if provider == "google":
        params["response_type"] = "code"
    return redirect(OAUTH[provider]["auth"] + "?" + urllib.parse.urlencode(params))


@app.route("/oauth/<provider>/callback")
def oauth_callback(provider):
    if provider not in enabled_providers():
        abort(404)
    expected = session.pop("oauth_state", None)
    email = name = None
    if expected and request.args.get("state") == expected and request.args.get("code"):
        try:
            data = {"client_id": os.getenv(provider.upper() + "_CLIENT_ID"),
                    "client_secret": os.getenv(provider.upper() + "_CLIENT_SECRET"),
                    "code": request.args["code"],
                    "redirect_uri": url_for("oauth_callback", provider=provider, _external=True)}
            if provider == "google":
                data["grant_type"] = "authorization_code"
            bearer = {"Authorization": "Bearer " + http_json(OAUTH[provider]["token"], data)["access_token"]}
            if provider == "github":
                u = http_json("https://api.github.com/user", headers=bearer)
                mails = http_json("https://api.github.com/user/emails", headers=bearer)
                email = next((m["email"] for m in mails if m.get("primary") and m.get("verified")), None)
                name = u.get("name") or u.get("login")
            else:
                u = http_json("https://openidconnect.googleapis.com/v1/userinfo", headers=bearer)
                email = u.get("email") if u.get("email_verified") else None
                name = u.get("name")
        except Exception as exc:
            print("[oauth] failed:", exc)
    if not email:
        flash(f"Sign in with {provider.title()} did not complete. Please try again or use email.", "error")
        return redirect(url_for("login"))
    email = email.lower()
    user = db().execute("SELECT * FROM users WHERE email=?", (email,)).fetchone()
    if not user:
        cur = db().execute("INSERT INTO users(name,email,password_hash,created_at) VALUES(?,?,?,?)",
                           (name or email.split("@")[0], email, generate_password_hash(secrets.token_hex(16)), now()))
        db().commit()
        user = db().execute("SELECT * FROM users WHERE id=?", (cur.lastrowid,)).fetchone()
    start_session(user["id"], True)
    flash(f"Welcome, {user['name'].split()[0]}!", "success")
    return redirect(url_for("home"))


@app.route("/terms")
def terms():
    return render_template("legal.html", page="terms")


@app.route("/privacy")
def privacy():
    return render_template("legal.html", page="privacy")


# ------------------------------------------------------------------- pages
@app.route("/")
@app.route("/home")
@login_required
def home():
    return render_template("home.html")


@app.route("/admin/documents/<int:doc_id>/download")
@admin_required
def download(doc_id):
    d = db().execute("SELECT * FROM documents WHERE id=?", (doc_id,)).fetchone()
    if not d or not d["filename"]:
        abort(404)
    return send_from_directory(UPLOAD_DIR, d["filename"], as_attachment=True,
                               download_name=d["original_name"] or d["filename"])


@app.route("/admin/documents/<int:doc_id>/view")
@admin_required
def view_document(doc_id):
    """Serve the original file inline (not forced-download) so the browser can
    preview it and the Print button can send it straight to the printer."""
    d = db().execute("SELECT * FROM documents WHERE id=?", (doc_id,)).fetchone()
    if not d or not d["filename"]:
        abort(404)
    return send_from_directory(UPLOAD_DIR, d["filename"], as_attachment=False,
                               download_name=d["original_name"] or d["filename"])


@app.route("/freelance")
@login_required
def freelance():
    return render_template("freelance.html")


# ---------------------------------------------------- Google Form syncing
def push_to_google(e):
    url = os.getenv("GOOGLE_FORM_URL", "").strip()
    if not url:
        return "not_configured"
    url = url.split("?")[0].replace("/viewform", "/formResponse")
    fields = {"GF_NAME": "name", "GF_EMAIL": "email", "GF_PHONE": "phone",
              "GF_SERVICE": "service", "GF_BUDGET": "budget", "GF_MESSAGE": "message"}
    data = {}
    for env_key, col in fields.items():
        entry = os.getenv(env_key, "").strip()
        if entry:
            data[entry] = e[col] or ""
    if not data:
        return "not_configured"
    try:
        req = urllib.request.Request(
            url, data=urllib.parse.urlencode(data).encode(), method="POST",
            headers={"User-Agent": "Mozilla/5.0", "Content-Type": "application/x-www-form-urlencoded"})
        with urllib.request.urlopen(req, timeout=10) as r:
            return "sent" if r.status < 400 else "failed"
    except Exception:
        return "failed"


ENQUIRY_LIMIT = 5          # enquiries per visitor per hour (stops spam and double sends)


@app.route("/freelance/enquiry", methods=["POST"])
def enquiry():
    if g.user is None:                        # enquiries are for signed-in accounts only
        flash("Please sign in or create an account to send an enquiry.", "error")
        return redirect(url_for("login", next=url_for("freelance")))
    f = request.form
    if f.get("website"):                      # hidden honeypot field: only bots fill it
        flash("Thanks! Your enquiry has been sent.", "success")
        return redirect(url_for("freelance"))
    name, email = f.get("name", "").strip(), f.get("email", "").strip()
    message = f.get("message", "").strip()
    if len(name) < 2 or not EMAIL_RE.match(email) or len(message) < 10:
        flash("Please add your name, a valid email and a message of at least 10 characters.", "error")
        return redirect(url_for("freelance") + "#enquiry")
    ident = "q:" + client_ip()
    sent = db().execute("SELECT COUNT(*) FROM login_attempts WHERE ident=? AND ts>?",
                        (ident, time.time() - 3600)).fetchone()[0]
    if sent >= ENQUIRY_LIMIT:
        flash("You have sent several enquiries already. Please wait a while, or contact me by email or WhatsApp.", "error")
        return redirect(url_for("freelance") + "#enquiry")
    db().execute("INSERT INTO login_attempts(ident,ts) VALUES(?,?)", (ident, time.time()))
    cur = db().execute(
        "INSERT INTO enquiries(user_id,name,email,phone,service,budget,message,created_at) VALUES(?,?,?,?,?,?,?,?)",
        (g.user["id"], name, email, f.get("phone", "").strip(), f.get("service", ""),
         f.get("budget", "").strip(), message, now()))
    db().commit()
    row = db().execute("SELECT * FROM enquiries WHERE id=?", (cur.lastrowid,)).fetchone()
    status = push_to_google(row)
    db().execute("UPDATE enquiries SET google_status=? WHERE id=?", (status, cur.lastrowid))
    db().commit()
    flash("Thanks! Your enquiry has been sent. Rakesh will reply within 24 hours.", "success")
    return redirect(url_for("freelance"))


# ----------------------------------------------------------------- profile
@app.route("/profile", methods=["GET", "POST"])
@login_required
def profile():
    if request.method == "POST":
        action = request.form.get("action")
        if action == "details":
            name = request.form.get("name", "").strip()
            if len(name) < 2:
                flash("Name is too short.", "error")
            else:
                db().execute("UPDATE users SET name=?, phone=? WHERE id=?",
                             (name, request.form.get("phone", "").strip(), g.user["id"]))
                db().commit()
                flash("Profile updated.", "success")
        elif action == "password":
            cur_pw, new_pw = request.form.get("current", ""), request.form.get("new", "")
            if not check_password_hash(g.user["password_hash"], cur_pw):
                flash("Current password is incorrect.", "error")
            elif len(new_pw) < 8 or new_pw != request.form.get("confirm", ""):
                flash("New password must match and be at least 8 characters.", "error")
            else:
                db().execute("UPDATE users SET password_hash=? WHERE id=?",
                             (generate_password_hash(new_pw), g.user["id"]))
                db().commit()
                flash("Password changed.", "success")
        return redirect(url_for("profile"))
    mine = db().execute("SELECT * FROM enquiries WHERE user_id=? ORDER BY id DESC", (g.user["id"],)).fetchall()
    return render_template("profile.html", mine=mine)


# ------------------------------------------------------------------- admin
@app.route("/admin")
@admin_required
def admin():
    q = lambda sql: db().execute(sql).fetchone()[0]
    stats = {
        "users": q("SELECT COUNT(*) FROM users"),
        "docs": q("SELECT COUNT(*) FROM documents"),
        "enquiries": q("SELECT COUNT(*) FROM enquiries"),
        "unsynced": q("SELECT COUNT(*) FROM enquiries WHERE google_status!='sent'"),
        "vault": db().execute("SELECT COUNT(*) FROM vault_files WHERE user_id=?", (g.user["id"],)).fetchone()[0],
    }
    recent = db().execute("SELECT * FROM enquiries ORDER BY id DESC LIMIT 5").fetchall()
    return render_template("admin.html", section="overview", stats=stats, recent=recent)


@app.route("/admin/users")
@admin_required
def admin_users():
    rows = db().execute("SELECT * FROM users ORDER BY id DESC").fetchall()
    return render_template("admin.html", section="users", rows=rows)


@app.route("/admin/users/<int:uid>/<action>", methods=["POST"])
@admin_required
def admin_user_action(uid, action):
    if uid == g.user["id"]:
        flash("You cannot change your own account here.", "error")
    elif action == "toggle":
        db().execute("UPDATE users SET is_admin = 1 - is_admin WHERE id=?", (uid,))
        db().commit()
        flash("Role updated.", "success")
    elif action == "delete":
        for v in db().execute("SELECT filename FROM vault_files WHERE user_id=?", (uid,)).fetchall():
            remove_quietly(os.path.join(VAULT_DIR, v["filename"]))
        db().execute("DELETE FROM vault_files WHERE user_id=?", (uid,))
        db().execute("DELETE FROM users WHERE id=?", (uid,))
        db().commit()
        flash("User deleted.", "success")
    return redirect(url_for("admin_users"))


@app.route("/admin/enquiries")
@admin_required
def admin_enquiries():
    rows = db().execute("SELECT * FROM enquiries ORDER BY id DESC").fetchall()
    return render_template("admin.html", section="enquiries", rows=rows)


@app.route("/admin/enquiries/<int:eid>/<action>", methods=["POST"])
@admin_required
def admin_enquiry_action(eid, action):
    row = db().execute("SELECT * FROM enquiries WHERE id=?", (eid,)).fetchone()
    if not row:
        abort(404)
    if action == "resync":
        status = push_to_google(row)
        db().execute("UPDATE enquiries SET google_status=? WHERE id=?", (status, eid))
        flash("Sent to Google Form." if status == "sent" else f"Sync status: {status}.",
              "success" if status == "sent" else "error")
    elif action == "delete":
        db().execute("DELETE FROM enquiries WHERE id=?", (eid,))
        flash("Enquiry deleted.", "success")
    db().commit()
    return redirect(url_for("admin_enquiries"))


@app.route("/admin/documents", methods=["GET", "POST"])
@admin_required
def admin_documents():
    if request.method == "POST":
        title = request.form.get("title", "").strip()
        link = request.form.get("link", "").strip()
        file = request.files.get("file")
        stored = original = None
        if not title:
            flash("Give the document a title.", "error")
            return redirect(url_for("admin_documents"))
        if file and file.filename:
            original = secure_filename(file.filename)
            ext = original.rsplit(".", 1)[-1].lower() if "." in original else ""
            if ext not in ALLOWED_EXT:
                flash(f"File type .{ext} is not allowed.", "error")
                return redirect(url_for("admin_documents"))
            stored = f"{secrets.token_hex(6)}_{original}"
            file.save(os.path.join(UPLOAD_DIR, stored))
        elif not link:
            flash("Upload a file or paste a link.", "error")
            return redirect(url_for("admin_documents"))
        db().execute(
            "INSERT INTO documents(title,category,description,filename,original_name,link,created_at) VALUES(?,?,?,?,?,?,?)",
            (title, request.form.get("category", "").strip() or "General",
             request.form.get("description", "").strip(), stored, original, link, now()))
        db().commit()
        flash("Document published.", "success")
        return redirect(url_for("admin_documents"))
    rows = db().execute("SELECT * FROM documents ORDER BY id DESC").fetchall()
    return render_template("admin.html", section="documents", rows=rows)


@app.route("/admin/documents/<int:doc_id>/delete", methods=["POST"])
@admin_required
def admin_document_delete(doc_id):
    d = db().execute("SELECT * FROM documents WHERE id=?", (doc_id,)).fetchone()
    if d:
        if d["filename"]:
            try:
                os.remove(os.path.join(UPLOAD_DIR, d["filename"]))
            except OSError:
                pass
        db().execute("DELETE FROM documents WHERE id=?", (doc_id,))
        db().commit()
        flash("Document deleted.", "success")
    return redirect(url_for("admin_documents"))


# ------------------------------------------------- admin: private vault
def remove_quietly(path):
    try:
        os.remove(path)
    except OSError:
        pass


def human_size(n):
    n = float(n or 0)
    for unit in ("B", "KB", "MB", "GB"):
        if n < 1024 or unit == "GB":
            return f"{int(n)} {unit}" if unit == "B" else f"{n:.1f} {unit}"
        n /= 1024


app.jinja_env.filters["filesize"] = human_size


def own_vault_file(file_id):
    """Every admin sees only the files they uploaded themselves."""
    row = db().execute("SELECT * FROM vault_files WHERE id=? AND user_id=?", (file_id, g.user["id"])).fetchone()
    if not row:
        abort(404)
    return row


@app.route("/admin/vault")
@admin_required
def admin_vault():
    rows = db().execute("SELECT * FROM vault_files WHERE user_id=? ORDER BY id DESC", (g.user["id"],)).fetchall()
    used = sum(r["size"] or 0 for r in rows)
    cats = sorted({r["category"] for r in rows})
    return render_template("admin.html", section="vault", rows=rows, cats=cats, used=used,
                           vault_categories=VAULT_CATEGORIES, preview_ext=VAULT_PREVIEW)


@app.route("/admin/vault/upload", methods=["POST"])
@admin_required
def admin_vault_upload():
    files = [f for f in request.files.getlist("files") if f and f.filename]
    category = request.form.get("category", "Other")
    category = category if category in VAULT_CATEGORIES else "Other"
    title = request.form.get("title", "").strip()
    if not files:
        flash("Choose at least one file to upload.", "error")
        return redirect(url_for("admin_vault"))
    saved = skipped = 0
    for f in files:
        original = secure_filename(f.filename) or "file"
        ext = original.rsplit(".", 1)[-1].lower() if "." in original else ""
        if ext not in VAULT_EXT:
            skipped += 1
            continue
        stored = f"{g.user['id']}_{secrets.token_hex(10)}.{ext}"
        path = os.path.join(VAULT_DIR, stored)
        f.save(path)
        name = title if (title and len(files) == 1) else original.rsplit(".", 1)[0].replace("_", " ")
        db().execute(
            "INSERT INTO vault_files(user_id,title,category,filename,original_name,ext,size,created_at) VALUES(?,?,?,?,?,?,?,?)",
            (g.user["id"], name, category, stored, original, ext, os.path.getsize(path), now()))
        saved += 1
    db().commit()
    if saved:
        flash(f"{saved} file{'s' if saved != 1 else ''} saved to your vault.", "success")
    if skipped:
        flash(f"{skipped} file{'s' if skipped != 1 else ''} skipped: this file type is not allowed.", "error")
    return redirect(url_for("admin_vault"))


@app.route("/admin/vault/<int:file_id>/<mode>")
@admin_required
def admin_vault_open(file_id, mode):
    row = own_vault_file(file_id)
    if mode not in ("view", "download"):
        abort(404)
    inline = mode == "view" and row["ext"] in VAULT_PREVIEW
    resp = send_from_directory(VAULT_DIR, row["filename"], as_attachment=not inline,
                               download_name=row["original_name"] or row["filename"])
    resp.headers["Cache-Control"] = "private, no-store"
    return resp


@app.route("/admin/vault/<int:file_id>/delete", methods=["POST"])
@admin_required
def admin_vault_delete(file_id):
    row = own_vault_file(file_id)
    remove_quietly(os.path.join(VAULT_DIR, row["filename"]))
    db().execute("DELETE FROM vault_files WHERE id=?", (file_id,))
    db().commit()
    flash("File deleted from your vault.", "success")
    return redirect(url_for("admin_vault"))


# ------------------------------------------------------------------ errors
@app.errorhandler(400)
@app.errorhandler(403)
@app.errorhandler(404)
@app.errorhandler(413)
def handle_error(e):
    msgs = {400: getattr(e, "description", "Bad request."), 403: "You do not have access to this page.",
            404: "This page does not exist.", 413: "File is too large (max 25 MB)."}
    return render_template("error.html", code=e.code, message=msgs.get(e.code, "Something went wrong.")), e.code


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.getenv("PORT", 5000)), debug=os.getenv("FLASK_DEBUG") == "1")
