"""Fachtests der Datenschicht: Migrationen, Seitenarten und -adressen, Verschachtelungs-
tiefe, Adressregeln. Läuft ohne Netz gegen ein frisches, temporäres Datenverzeichnis."""
import json
import shutil
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _harness import Report, fresh_data_dir, import_app, seed  # noqa: E402

# Altbestand, wie ihn frühere Fassungen schrieben: pages als Wörterbuch, sections global,
# Größen an der Seite, Adressen ohne Schema. Genau das muss die Migration auffangen.
LEGACY = {
    "site": {"title": "Altes Dashboard", "subtitle": "Intranet"},
    "pages": {
        "": {"layout": {"bar": {"height": 72}}, "interval": 12,
             "bookmarks": [{"name": "Alt", "url": "alt.example.com"}]},
        "news": {"layout": {"bar": {"height": 99}}},           # verliert: erste Seite gewinnt
        "status": {},
    },
    "sections": [{"title": "Infrastruktur",
                  "groups": [{"links": [{"name": "A", "url": "a.example.com"}]}]}],
}

data_dir = fresh_data_dir()
seed(data_dir, LEGACY)
main = import_app(data_dir)
from fastapi import HTTPException  # noqa: E402

r = Report("Fachtests — Datenschicht")


def eq(actual, expected):
    if actual != expected:
        raise AssertionError(f"{actual!r} != {expected!r}")


def raises(fn, needle=""):
    try:
        fn()
    except HTTPException as exc:
        if needle not in str(exc.detail):
            raise AssertionError(f"andere Meldung: {exc.detail}") from None
        return
    raise AssertionError("kein Fehler ausgelöst")


def base(pages=None, site=None):
    return {
        "site": site if site is not None else {"title": "T"},
        "pages": pages if pages is not None else [{"slug": "", "title": "Start", "type": "links"}],
    }


def linkpage(links):
    return base([{"slug": "", "title": "Start", "type": "links",
                  "sections": [{"title": "S", "groups": [{"links": links}]}]}])


def nest(depth):
    node = {"name": f"E{depth}"}
    for i in range(depth - 1, 0, -1):
        node = {"name": f"E{i}", "children": [node]}
    return linkpage([node])


stored = json.loads((data_dir / "links.json").read_text(encoding="utf-8"))

# ---- Migration des Altbestands
r.run("pages wird zur Liste", lambda: eq(type(stored["pages"]).__name__, "list"))
r.run("Reihenfolge Start, News, Status",
      lambda: eq([p["slug"] for p in stored["pages"]], ["", "news", "status"]))
r.run("Startseite ist ein Linktree", lambda: eq(stored["pages"][0]["type"], "links"))
r.run("News und Status sind eingebaut",
      lambda: eq([p["type"] for p in stored["pages"][1:]], ["builtin", "builtin"]))
r.run("Status bleibt der Administratorrolle vorbehalten",
      lambda: eq(stored["pages"][2]["role"], main.ADMIN_ROLE))
r.run("Container wandern in die Startseite",
      lambda: eq(stored["pages"][0]["sections"][0]["title"], "Infrastruktur"))
r.run("Container stehen nicht mehr im Wurzelobjekt", lambda: eq("sections" in stored, False))
r.run("Größen wandern nach site.layout", lambda: eq(stored["site"]["layout"], {"bar": {"height": 72}}))
r.run("keine Seite hat mehr eigene Größen",
      lambda: eq(any("layout" in p for p in stored["pages"]), False))
r.run("Adressen ohne Schema werden ergänzt",
      lambda: eq(stored["pages"][0]["sections"][0]["groups"][0]["links"][0]["url"], "https://a.example.com"))
r.run("auch in Lesezeichen",
      lambda: eq(stored["pages"][0]["bookmarks"][0]["url"], "https://alt.example.com"))
r.run("find_page findet die Startseite", lambda: eq(main.find_page(stored, "")["title"], "Start"))
r.run("page_config liest site.layout",
      lambda: eq(main.page_config(stored, main.find_page(stored, ""))["layout"]["bar"]["height"], 72))

# ---- Seiten
r.run("Reiter-Seite ist gültig", lambda: main.validate_links(base([
    {"slug": "", "title": "Start", "type": "links"},
    {"slug": "team", "title": "Team", "type": "frames",
     "bookmarks": [{"name": "Wiki", "url": "https://wiki.example.com"}], "start": "0"}])))
