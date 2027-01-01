"""Browser-Test über das DevTools-Protokoll (CDP): prüft, was der Nutzer wirklich sieht.

Startet die Anwendung selbst (frisches Datenverzeichnis, gefälschte Anmeldung) und fährt
headless Chrome dagegen, über den gemeinsamen Treiber des Kits (`_kit/browser.py`): Chrome über eine
Pipe, Warten auf einen Zustand statt fester Pausen, eine rote Wartezeit nennt, wo die Seite stand, und
hinterlässt eine Spur (`BROWSER_TRAIL_DIR`). Ohne Chrome wird die Suite übersprungen, nicht rot.
"""
from __future__ import annotations

import asyncio
import json
import os
import shutil
import sys
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _harness import Report, Server, find_chrome  # noqa: E402
from _kit import browser, hygiene  # noqa: E402

CHROME = find_chrome()
if not CHROME:
    print("skip test_browser: kein Chrome gefunden")
    sys.exit(0)

r = Report("Browser-Test — Oberfläche")

# Jeder CSP-Verstoß jeder Seite landet in window.__csp. Über CDP eingespielt, nicht per <script> — die
# CSP selbst gilt für diesen Sammler nicht, er sieht also auch, was sie blockt.
CSP_SAMMLER = """
  window.__csp = [];
  document.addEventListener('securitypolicyviolation', e => window.__csp.push(
    location.pathname + ': ' + e.effectiveDirective + ' ' + (e.blockedURI || 'inline') +
    (e.sample ? ' «' + e.sample.slice(0, 40) + '»' : '')));
"""


# Kein CSS-Übergang mehr unterwegs: was danach gemessen wird (Farben, Maße), ist der Endzustand und nicht ein Zwischenwert.
RUHIG = "document.getAnimations().every(a => !(a instanceof CSSTransition))"


async def csp_ernten(page) -> list[str]:
    """Verstöße der aktuellen Seite abholen (der Sammler steckt seit addScriptToEvaluateOnNewDocument in jeder)."""
    try:
        neu = await page.js("(window.__csp || []).splice(0)") or []
    except AssertionError:
        neu = []
    page.csp.extend(neu)
    return neu


async def goto(page, url: str) -> None:
    """Seite neu öffnen und warten, bis sie fertig ist: vollständiges Dokument, dann keine Anfrage mehr unterwegs
    (die Oberfläche baut sich aus fetch()-Antworten auf)."""
    await csp_ernten(page)   # auch was die alte Seite nach dem letzten Blick noch meldete
    await page.open(url)
    await page.idle()


async def bis(page, js: str, frist: float = 5.0) -> bool:
    """Wartet, bis `js` wahr ist, höchstens `frist` Sekunden, und sagt ja oder nein (statt die Suite abzubrechen).
    Für Zustände, die eine CSS-Transition oder ein Neuaufbau erst herstellt."""
    try:
        await page.until(js, limit=frist)
        return True
    except AssertionError:
        return False


def pruefe_chrome_wahl() -> None:
    """B-1: `CHROME` must win over the name lookup (CI points it at setup-chrome's fresh Chrome), and a wrong path
    must stop the suite instead of silently falling back to the cold preinstalled Chrome. The kit's own tests cover
    the wrong path only (tests/test_browser_harness.py, StartAndChoice); the precedence is checked here."""
    gewaehlt = browser.find_chrome({"CHROME": sys.executable, "PATH": "/usr/bin"})
    try:
        browser.find_chrome({"CHROME": "/nonexistent/chrome-b1", "PATH": "/usr/bin"})
        falsch = "kein Abbruch"
    except RuntimeError as exc:
        falsch = str(exc)
    r.check("Chrome-Wahl: CHROME geht vor, ein falscher Pfad bricht ab (B-1)",
            gewaehlt == sys.executable and "/nonexistent/chrome-b1" in falsch,
            f"gewählt {gewaehlt}, falscher Pfad: {falsch}")


def pruefe_vorlesen() -> None:
    """B-1: the untimed read must cover the binary the timed start executes, not only a wrapper script in front of
    it (`google-chrome` is a 1 KB shell script). The kit has no test of this (repokit tests/ have no prewarm case)."""
    files = browser.chrome_files(CHROME)
    real = Path(CHROME).resolve()
    executed = real.parent / "chrome" if (real.parent / "chrome").is_file() else real
    r.check("Chrome-Start: Chromes Dateien vor dem Start gelesen (B-1)",
            bool(files) and Path(files[0]) == executed,
            f"gelesen ab {files[:1]}, ausgeführt wird {executed}")


