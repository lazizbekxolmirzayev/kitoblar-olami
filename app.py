"""Kitoblar olami: Flask + SQLite."""
import json
import os
import secrets
import sqlite3
from datetime import date
from functools import wraps
from pathlib import Path

import click
from flask import (Flask, abort, flash, g, redirect, render_template, request, send_from_directory,
                   session, url_for)
from werkzeug.security import check_password_hash, generate_password_hash

BASE = Path(__file__).parent
SECTIONS = {"badiiy": "Badiiy kitoblar", "ilmiy": "Ilmiy kitoblar"}
STATUSES = {"want": "O‘qimoqchiman", "reading": "O‘qiyapman", "done": "O‘qidim"}
MONTHS = "yanvar fevral mart aprel may iyun iyul avgust sentyabr oktyabr noyabr dekabr".split()
PER_PAGE = 9
# seed.json dagi kitoblar uchun chizilgan muqovalar: nomi -> static/covers/<raqam>.svg
ART = {b["title"]: i for i, b in enumerate(json.loads((BASE / "seed.json").read_text(encoding="utf-8"))["books"], 1)
       if (BASE / "static" / "covers" / f"{i}.svg").exists()}

SCHEMA = """
CREATE TABLE IF NOT EXISTS users(id INTEGER PRIMARY KEY, name TEXT NOT NULL,
  email TEXT NOT NULL UNIQUE, password TEXT NOT NULL, is_admin INTEGER NOT NULL DEFAULT 0);
CREATE TABLE IF NOT EXISTS books(id INTEGER PRIMARY KEY, section TEXT NOT NULL, genre TEXT NOT NULL,
  title TEXT NOT NULL, author TEXT NOT NULL, summary TEXT NOT NULL,
  cover TEXT NOT NULL DEFAULT '',
  read_url TEXT NOT NULL DEFAULT '', pdf TEXT NOT NULL DEFAULT '');
CREATE TABLE IF NOT EXISTS news(id INTEGER PRIMARY KEY, date TEXT NOT NULL, category TEXT NOT NULL,
  title TEXT NOT NULL, lead TEXT NOT NULL, body TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS reviews(id INTEGER PRIMARY KEY,
  book_id INTEGER NOT NULL REFERENCES books ON DELETE CASCADE,
  user_id INTEGER NOT NULL REFERENCES users ON DELETE CASCADE,
  rating INTEGER NOT NULL CHECK(rating BETWEEN 1 AND 5), text TEXT NOT NULL,
  created TEXT NOT NULL DEFAULT CURRENT_DATE, UNIQUE(book_id, user_id));
CREATE TABLE IF NOT EXISTS shelf(user_id INTEGER NOT NULL REFERENCES users ON DELETE CASCADE,
  book_id INTEGER NOT NULL REFERENCES books ON DELETE CASCADE, status TEXT NOT NULL,
  PRIMARY KEY(user_id, book_id));
CREATE TABLE IF NOT EXISTS messages(id INTEGER PRIMARY KEY, name TEXT NOT NULL, email TEXT NOT NULL,
  text TEXT NOT NULL, created TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP);
"""

# Admin panelidagi shakllar: jadval -> (maydon, yorliq, turi)
FORMS = {
    "books": [("section", "Bo‘lim", "section"), ("genre", "Janr", "text"), ("title", "Nomi", "text"),
              ("author", "Muallifi", "text"), ("summary", "Annotatsiya", "area")],
    "news": [("date", "Sana", "date"), ("category", "Turkum", "text"), ("title", "Sarlavha", "text"),
             ("lead", "Qisqa matn", "area"), ("body", "To‘liq matn", "area")],
}


def image_type(head):
    """Fayl boshiga qarab rasm turini aniqlaydi."""
    if head.startswith(b"\xff\xd8\xff"):
        return "jpg"
    if head.startswith(b"\x89PNG\r\n\x1a\n"):
        return "png"
    if head[:4] == b"RIFF" and head[8:12] == b"WEBP":
        return "webp"
    return None


def secret_key(data_dir):
    if os.environ.get("SECRET_KEY"):
        return os.environ["SECRET_KEY"]
    path = data_dir / "secret_key"
    if not path.exists():
        path.write_text(secrets.token_hex(32))
    return path.read_text()