r.run("Reiter-Seite verliert Container", lambda: eq("sections" in main.validate_links(base([
    {"slug": "", "title": "Start", "type": "links"},
    {"slug": "t", "title": "T", "type": "frames", "sections": [{"title": "X"}]}]))["pages"][1], False))
r.run("unbekannte Seitenart wird abgelehnt", lambda: raises(lambda: main.validate_links(base([
    {"slug": "", "title": "Start", "type": "zauber"}])), "Seitenart"))
r.run("eingebaute Seite braucht bekannte Ansicht", lambda: raises(lambda: main.validate_links(base([
    {"slug": "", "title": "Start", "type": "links"},
    {"slug": "x", "title": "X", "type": "builtin", "view": "gibtsnicht"}])), "built-in view"))
r.run("Seite ohne Titel wird abgelehnt", lambda: raises(lambda: main.validate_links(base([
    {"slug": "", "title": "", "type": "links"}])), "Titel"))
r.run("doppelte Adresse wird abgelehnt", lambda: raises(lambda: main.validate_links(base([
    {"slug": "", "title": "Start", "type": "links"},
    {"slug": "a", "title": "A", "type": "links"},
    {"slug": "a", "title": "B", "type": "links"}])), "doppelt"))
r.run("reservierte Adresse wird abgelehnt", lambda: raises(lambda: main.validate_links(base([
    {"slug": "", "title": "Start", "type": "links"},
    {"slug": "api", "title": "API", "type": "links"}])), "Ungültige Seiten-Adresse"))
r.run("Adresse mit Schrägstrich wird abgelehnt", lambda: raises(lambda: main.validate_links(base([
    {"slug": "", "title": "Start", "type": "links"},
    {"slug": "a/b", "title": "AB", "type": "links"}])), "Ungültige Seiten-Adresse"))
r.run("Startseite darf nicht fehlen", lambda: raises(lambda: main.validate_links(base([
    {"slug": "news", "title": "News", "type": "builtin", "view": "news"}])), "Startseite"))
r.run("leere Seitenliste wird abgelehnt",
      lambda: raises(lambda: main.validate_links(base([])), "mindestens eine Seite"))
r.run("Container im Wurzelobjekt werden abgelehnt",
      lambda: raises(lambda: main.validate_links({**base(), "sections": []}), "gehören zu einer Seite"))

# ---- Ordner in der Navigation
def mit_ordner(kinder):
    return base([{"slug": "", "title": "Start", "type": "links"},
                 {"title": "Kunden", "type": "folder", "children": kinder}])


r.run("Ordner mit Seiten ist gültig",
      lambda: main.validate_links(mit_ordner([{"slug": "a", "title": "A", "type": "links"}])))
r.run("leerer Ordner ist erlaubt (er wird erst befüllt)", lambda: main.validate_links(mit_ordner([])))
r.run("Ordner in Ordner wird abgelehnt", lambda: raises(lambda: main.validate_links(
    mit_ordner([{"title": "Tiefer", "type": "folder", "children": []}])), "keine Ordner enthalten"))
r.run("Startseite darf nicht in einen Ordner", lambda: raises(lambda: main.validate_links(base([
    {"slug": "x", "title": "X", "type": "links"},
    {"title": "F", "type": "folder", "children": [{"slug": "", "title": "Start", "type": "links"}]}])),
    "nicht in einen Ordner"))
r.run("Ordner verliert Adresse und Inhalt", lambda: eq(
    [k in main.validate_links(mit_ordner([]))["pages"][1] for k in ("slug", "sections", "bookmarks")],
    [False, False, False]))
r.run("doppelte Adresse quer über Ordner wird erkannt", lambda: raises(lambda: main.validate_links(base([
    {"slug": "", "title": "Start", "type": "links"},
    {"slug": "a", "title": "A", "type": "links"},
    {"title": "F", "type": "folder", "children": [{"slug": "a", "title": "A2", "type": "links"}]}])),
    "doppelt"))
r.run("find_page findet eine Seite im Ordner", lambda: eq(
    main.find_page(mit_ordner([{"slug": "a", "title": "A", "type": "links"}]), "a")["title"], "A"))
