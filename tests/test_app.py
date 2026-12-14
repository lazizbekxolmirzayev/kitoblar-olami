import re

import pytest

from app import create_app


@pytest.fixture
def app(tmp_path):
    return create_app(tmp_path / "test.db")


def post(client, url, form_page="/aloqa", **data):
    page = client.get(form_page).get_data(as_text=True)
    data["csrf"] = re.search(r'name="csrf" value="([^"]+)"', page).group(1)
    return client.post(url, data=data, follow_redirects=True)


def register(client, email="a@example.com"):
    return post(client, "/royxatdan-otish", "/royxatdan-otish", name="Ali", email=email, password="parol12345")


def make_admin(app, client):
    result = app.test_cli_runner().invoke(args=["create-admin", "--name", "Boss", "--email", "boss@example.com",
                                                "--password", "parol12345"])
    assert result.exit_code == 0, result.output
    post(client, "/kirish", "/kirish", email="boss@example.com", password="parol12345")


@pytest.mark.parametrize("url", ["/", "/kitoblar", "/kitoblar/badiiy", "/kitoblar/ilmiy?bet=99", "/kitob/1",
                                 "/yangiliklar", "/yangiliklar/1", "/aloqa", "/kirish", "/qidiruv?q=otkan"])
def test_pages(app, url):
    assert app.test_client().get(url).status_code == 200


def test_search_ignores_apostrophes(app):
    assert "O‘tkan kunlar" in app.test_client().get("/qidiruv?q=otkan").get_data(as_text=True)


def test_missing_and_protected(app):
    client = app.test_client()
    assert client.get("/kitob/999").status_code == 404
    assert client.get("/admin").status_code == 403
    register(client)
    assert client.get("/admin").status_code == 403


def test_post_without_csrf_is_rejected(app):
    assert app.test_client().post("/aloqa", data={"name": "x"}).status_code == 400


def test_review_and_shelf(app):
    client = app.test_client()
    register(client)
    post(client, "/kitob/1/sharh", rating=4, text="Yaxshi asar")
    page = post(client, "/kitob/1/sharh", rating=5, text="Ajoyib <script>").get_data(as_text=True)
    assert "★ 5.0 / 5</b> · 1 ta baho" in page and "&lt;script&gt;" in page
    post(client, "/kitob/1/javon", status="reading")
    assert "O‘qiyapman (1)" in client.get("/javonim").get_data(as_text=True)


def test_other_user_cannot_delete_review(app):
    first, second = app.test_client(), app.test_client()
    register(first)
    post(first, "/kitob/1/sharh", rating=4, text="Yaxshi asar")
    register(second, "b@example.com")
    assert post(second, "/sharh/1/ochirish").status_code == 403


def test_contact_message_reaches_admin(app):
    post(app.test_client(), "/aloqa", name="Vali", email="v@example.com", text="Salom admin")
    client = app.test_client()
    make_admin(app, client)
    assert "Salom admin" in client.get("/admin").get_data(as_text=True)


def test_admin_adds_edits_deletes_book(app):
    client = app.test_client()
    make_admin(app, client)
    book = dict(section="ilmiy", genre="Tarix", title="Sinov kitobi", author="Muallif", summary="Matn")
    assert "Sinov kitobi" in post(client, "/admin/books/yangi", **book).get_data(as_text=True)
    book["title"] = "Yangi nom"
    assert "Yangi nom" in post(client, "/admin/books/45", **book).get_data(as_text=True)
    post(client, "/admin/books/45/ochirish")
    assert client.get("/kitob/45").status_code == 404


def test_cover_upload(app):
    from io import BytesIO
    client = app.test_client()
    make_admin(app, client)
    book = dict(section="badiiy", genre="Roman", title="O‘tkan kunlar", author="Abdulla Qodiriy", summary="Matn")
    bad = post(client, "/admin/books/1", cover_file=(BytesIO(b"<html>"), "x.jpg"), **book)
    assert "JPG, PNG yoki WEBP" in bad.get_data(as_text=True)
    post(client, "/admin/books/1", cover_file=(BytesIO(b"\x89PNG\r\n\x1a\n0000"), "x.png"), **book)
    src = re.search(r'src="(/muqova/[^"]+)"', client.get("/kitob/1").get_data(as_text=True)).group(1)
    assert client.get(src).status_code == 200
    post(client, "/admin/books/1", cover_remove="1", **book)
    assert client.get(src).status_code == 404


def test_login_returns_to_book_and_draft_is_kept(app):
    client = app.test_client()
    register(client)
    page = post(client, "/kitob/1/sharh", rating=0, text="Uzun sharh matni").get_data(as_text=True)
    assert "Uzun sharh matni" in page
    post(client, "/chiqish")
    assert post(client, "/kitob/2/javon", status="want").request.url.endswith("/kirish?keyin=2")
    done = post(client, "/kirish?keyin=2", "/kirish", email="a@example.com", password="parol12345")
    assert done.request.path == "/kitob/2"