def create_app(db_path=None):
    app = Flask(__name__)
    # Vercel'da loyiha papkasi faqat o'qish uchun, yozish mumkin bo'lgan joy faqat /tmp
    default_db = Path("/tmp/kitoblar.db") if os.environ.get("VERCEL") else BASE / "data" / "kitoblar.db"
    db_path = Path(db_path or os.environ.get("DATABASE") or default_db)
    db_path.parent.mkdir(parents=True, exist_ok=True)
    app.config.update(
        SECRET_KEY=secret_key(db_path.parent),
        SESSION_COOKIE_SAMESITE="Lax",
        SESSION_COOKIE_SECURE=os.environ.get("COOKIE_SECURE") == "1",
        MAX_CONTENT_LENGTH=40 * 1024 * 1024,
    )

    covers = db_path.parent / "covers"
    covers.mkdir(exist_ok=True)

    @app.get("/muqova/<name>")
    def cover_file(name):
        return send_from_directory(covers, name)

    pdfs = db_path.parent / "pdfs"
    pdfs.mkdir(exist_ok=True)

    @app.get("/pdf/<name>")
    def pdf_file(name):
        return send_from_directory(pdfs, name, mimetype="application/pdf")

    @app.template_filter("cover_src")
    def cover_src(value):
        return value if value.startswith(("https://", "/static/")) else url_for("cover_file", name=value)

    def remove_cover(value):
        if value and not value.startswith(("https://", "/static/")):
            (covers / value).unlink(missing_ok=True)

    def connect():
        con = sqlite3.connect(db_path)
        con.row_factory = sqlite3.Row
        con.execute("PRAGMA foreign_keys=ON")
        con.create_function("norm", 1, lambda s: "".join(c for c in s.lower() if c not in "‘’ʻʼ'`"))
        return con

    def db():
        if "db" not in g:
            g.db = connect()
        return g.db

    def query(sql, *args):
        return db().execute(sql, args).fetchall()

    def one_or_404(sql, *args):
        return db().execute(sql, args).fetchone() or abort(404)

    def run(sql, *args):
        with db():
            return db().execute(sql, args)

    @app.teardown_appcontext
    def close(_):
        if "db" in g:
            g.db.close()

    con = connect()
    con.executescript(SCHEMA)
    seed = json.loads((BASE / "seed.json").read_text(encoding="utf-8"))
    insert = ("INSERT INTO books(section,genre,title,author,summary,cover,read_url) VALUES"
              "(:section,:genre,:title,:author,:summary,:cover,:read_url)")
    # Eski bazani yangilash: ustunlar va yangi kitoblar bir marta qo'shiladi
    if "pdf" not in [r["name"] for r in con.execute("PRAGMA table_info(books)")]:
        with con:
            con.execute("ALTER TABLE books ADD COLUMN read_url TEXT NOT NULL DEFAULT ''")
            con.execute("ALTER TABLE books ADD COLUMN pdf TEXT NOT NULL DEFAULT ''")
            con.executemany("UPDATE books SET read_url=:read_url WHERE title=:title", seed["books"])
    if not con.execute("SELECT 1 FROM books").fetchone():
        with con:
            con.executemany("INSERT INTO news(date,category,title,lead,body) VALUES"
                            "(:date,:category,:title,:lead,:body)", seed["news"])
    # seed.json ga keyin qo'shilgan kitoblar mavjud bazaga ham bir marta qo'shiladi;
    # bir marta qo'shilgan kitobni admin o'chirsa, u qaytib kelmaydi
    with con:
        con.execute("CREATE TABLE IF NOT EXISTS seeded(title TEXT PRIMARY KEY)")
        done = {r["title"] for r in con.execute("SELECT title FROM seeded")}
        have = {r["title"] for r in con.execute("SELECT title FROM books")}
        con.executemany(insert, [b for b in seed["books"] if b["title"] not in done | have])
        con.executemany("INSERT OR IGNORE INTO seeded(title) VALUES(:title)", seed["books"])
    # Avval yaratilgan bazada muqovasi yo'q yoki Open Library'ga bog'langan kitoblarga
    # seed.json dagi (sayt ichidagi) muqovani qo'yish
    with con:
        for b in json.loads((BASE / "seed.json").read_text(encoding="utf-8"))["books"]:
            if b["cover"]:
                con.execute("UPDATE books SET cover=? WHERE title=? AND (cover='' OR cover LIKE "
                            "'https://covers.openlibrary.org/%')", (b["cover"], b["title"]))
    con.close()

    @app.before_request
    def load_user():
        uid = session.get("uid")
        g.user = db().execute("SELECT * FROM users WHERE id=?", (uid,)).fetchone() if uid else None
        if request.method == "POST":
            token = session.get("csrf")
            if not token or not secrets.compare_digest(token, request.form.get("csrf", "")):
                abort(400)

    def csrf():
        if "csrf" not in session:
            session["csrf"] = secrets.token_hex(16)
        return session["csrf"]

    @app.template_filter("sana")
    def sana(value):
        y, m, d = map(int, value[:10].split("-"))
        return f"{d}-{MONTHS[m - 1]}, {y}"

    @app.context_processor
    def layout():
        today = date.today()
        # Kun kitobi: har kuni boshqa kitob, kun davomida o'zgarmaydi
        ids = [r[0] for r in query("SELECT id FROM books WHERE cover<>'' ORDER BY id")]
        daily = query("SELECT id, title, author, genre, cover FROM books WHERE id=?",
                      ids[today.toordinal() % len(ids)])[0] if ids else None
        return dict(csrf=csrf, ART=ART, SECTIONS=SECTIONS, STATUSES=STATUSES, today=today, daily=daily,
                    side_genres=query("SELECT section, genre, COUNT(*) AS n FROM books GROUP BY section, genre "
                                      "ORDER BY n DESC, genre"),
                    recent=query("SELECT id,title,date FROM news ORDER BY date DESC, id DESC LIMIT 3"))

    def login_required(view):
        @wraps(view)
        def wrapped(*args, **kwargs):
            if not g.user:
                flash("Buning uchun avval hisobingizga kiring.", "error")
                return redirect(url_for("login", keyin=request.view_args.get("book_id")))
            return view(*args, **kwargs)
        return wrapped

    def admin_required(view):
        @wraps(view)
        def wrapped(*args, **kwargs):
            if not g.user or not g.user["is_admin"]:
                abort(403)
            return view(*args, **kwargs)
        return wrapped

    BOOKS = ("SELECT b.*, ROUND(AVG(r.rating),1) AS rating, COUNT(r.id) AS votes "
             "FROM books b LEFT JOIN reviews r ON r.book_id=b.id ")

    @app.get("/")
    def home():
        # Kategoriyalar: har bir janr, kitoblar soni va 3 ta muqova
        cats = {}
        for r in query("SELECT section, genre, id, title, author, cover FROM books ORDER BY id"):
            c = cats.setdefault((r["section"], r["genre"]), {"section": r["section"], "genre": r["genre"], "books": []})
            c["books"].append(r)
        categories = sorted(cats.values(), key=lambda c: (-len(c["books"]), c["genre"]))
        rows = [("Yangi qo‘shilganlar", url_for("catalog", section=None, tartib="yangi"),
                 query("SELECT id, title, author, cover FROM books ORDER BY id DESC LIMIT 12"))]
        rows += [(name, url_for("catalog", section=key),
                  query(BOOKS + "WHERE b.section=? GROUP BY b.id ORDER BY votes DESC, b.id LIMIT 12", key))
                 for key, name in SECTIONS.items()]
        return render_template("home.html", categories=categories, rows=rows,
                               total=len(query("SELECT id FROM books")),
                               readable=len(query("SELECT id FROM books WHERE read_url<>'' OR pdf<>''")),
                               shelf=query("SELECT id, title, author, cover FROM books ORDER BY id"),
                               books=query(BOOKS + "GROUP BY b.id ORDER BY rating DESC, b.id LIMIT 3"),
                               news=query("SELECT * FROM news ORDER BY date DESC, id DESC LIMIT 2"))

    @app.get("/kitoblar")
    def catalog_home():
        return render_template("catalog_home.html")

    @app.get("/kitoblar/<section>")
    @app.get("/qidiruv", defaults={"section": None})
    def catalog(section):
        if section and section not in SECTIONS:
            abort(404)
        q = request.args.get("q", "").strip()[:100]
        genre = request.args.get("janr", "")
        orders = {"nomi": "b.title", "muallif": "b.author", "baho": "rating DESC, votes DESC", "yangi": "b.id DESC"}
        order = request.args.get("tartib", "nomi")
        order = order if order in orders else "nomi"
        where, args = ["1=1"], []
        if section:
            where.append("b.section=?")
            args.append(section)
        if genre:
            where.append("b.genre=?")
            args.append(genre)
        if q:
            where.append("instr(norm(b.title||' '||b.author||' '||b.genre||' '||b.summary), norm(?))")
            args.append(q)
        cond = " AND ".join(where)
        total = query(f"SELECT COUNT(*) FROM books b WHERE {cond}", *args)[0][0]
        pages = max(1, -(-total // PER_PAGE))
        page = min(max(request.args.get("bet", 1, type=int), 1), pages)
        books = query(BOOKS + f"WHERE {cond} GROUP BY b.id ORDER BY {orders[order]} LIMIT ? OFFSET ?",
                      *args, PER_PAGE, (page - 1) * PER_PAGE)
        genres = [r[0] for r in query("SELECT DISTINCT genre FROM books WHERE ? IS NULL OR section=? ORDER BY genre",
                                      section, section)]
        news = query("SELECT * FROM news WHERE instr(norm(title||' '||lead||' '||body), norm(?))", q) \
            if q and not section else []
        return render_template("catalog.html", books=books, genres=genres, news=news, section=section,
                               q=q, genre=genre, order=order, page=page, pages=pages, total=total)

    @app.get("/kitob/<int:book_id>")
    def book(book_id):
        item = one_or_404(BOOKS + "WHERE b.id=? GROUP BY b.id", book_id)
        reviews = query("SELECT r.*, u.name FROM reviews r JOIN users u ON u.id=r.user_id "
                        "WHERE book_id=? ORDER BY r.id DESC", book_id)
        mine = next((r for r in reviews if g.user and r["user_id"] == g.user["id"]), None)
        status = query("SELECT status FROM shelf WHERE user_id=? AND book_id=?",
                       g.user["id"] if g.user else 0, book_id)
        similar = query("SELECT id, title, author, cover FROM books WHERE id<>? ORDER BY genre<>?, section<>?, "
                        "abs(id-?) LIMIT 12", book_id, item["genre"], item["section"], book_id)
        return render_template("book.html", book=item, reviews=reviews, mine=mine, draft=session.pop("draft", ""),
                               similar=similar,
                               status=status[0][0] if status else "")

    @app.post("/kitob/<int:book_id>/sharh")
    @login_required
    def review(book_id):
        one_or_404("SELECT id FROM books WHERE id=?", book_id)
        rating = request.form.get("rating", 0, type=int)
        text = request.form.get("text", "").strip()
        if not 1 <= rating <= 5 or not 3 <= len(text) <= 2000:
            flash("Baho tanlang va 3–2000 belgili sharh yozing.", "error")
            session["draft"] = text[:2000]
        else:
            run("INSERT INTO reviews(book_id,user_id,rating,text) VALUES(?,?,?,?) "
                "ON CONFLICT(book_id,user_id) DO UPDATE SET rating=excluded.rating, text=excluded.text",
                book_id, g.user["id"], rating, text)
            flash("Sharhingiz saqlandi.")
        return redirect(url_for("book", book_id=book_id))

    @app.post("/sharh/<int:review_id>/ochirish")
    @login_required
    def delete_review(review_id):
        row = one_or_404("SELECT * FROM reviews WHERE id=?", review_id)
        if row["user_id"] != g.user["id"] and not g.user["is_admin"]:
            abort(403)
        run("DELETE FROM reviews WHERE id=?", review_id)
        flash("Sharh o‘chirildi.")
        return redirect(url_for("book", book_id=row["book_id"]))

    @app.post("/kitob/<int:book_id>/javon")
    @login_required
    def set_status(book_id):
        one_or_404("SELECT id FROM books WHERE id=?", book_id)
        status = request.form.get("status", "")
        if status in STATUSES:
            run("INSERT OR REPLACE INTO shelf(user_id,book_id,status) VALUES(?,?,?)", g.user["id"], book_id, status)
        else:
            run("DELETE FROM shelf WHERE user_id=? AND book_id=?", g.user["id"], book_id)
        flash("Javon yangilandi.")
        return redirect(url_for("book", book_id=book_id))

    @app.get("/javonim")
    @login_required
    def my_shelf():
        rows = query("SELECT b.*, s.status FROM shelf s JOIN books b ON b.id=s.book_id "
                     "WHERE s.user_id=? ORDER BY b.title", g.user["id"])
        return render_template("shelf.html", rows=rows)

    @app.get("/yangiliklar")
    def news_list():
        return render_template("news.html", news=query("SELECT * FROM news ORDER BY date DESC, id DESC"))

    @app.get("/yangiliklar/<int:news_id>")
    def news_item(news_id):
        return render_template("post.html", post=one_or_404("SELECT * FROM news WHERE id=?", news_id))

    @app.route("/aloqa", methods=["GET", "POST"])
    def contact():
        if request.method == "POST":
            name, email, text = (request.form.get(k, "").strip() for k in ("name", "email", "text"))
            if not name or "@" not in email or not text or len(name) > 100 or len(email) > 200 or len(text) > 3000:
                flash("Ism, to‘g‘ri elektron pochta va xabarni kiriting.", "error")
            else:
                run("INSERT INTO messages(name,email,text) VALUES(?,?,?)", name, email, text)
                flash("Rahmat! Xabaringiz qabul qilindi.")
                return redirect(url_for("contact"))
        return render_template("contact.html")

    def sign_in(user_id):
        session.clear()
        session["uid"] = user_id

    @app.route("/royxatdan-otish", methods=["GET", "POST"])
    def register():
        if request.method == "POST":
            name = request.form.get("name", "").strip()
            email = request.form.get("email", "").strip().lower()
            password = request.form.get("password", "")
            if not name or len(name) > 60 or "@" not in email or len(password) < 8:
                flash("Ism, elektron pochta va kamida 8 belgili parol kiriting.", "error")
            else:
                try:
                    cur = run("INSERT INTO users(name,email,password) VALUES(?,?,?)",
                              name, email, generate_password_hash(password))
                except sqlite3.IntegrityError:
                    flash("Bu elektron pochta allaqachon ro‘yxatdan o‘tgan.", "error")
                else:
                    sign_in(cur.lastrowid)
                    flash("Xush kelibsiz!")
                    return redirect(url_for("home"))
        return render_template("auth.html", register=True)

    @app.route("/kirish", methods=["GET", "POST"])
    def login():
        if request.method == "POST":
            user = db().execute("SELECT * FROM users WHERE email=?",
                                (request.form.get("email", "").strip().lower(),)).fetchone()
            if user and check_password_hash(user["password"], request.form.get("password", "")):
                sign_in(user["id"])
                book_id = request.args.get("keyin", type=int)
                return redirect(url_for("book", book_id=book_id) if book_id else url_for("home"))
            flash("Elektron pochta yoki parol noto‘g‘ri.", "error")
        return render_template("auth.html", register=False)

    @app.post("/chiqish")
    def logout():
        session.clear()
        return redirect(url_for("home"))

    @app.get("/admin")
    @admin_required
    def admin():
        return render_template("admin.html",
                               books=query("SELECT * FROM books ORDER BY title"),
                               news=query("SELECT * FROM news ORDER BY date DESC"),
                               messages=query("SELECT * FROM messages ORDER BY id DESC"))

    @app.route("/admin/<table>/yangi", methods=["GET", "POST"], defaults={"item_id": None})
    @app.route("/admin/<table>/<int:item_id>", methods=["GET", "POST"])
    @admin_required
    def edit(table, item_id):
        if table not in FORMS:
            abort(404)
        fields = FORMS[table]
        item = dict(one_or_404(f"SELECT * FROM {table} WHERE id=?", item_id)) if item_id else {}
        if request.method == "POST":
            item = {name: request.form.get(name, "").strip() for name, _, _ in fields}
            valid = all(item.values()) and item.get("section", "badiiy") in SECTIONS
            if "date" in item:
                try:
                    date.fromisoformat(item["date"])
                except ValueError:
                    valid = False
            if not valid:
                flash("Barcha maydonlarni to‘g‘ri to‘ldiring.", "error")
            else:
                if table == "books":
                    old = query("SELECT cover FROM books WHERE id=?", item_id) if item_id else []
                    old = old[0][0] if old else ""
                    link = request.form.get("cover_url", "").strip()
                    upload = request.files.get("cover_file")
                    if upload and upload.filename:
                        kind = image_type(upload.stream.read(12))
                        upload.stream.seek(0)
                        if not kind:
                            flash("Muqova JPG, PNG yoki WEBP rasm bo‘lishi kerak.", "error")
                            return render_template("edit.html", fields=fields, item=item, table=table)
                        item["cover"] = f"{secrets.token_hex(12)}.{kind}"
                        upload.save(covers / item["cover"])
                    elif link.startswith("https://"):
                        item["cover"] = link
                    elif request.form.get("cover_remove"):
                        item["cover"] = ""
                    if "cover" in item and item["cover"] != old:
                        remove_cover(old)
                    url = request.form.get("read_url", "").strip()
                    if url and not url.startswith("https://"):
                        flash("O‘qish havolasi https:// bilan boshlanishi kerak.", "error")
                        return render_template("edit.html", fields=fields, item=item, table=table)
                    item["read_url"] = url
                    book_file = request.files.get("pdf_file")
                    old_pdf = query("SELECT pdf FROM books WHERE id=?", item_id) if item_id else []
                    old_pdf = old_pdf[0][0] if old_pdf else ""
                    if book_file and book_file.filename:
                        head = book_file.stream.read(5)
                        book_file.stream.seek(0)
                        if head != b"%PDF-" or not request.form.get("rights"):
                            flash("PDF fayl tanlang va uni tarqatish huquqingiz borligini tasdiqlang.", "error")
                            return render_template("edit.html", fields=fields, item=item, table=table)
                        item["pdf"] = f"{secrets.token_hex(12)}.pdf"
                        book_file.save(pdfs / item["pdf"])
                    elif request.form.get("pdf_remove"):
                        item["pdf"] = ""
                    if "pdf" in item and old_pdf and item["pdf"] != old_pdf:
                        (pdfs / old_pdf).unlink(missing_ok=True)
                names = list(item)
                if item_id:
                    run(f"UPDATE {table} SET {','.join(n + '=?' for n in names)} WHERE id=?", *item.values(), item_id)
                else:
                    run(f"INSERT INTO {table}({','.join(names)}) VALUES({','.join('?' * len(names))})", *item.values())
                flash("Saqlandi.")
                return redirect(url_for("admin"))
        return render_template("edit.html", fields=fields, item=item, table=table)

    @app.post("/admin/<table>/<int:item_id>/ochirish")
    @admin_required
    def delete(table, item_id):
        if table not in ("books", "news", "messages"):
            abort(404)
        if table == "books":
            row = one_or_404("SELECT cover, pdf FROM books WHERE id=?", item_id)
            remove_cover(row["cover"])
            if row["pdf"]:
                (pdfs / row["pdf"]).unlink(missing_ok=True)
        run(f"DELETE FROM {table} WHERE id=?", item_id)
        flash("O‘chirildi.")
        return redirect(url_for("admin"))

    @app.errorhandler(400)
    @app.errorhandler(403)
    @app.errorhandler(404)
    @app.errorhandler(413)
    def error(e):
        text = {400: "So‘rov eskirgan. Sahifani yangilab, qayta urinib ko‘ring.",
                403: "Bu sahifaga ruxsatingiz yo‘q.", 404: "Sahifa topilmadi.",
                413: "Fayl juda katta. 40 MB dan kichik fayl yuklang."}[e.code]
        if not hasattr(g, "user"):
            g.user = None
        return render_template("error.html", code=e.code, text=text), e.code

    @app.cli.command("create-admin")
    @click.option("--name", prompt="Ism")
    @click.option("--email", prompt="Elektron pochta")
    @click.password_option("--password", prompt="Parol (kamida 8 belgi)")
    def create_admin(name, email, password):
        """Admin yaratish yoki mavjud foydalanuvchini admin qilish."""
        if len(password) < 8:
            raise click.ClickException("Parol kamida 8 belgi bo‘lishi kerak.")
        run("INSERT INTO users(name,email,password,is_admin) VALUES(?,?,?,1) ON CONFLICT(email) "
            "DO UPDATE SET is_admin=1, password=excluded.password",
            name, email.strip().lower(), generate_password_hash(password))
        click.echo("Admin tayyor.")

    return app


if __name__ == "__main__":
    create_app().run(debug=os.environ.get("DEBUG") == "1")