# nav_pages fragt has_role, und das schlägt in TinySesam gegen die Datenbank nach.
# Für diese beiden Prüfungen zählt nur die Rollenliste des Testnutzers.
_echtes_has_role = main.has_role
main.has_role = lambda user, role: role in user["roles"]
try:
    r.run("Ordner ohne Kinder verschwindet für Nutzer ohne Rechte", lambda: eq(
        [p["title"] for p in main.nav_pages(mit_ordner([]), {"roles": [], "is_admin": 0})], ["Start"]))
    r.run("Administrator sieht den leeren Ordner", lambda: eq(
        [p["title"] for p in main.nav_pages(mit_ordner([]), {"roles": [main.ADMIN_ROLE], "is_admin": 0})],
        ["Start", "Kunden"]))
    r.run("Seiten im Ordner erscheinen als Untermenü", lambda: eq(
        [(p["title"], p.get("folder", False)) for p in main.nav_pages(
            mit_ordner([{"slug": "a", "title": "A", "type": "links"}]), {"roles": [], "is_admin": 0})],
        [("Start", False), ("Kunden", True)]))
finally:
    main.has_role = _echtes_has_role

# ---- Adressen dürfen fehlen (Beschriftung statt Link)
r.run("Seite ohne Adresse ist erlaubt", lambda: main.validate_links(base([
    {"slug": "", "title": "Start", "type": "links"},
    {"title": "Bald mehr", "type": "links"}])))
r.run("sie taucht nicht in der Zielauswahl auf", lambda: eq(
    [p["title"] for p in main.flat_pages(base([
        {"slug": "", "title": "Start", "type": "links"},
        {"title": "Bald mehr", "type": "links"}]), {"roles": [], "is_admin": 0})],
    ["Start"]))
r.run("sie hat keine Route", lambda: eq(main.find_page(base([
    {"slug": "", "title": "Start", "type": "links"},
    {"title": "Bald mehr", "type": "links"}]), "bald-mehr"), None))
r.run("die Startseite (leere Adresse) bleibt unterscheidbar", lambda: eq(
    main.find_page(base([{"slug": "", "title": "Start", "type": "links"},
                         {"title": "X", "type": "links"}]), "")["title"], "Start"))
r.run("zwei Seiten ohne Adresse sind kein Konflikt", lambda: main.validate_links(base([
    {"slug": "", "title": "Start", "type": "links"},
    {"title": "A", "type": "links"}, {"title": "B", "type": "links"}])))
r.run("eine eingebaute Seite braucht dagegen eine Adresse", lambda: raises(
    lambda: main.validate_links(base([{"slug": "", "title": "Start", "type": "links"},
                                      {"title": "News", "type": "builtin", "view": "news"}])),
    "braucht eine Adresse"))

def marks(items):
    return base([{"slug": "", "title": "Start", "type": "links", "bookmarks": items}])


r.run("Lesezeichen ohne Adresse ist erlaubt", lambda: main.validate_links(marks([{"name": "Trenner"}])))
r.run("leere Adresse wird nicht gespeichert", lambda: eq(
    "url" in main.validate_links(marks([{"name": "T", "url": ""}]))["pages"][0]["bookmarks"][0], False))
r.run("fremdes Schema bleibt auch dort verboten", lambda: raises(
    lambda: main.validate_links(marks([{"name": "T", "url": "javascript:1"}])), "nicht erlaubt"))
# Der Export schreibt das Browser-Format; ein Eintrag ohne Adresse hat dort keinen Platz.
# Geprüft wird die Ausgabe, nicht die Signatur.
def export_html():
    class FakeRequest:
        cookies = {}
        headers = {}

    echt_admin, echt_load = main.require_admin, main.load_links
    main.require_admin = lambda request: {"username": "t", "roles": [main.ADMIN_ROLE], "is_admin": 0}
    main.load_links = lambda: marks([{"name": "Trenner"}, {"name": "Wiki", "url": "https://wiki.example.com"}])
    try:
        return main.api_bookmarks_export(FakeRequest(), page="").body.decode()
    finally:
        main.require_admin, main.load_links = echt_admin, echt_load


r.run("Export enthält das Lesezeichen mit Adresse", lambda: eq("wiki.example.com" in export_html(), True))
r.run("Export überspringt das ohne Adresse", lambda: eq("Trenner" in export_html(), False))

# ---- Verschachtelung
r.run("drei Ebenen sind erlaubt", lambda: main.validate_links(nest(3)))
r.run("vier Ebenen sind erlaubt (dreimal verschachtelt)", lambda: main.validate_links(nest(4)))
r.run("fünf Ebenen werden abgelehnt", lambda: raises(lambda: main.validate_links(nest(5)), "tief verschachtelt"))