def test_guest_reads_without_account_and_admin_uploads_pdf(app):
    from io import BytesIO
    guest, admin = app.test_client(), app.test_client()
    assert "O‘qish uchun hisob shart emas" in guest.get("/kitob/1").get_data(as_text=True)
    make_admin(app, admin)
    book = dict(section="badiiy", genre="Hikoya", title="O‘g‘ri", author="Abdulla Qahhor", summary="Matn")
    bad = post(admin, "/admin/books/7", pdf_file=(BytesIO(b"%PDF-1.4 x"), "a.pdf"), **book)
    assert "huquqingiz" in bad.get_data(as_text=True)
    post(admin, "/admin/books/7", pdf_file=(BytesIO(b"%PDF-1.4 x"), "a.pdf"), rights="1", **book)
    link = re.search(r'href="(/pdf/[^"]+)"', guest.get("/kitob/7").get_data(as_text=True)).group(1)
    assert guest.get(link).data.startswith(b"%PDF-")


def test_old_database_is_upgraded(tmp_path):
    import sqlite3
    path = tmp_path / "old.db"
    con = sqlite3.connect(path)
    con.execute("CREATE TABLE books(id INTEGER PRIMARY KEY, section TEXT, genre TEXT, title TEXT, author TEXT,"
                " summary TEXT, cover TEXT NOT NULL DEFAULT '')")
    con.execute("INSERT INTO books(section,genre,title,author,summary) VALUES('badiiy','Roman','O‘tkan kunlar','Q','s')")
    con.commit()
    con.close()
    create_app(path)
    create_app(path)
    con = sqlite3.connect(path)
    assert con.execute("SELECT COUNT(*) FROM books").fetchone()[0] == 73
    assert con.execute("SELECT read_url FROM books WHERE id=1").fetchone()[0].startswith("https://")


def test_shelf_links_every_book_with_cover(app):
    page = app.test_client().get("/").get_data(as_text=True)
    shelf = re.search(r'<nav class="shelf".*?</nav>', page, re.S).group(0)
    assert len(re.findall(r'class="shelf-book" href="/kitob/\d+"', shelf)) == 73
    assert shelf.count("<img ") == 73


def test_new_seed_books_reach_existing_database(tmp_path):
    import json
    import sqlite3
    import app as appmod
    path = tmp_path / "live.db"
    create_app(path)
    con = sqlite3.connect(path)
    last = json.loads((appmod.BASE / "seed.json").read_text(encoding="utf-8"))["books"][-1]["title"]
    # Yangi kitob hali bo'lmagan eski bazani taqlid qilamiz, bittasini admin o'chirgan
    con.execute("DELETE FROM books WHERE title=?", (last,))
    con.execute("DELETE FROM seeded WHERE title=?", (last,))
    con.execute("DELETE FROM books WHERE id=1")
    con.commit()
    create_app(path)
    titles = [r[0] for r in con.execute("SELECT title FROM books")]
    assert last in titles and "O‘tkan kunlar" not in titles
    assert len(titles) == len(set(titles))


def test_home_categories_link_to_filtered_catalog(app):
    import html
    client = app.test_client()
    page = client.get("/").get_data(as_text=True)
    links = [html.unescape(u) for u in re.findall(r'class="cat-tile"[^>]*href="([^"]+)"', page)]
    assert len(links) >= 10
    for link in links:
        count = re.search(r'(\d+) ta kitob</span>', page[page.index(html.escape(link)):]).group(1)
        assert f"{count} ta kitob topildi" in client.get(link).get_data(as_text=True)


def test_book_page_shows_similar_books_of_same_genre(app):
    page = app.test_client().get("/kitob/60").get_data(as_text=True)
    row = page[page.index("O‘xshash kitoblar"):]
    ids = [int(x) for x in re.findall(r'class="mini-book" href="/kitob/(\d+)"', row)]
    assert ids and 60 not in ids
    genre = re.search(r'<a href="/kitoblar/ilmiy\?janr=([^"]+)">', page).group(1)
    first = app.test_client().get(f"/kitob/{ids[0]}").get_data(as_text=True)
    assert f"janr={genre}" in first


def test_sidebar_has_book_of_day_and_genres(app):
    page = app.test_client().get("/aloqa").get_data(as_text=True)
    assert "Kun kitobi" in page and re.search(r'class="daily-book" href="/kitob/\d+"', page)
    assert len(re.findall(r'<a href="/kitoblar/(?:badiiy|ilmiy)\?janr=', page)) >= 10