async def run(base: str) -> None:
    async with browser.launch(CHROME) as b:
        page = await b.page(script=CSP_SAMMLER)
        page.csp = []   # CSP-Verstöße aller bisher besuchten Seiten
        await page.size(1400, 900)
        await goto(page, base + "/")

        # ---- Grundgerüst
        r.check("Startseite lädt", await page.js("!!document.querySelector('#tree')"))
        r.check("Titel steht in der Titelleiste",
                await page.js("document.querySelector('.brand-title').textContent") == "DashMyBoard")
        r.check("Titel ist nicht inline editierbar",
                await page.js("!document.querySelector('[data-edit=\"site-title\"]')"))
        r.check("Verschachtelungsgrenze kommt im Browser an", await page.js("window.GO_MAX_DEPTH") == 4)

        # ---- CSRF-Cookie: der Name, den TinySesam liest (seit 0.20 `__Host-…`)
        # Die Anwendung läuft hier mit den echten Cookie-Flags (Secure) und der echten
        # CSRF-Prüfung. Suchte das Bearbeiten-Skript das Cookie unter dem alten Namen,
        # endete jede Schreib-Anfrage weiter unten mit 403.
        r.check("CSRF-Cookie trägt das __Host-Präfix", await page.js(
            "document.cookie.split('; ').some(c => c.startsWith('__Host-tinysesam_csrf='))"),
            await page.js("document.cookie"))
        r.check("das Skript kennt den Cookie-Namen vom Server",
                await page.js("window.GO_CSRF_COOKIE") == "__Host-tinysesam_csrf")
        r.check("kein Cookie unter dem alten Namen ohne Präfix", await page.js(
            "!document.cookie.split('; ').some(c => c.startsWith('tinysesam_csrf='))"))
        # Gegenprobe: die Prüfung ist hier wirklich scharf, nicht abgeschaltet.
        ohne = await page.js("""
          fetch('/api/links', {method:'PUT', credentials:'same-origin',
            headers:{'Content-Type':'application/json','X-CSRF-Token':'falsch'},
            body:'{}'}).then(r => r.status)
        """)
        r.check("Schreiben mit falschem Token wird abgewiesen", ohne == 403, f"HTTP {ohne}")

        # ---- Rollen: Container mit role sind für Admins sichtbar
        r.check("rollenbeschränkter Container ist für Administratoren sichtbar",
                await page.js("[...document.querySelectorAll('.sec-head h2')]"
                              ".some(h => h.textContent === 'Infrastruktur')"))

        # ---- Bearbeiten-Modus: ein Schalter für beide Bereiche
        r.check("Bleistift steht in der Titelleiste",
                await page.js("!!document.querySelector('.who [data-edit-all]')"))
        await page.js("document.querySelector('[data-edit-all]').click()")
        await page.until("document.body.classList.contains('edit-content') && " + RUHIG)
        r.check("Inhalts-Modus an", await page.js("document.body.classList.contains('edit-content')"))
        r.check("Lesezeichen-Modus ebenfalls an",
                await page.js("document.body.classList.contains('edit-marks')"))
        r.check("Bleistift zeigt seinen Zustand",
                await page.js("document.querySelector('[data-edit-all]').getAttribute('aria-pressed')") == "true")
        # Nicht nur "hat einen Hintergrund": eine überschreibende Alt-Regel färbte ihn im
        # selben Ton wie die Leiste, und der Zustand war praktisch unsichtbar.
        r.check("aktiver Bleistift hebt sich deutlich ab", await page.js(r"""
          (() => {
            const hell = c => { const [r,g,b] = c.match(/\d+/g).map(Number);
                                return 0.299*r + 0.587*g + 0.114*b; };
            const knopf = getComputedStyle(document.querySelector('[data-edit-all]')).backgroundColor;
            const leiste = getComputedStyle(document.querySelector('.topbar')).backgroundColor;
            return Math.abs(hell(knopf) - hell(leiste)) > 90;
          })()
        """))
        pad = await page.js("getComputedStyle(document.querySelector('.tile-row')).paddingLeft")
        r.check("Zeile greift über den Ziehgriff hinaus", pad == "20px", f"padding-left={pad}")
        r.check("Ziehgriff liegt innerhalb der Zeile",
                await page.js("getComputedStyle(document.querySelector('.tile-row > .drag-handle')).left") == "4px")
        r.check("Punkt links in der Zeile gehört zur Zeile", await page.js("""
          (() => { const b = document.querySelector('.tile-row').getBoundingClientRect();
                   const el = document.elementFromPoint(b.left + 6, b.top + b.height/2);
                   return !!el && !!el.closest('.tile-row'); })()
        """))
        r.check("Kachel zeichnet keinen zweiten Kasten", await page.js("""
          (() => { const t = document.querySelector('.tile');
                   return getComputedStyle(t).borderTopColor === 'rgba(0, 0, 0, 0)'; })()
        """))
        r.check("Akzentstrich des Containers bleibt stehen", await page.js("""
          (() => { const h = document.querySelector('.sec-head');
                   return getComputedStyle(h).marginLeft === '0px'; })()
        """))
        await page.js("document.querySelector('[data-edit-all]').click()")
        await page.until("!document.body.classList.contains('edit-content') && !document.body.classList.contains('edit-marks') && " + RUHIG)
        r.check("erneuter Klick beendet beide Bereiche", await page.js(
            "!document.body.classList.contains('edit-content') && "
            "!document.body.classList.contains('edit-marks')"))

        # ---- Kopfzeile rechts: rahmenlos, größere Symbole
        r.check("Symbolknöpfe haben keinen Rahmen",
                await page.js("getComputedStyle(document.querySelector('.iconbtn')).borderTopWidth") == "0px")
        r.check("Konto-Chip hat keinen Rahmen",
                await page.js("getComputedStyle(document.querySelector('.userbtn')).borderTopWidth") == "0px")
        r.check("kein schwebender Bleistift mehr", await page.js("!document.querySelector('.pencil')"))

        # ---- Kopier-Knopf schwebt, statt Text zu verdrängen
        r.check("Kopier-Knopf ist absolut positioniert",
                await page.js("getComputedStyle(document.querySelector('.copy')).position") == "absolute")

        # ---- Sonnen-Menü: nur Darstellung
        await page.js("document.querySelector('.menu [data-menu-btn]').click()")
        await page.until("!!document.querySelector('.menu.open') && " + RUHIG)
        r.check("Sonnen-Menü öffnet", await page.js("!!document.querySelector('.menu.open')"))
        r.check("Sonnen-Menü hat genau zwei Zeilen",
                await page.js("document.querySelectorAll('.menu-rows .menu-row').length") == 2)
        r.check("Einstellungen stehen nicht im Sonnen-Menü",
                await page.js("!document.querySelector('.menu-panel [data-act=\"page-design\"]')"))
        await page.js("document.body.click()")
        await page.until("!document.querySelector('.menu.open')")

        # ---- Zahnrad → Einstellungen
        await page.js("document.querySelector('.who > [data-act=\"page-design\"]').click()")
        await page.until("!!document.querySelector('.drawer') && " + RUHIG)
        r.check("Zahnrad öffnet die Einstellungen", await page.js("!!document.querySelector('.drawer')"))
        r.check("Schublade heißt „Einstellungen“",
                await page.js("document.querySelector('.drawer header h3').textContent") == "Einstellungen")
        tabs = await page.js("[...document.querySelectorAll('.tabs button')].map(b => b.textContent)")
        r.check("drei Reiter — Seiten stehen jetzt in der Navigation",
                tabs == ["Allgemein", "Hintergrund", "Transparenz"], str(tabs))

        # Die Schublade überdeckt nichts: die Seite wird als Ganzes verkleinert,
        # statt ihren Inhalt neu umzubrechen.
        r.check("Rumpf ist verkleinert, nicht eingerückt",
                await page.js("getComputedStyle(document.body).paddingRight") == "0px")
        r.check("Maßstab liegt an", await bis(page, r"""
          (() => { const t = getComputedStyle(document.getElementById('shell')).transform;
                   const m = t.match(/matrix\((\d?\.\d+)/);
                   return !!m && +m[1] > 0.5 && +m[1] < 1; })()
        """))
        r.check("Kopfzeile bleibt einzeilig", await page.js("""
          (() => { const bar = document.querySelector('.topbar');
                   return bar.getBoundingClientRect().height < 90; })()
        """))
        # Bündig, nicht bloß überlappungsfrei: eine übersehene Alt-Regel rückte die Leisten
        # zusätzlich ein — die Prüfung "gap >= 0" ließ das durchgehen.
        for sel, label in ((".topbar", "Titelleiste"), ("#bookmarks", "Lesezeichenleiste"), ("#tree", "Inhalt")):
            gap = await page.js(f"""
              (() => {{ const a = document.querySelector('{sel}').getBoundingClientRect();
                        const d = document.querySelector('.drawer').getBoundingClientRect();
                        return Math.round(d.left - a.right); }})()
            """)
            r.check(f"{label} endet bündig an der Schublade", 0 <= gap <= 2,
                    f"Abstand {gap}px (erwartet 0…2)")

        # Schublade schließen — die Seiten wohnen jetzt in der Navigation.
        await page.js("document.querySelector('[data-cancel]').click()")
        await page.until("!document.querySelector('.drawer')")

        # ---- Seitenverwaltung in der Navigation
        r.check("Navigation zeigt alle Seiten", await page.js(
            "[...document.querySelectorAll('#pagenav > .pagelink')].map(a => a.textContent.trim())")
            == ["Start", "News", "Status", "Live"])
        r.check("„+“ ist im Lesemodus unsichtbar",
                await page.js("!document.querySelector('.page-add')?.offsetParent"))

        await page.js("document.querySelector('[data-edit-all]').click()")
        await page.until("!!document.querySelector('.page-add')?.offsetParent && " + RUHIG)
        r.check("„+“ erscheint im Bearbeiten-Modus",
                await page.js("!!document.querySelector('.page-add')?.offsetParent"))
        r.check("Seiten sind ziehbar",
                await page.js("document.querySelector('#pagenav [data-ppath]').draggable"))
        r.check("jede Seite trägt einen Ziehgriff", await page.js("""
          [...document.querySelectorAll('#pagenav [data-ppath]')].every(el => {
            const vor = getComputedStyle(el, '::before');
            return vor.content.includes('⠿');
          })
        """))
        r.check("der Griff liegt links im Innenabstand", await page.js(
            "getComputedStyle(document.querySelector('#pagenav [data-ppath]')).paddingLeft") == "20px")
        r.check("Seitentitel brechen nicht um", await page.js(
            "getComputedStyle(document.querySelector('#pagenav .pagelink')).whiteSpace") == "nowrap")
        r.check("im Lesemodus gibt es keinen Griff", await page.js("""
          (() => { document.body.classList.remove('edit-content');
                   const vor = getComputedStyle(document.querySelector('#pagenav [data-ppath]'), '::before');
                   const ohne = vor.content === 'none' || !vor.content.includes('⠿');
                   document.body.classList.add('edit-content');
                   return ohne; })()
        """))

        # Gelieferte Seiten (Start, News, Status) bleiben unveränderlich
        await page.js("document.querySelectorAll('#pagenav > .pagelink')[1].click()")
        await page.until("!!document.querySelector('#toasts .toast')")
        r.check("eine gelieferte Seite öffnet keinen Dialog",
                await page.js("!document.querySelector('.modal')"))
        r.check("stattdessen erscheint eine Erklärung",
                await page.js("!!document.querySelector('#toasts .toast')"))
        r.check("und die Navigation bleibt stehen", await page.js("location.pathname") == "/")
        await page.js("document.querySelector('.toast-x').click()")
        await page.until("!document.querySelector('#toasts .toast')")

        # Eigene Seite anlegen — die lässt sich dann auch bearbeiten
        await page.js("document.querySelector('.page-add').click()")
        await page.until("document.querySelector('.modal h3')?.textContent === 'Neue Seite'")
        r.check("Dialog „Neue Seite“ öffnet",
                await page.js("document.querySelector('.modal h3')?.textContent") == "Neue Seite")
        r.check("the dialog offers markdown pages (switched on) with a text field", await page.js(
            "!!document.querySelector('.modal select option[value=markdown]') && !!document.querySelector('.modal textarea')"))
        await page.js("""
          (() => { const f = document.querySelectorAll('.modal input[type=text]');
                   f[0].value = 'Team'; f[1].value = 'team'; })()
        """)
        await page.js("document.querySelector('.modal .primary').click()")
        await page.until("[...document.querySelectorAll('#pagenav > .pagelink')].some(a => a.textContent.trim() === 'Team')")
        r.check("neue Seite steht in der Navigation", await page.js(
            "[...document.querySelectorAll('#pagenav > .pagelink')].some(a => a.textContent.trim() === 'Team')"))

        # Klick auf die eigene Seite öffnet ihren Dialog, statt zu navigieren
        await page.js("""
          [...document.querySelectorAll('#pagenav > .pagelink')]
            .find(a => a.textContent.trim() === 'Team').click()
        """)
        await page.until("(document.querySelector('.modal h3')?.textContent || '').startsWith('Seite: Team')")
        r.check("Klick öffnet den Dialog statt zu navigieren", await page.js("location.pathname") == "/")
        titel = await page.js("document.querySelector('.modal h3')?.textContent")
        r.check("es ist der Dialog dieser Seite", (titel or "").startswith("Seite: Team"), str(titel))
        await page.js("document.querySelector('[data-cancel]').click()")
        await page.until("!document.querySelector('.modal')")

        # Seite ohne Adresse: bleibt als Beschriftung stehen, ist kein Link
        await page.js("document.querySelector('.page-add').click()")
        await page.until("document.querySelector('.modal h3')?.textContent === 'Neue Seite'")
        await page.js("""
          (() => { const f = document.querySelectorAll('.modal input[type=text]');
                   f[0].value = 'Bald mehr'; f[1].value = ''; })()
        """)
        await page.js("document.querySelector('.modal .primary').click()")
        await page.until("[...document.querySelectorAll('#pagenav .pagelink')].some(e => e.textContent.trim() === 'Bald mehr')")
        r.check("Seite ohne Adresse wird angenommen", await page.js(
            "[...document.querySelectorAll('#pagenav .pagelink')].some(e => e.textContent.trim() === 'Bald mehr')"))
        r.check("und ist kein Link", await page.js("""
          (() => { const el = [...document.querySelectorAll('#pagenav .pagelink')]
                     .find(e => e.textContent.trim() === 'Bald mehr');
                   return el.tagName === 'SPAN' && el.classList.contains('pagelink-flat'); })()
        """))

        # Ordner anlegen
        await page.js("document.querySelector('.page-add').click()")
        await page.until("document.querySelector('.modal h3')?.textContent === 'Neue Seite'")
        r.check("Dialog „Neue Seite“ öffnet",
                await page.js("document.querySelector('.modal h3')?.textContent") == "Neue Seite")
        r.check("Ordner ist eine Art zur Auswahl", await page.js(
            "[...document.querySelectorAll('.modal select option')].some(o => o.value === 'folder')"))
        await page.js("""
          (() => { document.querySelector('.modal input[type=text]').value = 'Kunden';
                   document.querySelector('.modal select').value = 'folder'; })()
        """)
        await page.js("document.querySelector('.modal .primary').click()")
        await page.until("[...document.querySelectorAll('.pagefolder .pf-label')].some(e => e.textContent === 'Kunden')")
        r.check("Ordner steht in der Navigation", await page.js(
            "[...document.querySelectorAll('.pagefolder .pf-label')].some(e => e.textContent === 'Kunden')"))
        r.check("der Bearbeiten-Modus überlebt den Neuaufbau",
                await page.js("document.body.classList.contains('edit-content')"))
        await page.js("document.querySelector('[data-edit-all]').click()")
        await page.until("!document.body.classList.contains('edit-content')")
        r.check("für Nutzer bliebe der leere Ordner verborgen — für Admins nicht",
                await page.js("!!document.querySelector('.pagefolder')"))

        # ---- Lesezeichen ohne Adresse: Beschriftung, kein Link
        # Das Token unter dem Namen lesen, den der Server nennt — wie admin.js.
        csrf0 = ("document.cookie.split('; ').find(c => c.startsWith("
                 "window.GO_CSRF_COOKIE + '=')).split('=')[1]")
        status0 = await page.js("""
          (async () => {
            const m = await (await fetch('/api/links', {credentials:'same-origin'})).json();
            const start = m.pages.find(p => p.slug === '');
            start.bookmarks.push({name: 'Trenner'});
            const res = await fetch('/api/links', {method:'PUT', credentials:'same-origin',
              headers:{'Content-Type':'application/json','X-CSRF-Token': %s},
              body: JSON.stringify(m)});
            return res.status;
          })()
        """ % csrf0)
        r.check("Lesezeichen ohne Adresse wird gespeichert", status0 == 200, f"HTTP {status0}")

        await goto(page, base + "/")
        r.check("es steht in der Leiste, aber ohne Verweis", await page.js("""
          (() => { const el = [...document.querySelectorAll('#bookmarks .bm')]
                     .find(e => e.textContent.trim().endsWith('Trenner'));
                   return !!el && el.tagName === 'DIV' && el.classList.contains('bm-flat'); })()
        """))
        r.check("und der Export lässt es weg", await page.js("""
          fetch('/api/bookmarks/export?page=', {credentials:'same-origin'})
            .then(r => r.text()).then(t => !t.includes('Trenner'))
        """))

        # ---- Meldungen statt Browser-Kästen
        await page.js("window.goToast('Testfehler')")
        await page.until("!!document.querySelector('#toasts .toast')")
        r.check("Fehler erscheint als Einblendung", await page.js("!!document.querySelector('#toasts .toast')"))
        r.check("Einblendung lässt sich wegklicken", await page.js("""
          (() => { document.querySelector('.toast-x').click();
                   return !document.querySelector('#toasts .toast'); })()
        """))
        r.check("kein alert/confirm im Skript", await page.js("""
          fetch('/static/admin.js').then(r => r.text())
            .then(t => !/[^a-zA-Z]alert\\(/.test(t) && !/[^a-zA-Z]confirm\\(/.test(t))
        """))

        # ---- Reiter-Seite: Lesezeichen werden Reiter, Inhalt landet im Rahmen
        csrf = csrf0
        status = await page.js("""
          (async () => {
            const m = await (await fetch('/api/links', {credentials:'same-origin'})).json();
            const team = m.pages.find(p => p.slug === 'team');
            team.type = 'frames';          // im Dialog als Linktree angelegt
            delete team.sections;
            team.start = '0';
            team.bookmarks = [{name:'Erster', url:'%s/healthz'},
                              {name:'Zweiter', url:'%s/healthz?b=1'},
                              {name:'Ordner', children:[{name:'Wiki', url:'https://wiki.example.com:8443/x?y=1'}]}];
            const res = await fetch('/api/links', {method:'PUT', credentials:'same-origin',
              headers:{'Content-Type':'application/json','X-CSRF-Token': %s},
              body: JSON.stringify(m)});
            return res.status;
          })()
        """ % (base, base, csrf))
        r.check("Reiter speichern wird angenommen", status == 200, f"HTTP {status}")

        embed = await page.js(
            "fetch('/api/embeddable?url=' + encodeURIComponent('%s/healthz'),"
            "{credentials:'same-origin'}).then(r => r.json())" % base)
        r.check("Einbettbarkeit wird geprüft", embed and embed.get("embeddable") is True, str(embed))

        await goto(page, base + "/team")
        r.check("Reiterleiste ist markiert",
                await page.js("document.querySelector('#bookmarks').classList.contains('as-tabs')"))
        r.check("Bleistift steht auch auf Reiter-Seiten bereit",
                await page.js("!!document.querySelector('.who [data-edit-all]')"))
        await page.until("(document.getElementById('frame').src || '').endsWith('/healthz')")
        r.check("Startreiter ist geladen",
                (await page.js("document.getElementById('frame').src") or "").endswith("/healthz"))
        r.check("Rahmen ist sichtbar", await page.js("!document.getElementById('frame').hidden"))
        r.check("offener Reiter ist hervorgehoben",
                await page.js("document.querySelector('#bookmarks .bm.current .bm-label').textContent") == "Erster")

        await page.js("document.querySelectorAll('#bookmarks .bm-wrap a.bm')[1].click()")
        await page.until("location.hash === '#r=1'")
        r.check("Klick lädt in den Rahmen, statt zu navigieren",
                await page.js("location.pathname") == "/team")
        r.check("Fragment merkt sich den Reiter", await page.js("location.hash") == "#r=1")

        await goto(page, base + "/team#r=1")
        await page.until("(document.getElementById('frame').src || '').endsWith('?b=1')")
        r.check("nach dem Neuladen ist derselbe Reiter offen",
                (await page.js("document.getElementById('frame').src") or "").endswith("?b=1"))

        # ---- Eingebaute Seiten und Fehlerfall
        await goto(page, base + "/news")
        r.check("eingebaute Seite lädt", await page.js("!!document.querySelector('main')"))

        await goto(page, base + "/gibtsnicht")
        body = (await page.js("document.body.textContent")) or ""
        r.check("unbekannte Seite endet im Fehler", "404" in body or "nicht" in body.lower())

        # ---- Favicon an den AUSGELIEFERTEN Seiten (Kit 0.28, PO 2026-10-08: Favicon überall). Die Dateiprüfung in
        # test_repo.py sieht nur Vorlagen; hier zählt, was der Server schickt. Gemessen wird die ROHE Antwort per
        # fetch() mit den Cookies der Sitzung, nicht das DOM: Chrome verpackt JSON und Text für die Anzeige in eine
        # eigene HTML-Hülle mit <head>, und die hätte als „Seite ohne Favicon“ gezählt (Fehlalarm, 2026-10-08).
        host = urllib.request.urlparse(base).hostname or ""
        await goto(page, base + "/")
        for weg in ("/", "/news", "/live", "/demo", "/gibtsnicht"):
            antwort = await page.js(
                f"fetch({json.dumps(weg)}).then(async a => [a.headers.get('content-type') || '', await a.text()])")
            art, html = (antwort or ["", ""])
            if not art.startswith("text/html"):
                r.check(f"{weg} ist keine Webseite ({art.split(';')[0]}) — kein Favicon nötig", True)
                continue
            fav = hygiene.favicon_befunde_html(html, host)
            r.check(f"Favicon auf {weg} (eigener Ursprung)", not fav, " | ".join(fav))

        # ---- Content-Security-Policy der eigenen Seiten (DAST 2026-10-11, ZAP 10038). Gemessen am rohen Kopf per
        # fetch(), dazu die Wirkung: ein Skript ohne Nonce läuft nicht, und keine Seite verstößt selbst gegen die CSP.
        async def kopf(weg):
            return await page.js(f"fetch({json.dumps(weg)}).then(a => a.headers.get('content-security-policy') || '')")

        for weg in ("/", "/news", "/status", "/team", "/live", "/demo"):
            csp = await kopf(weg)
            teile = {t.strip().split(" ")[0]: t.strip() for t in csp.split(";") if t.strip()}
            r.check(f"CSP auf {weg}", "script-src" in teile and "style-src" in teile, csp or "kein Kopf")
            r.check(f"CSP auf {weg} ohne unsafe-inline/unsafe-eval",
                    "unsafe-inline" not in csp and "unsafe-eval" not in csp, csp)
            r.check(f"CSP auf {weg}: Skripte nur mit Nonce oder vom eigenen Ursprung",
                    teile.get("script-src", "").startswith("script-src 'self' 'nonce-"), teile.get("script-src", ""))
            r.check(f"CSP auf {weg} begrenzt Formulare, Basis und Objekte",
                    all(d in teile for d in ("form-action", "base-uri", "object-src", "frame-ancestors")), csp)
        r.check("/healthz (kein HTML) bleibt ohne CSP", await kopf("/healthz") == "")
        r.check("Linktree-Seite bettet nichts ein", "frame-src 'none'" in await kopf("/"))
        team_csp = await kopf("/team")
        r.check("Reiter-Seite erlaubt genau ihre Reiter-Ursprünge (auch aus Ordnern)",
                f"frame-src {base} https://wiki.example.com:8443;" in team_csp, team_csp)
        r.check("Abmelden darf zum Identitätsanbieter weiterleiten",
                "form-action 'self' https://id.example.com;" in team_csp, team_csp)
        nonce_a = (await kopf("/")).split("'nonce-")[1].split("'")[0]
        nonce_b = (await kopf("/")).split("'nonce-")[1].split("'")[0]
        r.check("jede Antwort hat ihren eigenen Nonce", nonce_a != nonce_b and len(nonce_a) >= 16)

        await goto(page, base + "/")
        r.check("Sektion bekommt ihre Akzentfarbe (ohne style=)", await page.js(
            "getComputedStyle(document.querySelector('.sec')).getPropertyValue('--accent').trim()") == "#b0566f")
        r.check("kein style=-Attribut im ausgelieferten HTML", await page.js(
            "fetch('/').then(a => a.text()).then(t => !/\\sstyle=/.test(t))"))
        await csp_ernten(page)
        fehler_vorher = len(page.errors)
        await page.js("""(() => { const s = document.createElement('script');
                                   s.textContent = 'window.__boom = 1'; document.head.append(s); })()""")
        await bis(page, "window.__csp.length > 0")   # der Verstoß kommt als Ereignis; fehlt er, schlägt der Check unten an
        geblockt = await csp_ernten(page)
        r.check("ein eingeschleustes Skript ohne Nonce läuft nicht",
                await page.js("window.__boom === undefined") and any("script-src" in v for v in geblockt),
                "; ".join(geblockt))
        page.csp = [v for v in page.csp if v not in geblockt]   # der Verstoß war bestellt
        page.errors[fehler_vorher:] = [e for e in page.errors[fehler_vorher:] if not e.startswith("security:")]   # ebenso

        await goto(page, base + "/status")
        r.check("Status-Balken haben ihre Breite", await page.js("""
          [...document.querySelectorAll('.meter i')].every(i => i.style.width === i.dataset.w + '%')
            && document.querySelectorAll('.meter i').length > 0"""))

        await goto(page, base + "/demo")
        hw = await page.js("fetch('/demo/hw').then(a => a.status)")
        r.check("/demo/hw liefert sein Fragment", hw == 200, f"HTTP {hw}")
        await bis(page, "document.querySelectorAll('.meters .meter > i').length === 3", 5)
        r.check("Demo: htmx lädt das Fragment und die Balken bekommen ihre Breite", await page.js("""
          (() => { const m = [...document.querySelectorAll('.meters .meter > i')];
                   return m.length === 3 && m.every(i => i.style.width === i.dataset.w + '%'); })()"""))
        r.check("Demo: htmx legt kein eigenes <style> an",
                await page.js("![...document.querySelectorAll('style')].some(s => s.textContent.includes('htmx-indicator'))"))
        # ---- M-2 (T-7): a markdown page shows a live widget, loaded and refreshed by HTMX
        await goto(page, base + "/live")
        r.check("markdown page: rendered from markdown in the page shell",
                await page.js("!!document.querySelector('#shell article[data-markdown] h1')"))
        r.check("markdown page: HTMX loads the widget fragment from /w/hardware/demo", await bis(
            page, "document.querySelectorAll('[data-widget=hardware] .meter > i').length === 3", 8))
        r.check("markdown page: the bars get their width after the swap (vars.js, no style=)", await page.js("""
          [...document.querySelectorAll('[data-widget=hardware] .meter > i')]
            .every(i => i.style.width === i.dataset.w + '%')"""))
        await page.js("window.__swaps = 0; document.body.addEventListener('htmx:afterSettle', () => window.__swaps++)")
        r.check("markdown page: the widget refreshes on its own (every 5s)", await bis(page, "window.__swaps >= 1", 12))
        r.check("markdown page: still one widget, refreshed in place",
                await page.js("document.querySelectorAll('[data-widget=hardware] .tiles').length") == 1)
        r.check("markdown page: no style= in the delivered HTML or fragment", await page.js(
            "Promise.all(['/live', '/w/hardware/demo'].map(w => fetch(w).then(a => a.text())))"
            ".then(ts => ts.every(t => !/\\sstyle=/.test(t)))"))
        r.check("markdown page: htmx adds no <style> of its own",
                await page.js("![...document.querySelectorAll('style')].some(s => s.textContent.includes('htmx-indicator'))"))

        # ---- rendered markdown has its own look (article.typeset), widgets keep theirs
        cs = ("(sel, prop) => { const e = document.querySelector(sel); return e ? getComputedStyle(e)[prop] : null; }")
        async def css(sel, prop):
            return await page.js(f"({cs})({sel!r}, {prop!r})")
        h2 = float((await css("article.typeset > h2", "fontSize") or "0").rstrip("px"))
        p_ = float((await css("article.typeset > p", "fontSize") or "0").rstrip("px"))
        r.check("markdown style: h2 is larger than a paragraph", h2 > p_ > 0, f"{h2} vs {p_}")
        r.check("markdown style: a table has a border and its own display",
                await css("article.typeset > table td", "borderTopWidth") == "1px"
                and await css("article.typeset > table", "overflowX") == "auto")
        r.check("markdown style: a code block scrolls instead of widening the page",
                await css("article.typeset > pre", "overflowX") == "auto")
        r.check("markdown style: inline code is monospace with a background",
                "mono" in (await css("article.typeset > p code", "fontFamily") or "").lower()
                and await css("article.typeset > p code", "backgroundColor") not in (None, "rgba(0, 0, 0, 0)"))
        r.check("markdown style: a quote has a left rule and the nested list is indented",
                await css("article.typeset > blockquote", "borderLeftWidth") == "3px"
                and float((await css("article.typeset > ul ul", "paddingLeft") or "0").rstrip("px")) > 0)
        r.check("markdown style: the widget block keeps the panel look (not restyled as prose)",
                await css("article.typeset > section[data-widget]", "borderTopWidth") == "1px"
                and await css("article.typeset > section[data-widget]", "maxWidth") == "none"
                and await css("article.typeset > section[data-widget]", "lineHeight")
                != await css("article.typeset > p", "lineHeight"))
        await page.js("document.querySelector('article.typeset > p').append(Object.assign(document.createElement('img'), {id: 'probe-img'}))")
        r.check("markdown style: images never exceed their box",
                await css("article.typeset > p #probe-img", "maxWidth") == "100%")

        await csp_ernten(page)
        r.check("keine Seite verstößt gegen ihre eigene CSP", not page.csp, "; ".join(page.csp[:5]))

        # ---- Abmelden: ein Formular (POST mit CSRF-Token), kein GET-Link
        # TinySesam meldet seit 0.20 per `POST /auth/logout` ab; ein GET von fremder
        # Seite fragt nur nach. Die Anmeldung ist hier gefälscht, deshalb zählt nur, dass
        # TinySesam den POST annimmt und auf `logout_redirect` weiterleitet — dass die
        # Sitzung danach wirklich weg ist, prüft test_sitzung.py mit echter Sitzung.
        await goto(page, base + "/")
        r.check("kein GET-Link zum Abmelden mehr",
                await page.js("!document.querySelector('a[href=\"/auth/logout\"]')"))
        r.check("Abmelden ist ein POST-Formular mit dem CSRF-Token des Cookies", await page.js("""
          (() => { const f = document.querySelector('form[action="/auth/logout"]');
                   if (!f || f.method !== 'post') return false;
                   const t = f.querySelector('input[name="_csrf"]').value;
                   return !!t && document.cookie.split('; ')
                     .includes(window.GO_CSRF_COOKIE + '=' + t); })()
        """))
        r.check("der Knopf steht im Konto-Menü",
                await page.js("!!document.querySelector('.menu-list form button[type=submit]')"))
        await page.js("document.querySelector('.userbtn').click()")
        await page.until("!!document.querySelector('.menu.open') && " + RUHIG)
        await page.js("document.querySelector('form[action=\"/auth/logout\"] button').click()")
        # Die Wartezeit überlebt die Navigation (page.until startet im neuen Dokument neu).
        await bis(page, "location.search === '?abgemeldet=1' && document.readyState === 'complete'", 5)
        r.check("Abmelden landet auf der Abgemeldet-Adresse",
                await page.js("location.pathname + location.search") == "/?abgemeldet=1",
                await page.js("location.href"))

        r.check("keine unbehandelten JavaScript-Fehler", not page.errors, "; ".join(page.errors[:3]))


pruefe_chrome_wahl()
pruefe_vorlesen()
with Server() as server:
    asyncio.run(run(server.url))

sys.exit(r.done())