# ---- Einträge und Adressen
r.run("Eintrag ohne Adresse ist erlaubt", lambda: main.validate_links(linkpage([{"name": "Nur Text"}])))
r.run("Untereintrag ohne Adresse ist erlaubt",
      lambda: main.validate_links(linkpage([{"name": "A", "children": [{"name": "B"}]}])))
r.run("fehlendes Schema wird ergänzt", lambda: eq(
    main.validate_links(linkpage([{"name": "A", "url": "a.example.com"}]))
    ["pages"][0]["sections"][0]["groups"][0]["links"][0]["url"], "https://a.example.com"))
r.run("javascript: wird abgelehnt", lambda: raises(
    lambda: main.validate_links(linkpage([{"name": "A", "url": "javascript:alert(1)"}])), "nicht erlaubt"))
r.run("data: wird abgelehnt", lambda: raises(
    lambda: main.validate_links(linkpage([{"name": "A", "url": "data:text/html,x"}])), "nicht erlaubt"))

# ---- site
r.run("Größen werden gegen ihre Grenzen geprüft", lambda: raises(lambda: main.validate_links(
    base(site={"title": "T", "layout": {"bar": {"height": 9999}}})), "zwischen"))
r.run("site ohne Titel wird abgelehnt", lambda: raises(lambda: main.validate_links(base(site={})), "Titel"))

# ---- Rollen: ein lokaler Administrator erbt KEINE Rollen
r.run("has_role prüft nur die OIDC-Rolle",
      lambda: eq(main.has_role({"roles": [], "is_admin": 1}, main.ADMIN_ROLE), False))

# ---- File names from requests and links.json stay in their folder (CodeQL py/path-injection)
main.BG_DIR.mkdir(parents=True, exist_ok=True)
main.ICONS_DIR.mkdir(parents=True, exist_ok=True)
(main.BG_DIR / "wald.jpg").write_bytes(b"x")
(main.BG_DIR / "logo.svg").write_bytes(b"<svg/>")
(main.BG_DIR / "raus.jpg").symlink_to(data_dir / "links.json")
(main.BG_DIR / "ordner").mkdir()
r.run("file_in: plain name gives the file in the folder",
      lambda: eq(main.file_in(main.BG_DIR, "wald.jpg"), Path(main.BG_DIR / "wald.jpg").resolve()))
r.run("file_in: separators, . and .., empty, NUL and non-strings give None",
      lambda: eq([main.file_in(main.BG_DIR, n) for n in ("..", ".", "", "a/b", "../links.json", "x\0y", None, 3)],
                 [None] * 8))
r.run("file_in: a link leading out of the folder gives None", lambda: eq(main.file_in(main.BG_DIR, "raus.jpg"), None))
r.run("page background '..' is refused (the folder above exists, but it is no image)", lambda: raises(
    lambda: main.validate_links(base([{"slug": "", "title": "Start", "type": "links", "backgrounds": [".."]}])),
    "Hintergrundbild"))
r.run("page background that is a folder is refused", lambda: raises(
    lambda: main.validate_links(base([{"slug": "", "title": "Start", "type": "links", "backgrounds": ["ordner"]}])),
    "Hintergrundbild"))
r.run("page background that links out of the folder is refused", lambda: raises(
    lambda: main.validate_links(base([{"slug": "", "title": "Start", "type": "links", "backgrounds": ["raus.jpg"]}])),
    "Hintergrundbild"))
r.run("page background that exists is accepted", lambda: eq(main.validate_links(base([
    {"slug": "", "title": "Start", "type": "links", "backgrounds": ["wald.jpg"]}]))["pages"][0]["backgrounds"], ["wald.jpg"]))
r.run("icon_url does not look outside the icon folder",
      lambda: eq(main.icon_url("../backgrounds/logo"), None))


def bg_delete(name):
    class FakeRequest:
        cookies = {}
        headers = {}
    echt = main.require_admin, main.require_csrf
    main.require_admin = lambda request: {"username": "t", "roles": [main.ADMIN_ROLE], "is_admin": 0}
    main.require_csrf = lambda request: None
    try:
        return main.api_bg_delete(FakeRequest(), name)
    finally:
        main.require_admin, main.require_csrf = echt


r.run("deleting background '.' or a folder is 404, both stay",
      lambda: (raises(lambda: bg_delete("."), "Nicht gefunden"), raises(lambda: bg_delete("ordner"), "Nicht gefunden"),
               eq((main.BG_DIR / "ordner").is_dir(), True)))

shutil.rmtree(data_dir, ignore_errors=True)
sys.exit(r.done())
