# Changelog

Alle nennenswerten Änderungen an diesem Projekt. Das Format folgt lose
[Keep a Changelog](https://keepachangelog.com/de/1.1.0/), die Versionen
[Semantic Versioning](https://semver.org/lang/de/).

## [Unveröffentlicht]

### Geändert

- Browser test: the shared browser kit is adopted (`repokit sync --browser`, kit 0.103.0). `tests/test_browser.py` drives Chrome
  through `tests/_kit/browser.py` (DevTools over a pipe instead of a port and the `websockets` library; a red wait names where
  the page stood and leaves a trail in `BROWSER_TRAIL_DIR`, which CI attaches as an artifact on red). The 32 fixed
  `asyncio.sleep` pauses wait for the real state instead (dialog open, toast shown, link in the navigation, frame loaded,
  transitions finished). The two checks of the own Chrome start (stderr trail, process state) are gone: the kit tests them
  itself (`tests/test_browser_harness.py`, `StartAndChoice`, in the repokit repo). `browser.pruefe_feste_pausen` runs in
  `tests/test_repo.py`. The `dev` extra (only `websockets`) is removed; install with `pip install -e .`.
- `UI_LANG` now defaults to `en` (English is the base language); the widget texts and the `/demo/hw` fragment no longer show
  German on an English page. Set `UI_LANG=de` for the German texts. (todo @d823ca)

### Entfernt

- Backlog diet: ideas without a user closed (multi-site, extra widgets, signing, Beszel source, E2E against a real provider).

### Hinzugefügt

- **Markdown look** (`article.typeset` in `style.css`): headings, paragraphs, nested lists, links, quotes, inline and block
  code (scrolls), tables, rules and images for rendered markdown, from the existing theme tokens (light and dark).
  Only the article's direct children are styled, so widget blocks keep their panel look. The sample page "Live" shows it.

- **Widget contract** (`app/dmb_contract.py`, M-2 T-8): `@widget(type, template=…, config=…, cache=…)` registers a
  widget in a plain dict `REGISTRY`; every config passes a Pydantic model, so a broken one is refused when the page is
  saved. A JSON page (`type: builtin`) and a markdown directive create the same `Instance`. Embeddable widgets answer as
  HTML fragments under `/w/{type}/{id}` with `Cache-Control: private, max-age=<cache>` (errors `no-store`); the
  fetch result is reused on the server for `cache` seconds.
- **Module switch `WIDGETS`** (default `links,frames,markdown,news,status,hardware`): only the named widgets are
  imported. A switched-off widget has no code in the process, its page type and `/w/` address do not exist, and with
  `markdown` off the markdown renderer is not even loaded. A typo stops the start.
- **Markdown pages** (page type `markdown`, M-2 T-5): rendered with markdown-it-py (raw HTML off, tables on). A
  `:::widget{type=… id=… every=…}` block becomes a section that HTMX loads from `/w/…` and refreshes. Images from a
  foreign origin are rendered as links (nothing is loaded from third parties). The page dialog offers the new kind with
  a text field. HTMX is loaded only on pages that hold a widget.
- **Attribute lists** (`app/attr_list.py`, M-2 T-10): the Python-Markdown `attr_list` syntax (`# Title {: #id .class }`,
  block list on the last line, inline after links, images and code) as a markdown-it-py rule — limited to `id`,
  `class`, `title` and `lang`.
- **Hardware widget** `/w/hardware/{id}` (M-2 T-6): CPU, memory, disk, load and uptime of one machine from Prometheus
  (node_exporter metrics; the server asks, the browser never sees the source) or sample values (`source=demo`).
- **Demo page „Live“** in the sample data (M-2 T-7): a markdown page whose hardware widget refreshes every 5 s.
- `UI_LANG` (`de` default, `en`): language of the widget texts; English is the base, German the translation
  (`app/i18n.py`).

### Geändert

- Pages run through the widget contract (M-2 T-9): link tree, tabs and markdown are page widgets, news and status are
  embeddable widgets that a built-in page wraps. Same JSON, same look; news and status can now also stand in a
  markdown page. The CSP code moved from `main.py` to `app/csp.py`.
- `w` and `demo` are reserved page addresses: `/demo` was always taken by the look demo, so a page with that address
  could never be opened.
- New dependencies, pinned with hashes in `app/requirements.txt`: `markdown-it-py`, `mdit-py-plugins` (with `mdurl`)
  and `pydantic` as a direct dependency (it came through FastAPI before).

- Dependabot: PyPI is now the only Python index of the `uv` entry in `/app` (`registries:` with `replaces-base: true`), the cause fix for the failing hash refresh (`unknown url type: '/pypi/<name>/json'`, blank index URL of the `git_source` credential; upstream dependabot-core#12260). Test in `tests/test_repo.py`. To be removed once the upstream fix is released.
- The Dependabot auto-merge and the nightly repeat run are thin callers of the reusable workflows in `Ollornog/repokit-workflows`, pinned to a commit SHA (kit 0.96.0). Dependabot raises that pin at once; the bump is merged by hand.
- Contact address is now mail@ollornog.de.

### Behoben

- ci: Dependabot pip jobs work again. The `registries:` block (PyPI as the only Python index) is removed: any
  configured registry switches on `reject-external-code`, and dependabot-core's pip file parser then aborts every
  job with `unexpected_external_code`, so no pip update PR was opened. Guard against dependabot-core#12260 dropped.
- Dependabot updates run without a human again. `tinysesam[oidc]` was pinned exactly (`==`) in `pyproject.toml` and `app/requirements.in`: the uv resolver then failed on every TinySesam release ("`tinysesam[oidc]==old` and `tinysesam==new` are unsatisfiable", "uv in /app" red 2026-11-20 to 12-04), and the bump PR was red because Dependabot lifts only `requirements.in`/`.txt`, not `pyproject.toml`. Both files now carry a floor (`>=`); the exact pin with hashes lives only in `app/requirements.txt`. `tests/test_repo.py` checks this (4 mutations red).
- Comments, tests and notes no longer name private infrastructure (a host or a private tool); wording is neutral. No behaviour change.
- CI: the `concurrency` group of `ci.yml` starts with `${{ github.workflow }}`. The nightly repeat run calls `ci.yml` and shares `github.ref` with the push run on `main`; with the bare `ci-<ref>` group it displaced that run.
- `httpx` is declared (`app/requirements.in`, `pyproject.toml`): `main.py` imports it, until now it came only through
  `tinysesam[oidc]`. Kit 0.73.0 checks unused dependencies in `scripts/check.sh`; `authlib` and `joserfc` stay as
  security floors with a reason in `.github/abhaengigkeiten.json`.

### Sicherheit

- Image: `python:3.15-slim` digest raised to Debian 13.8 and `apt-get upgrade` in the runtime stage. grype (kit 0.72.0
  image audit) found fixable High findings in libc, zlib and krb5 in the old digest (Debian 13.7).
- File names for backgrounds and icons (page settings, delete, icon lookup) go through `file_in`: the resolved path must
  sit directly in its folder and be a file. Before, a page could name `..`, a sub-folder or a link leading out as
  background, deleting a folder name ended in a 500, and `icon_url` checked paths outside the icon folder (CodeQL
  `py/path-injection`). Tests in `tests/test_data.py`, 7 mutations red.

### Geändert

- TinySesam raised from 0.25.6 to 0.32.0 (`pyproject.toml`, `app/requirements.in`, `app/requirements.txt`); the Dependabot
  hold on 0.31+ is lifted. No application code change was needed. **Existing installations:** 0.32.0 refuses a
  database below schema 26 — start this app once with TinySesam 0.30.x first (it migrates), then update; see
  TinySesam's `CHANGELOG.md`, "Upgrading from 0.30.x". API keys issued before are rejected after the update.
- Dependency group bump (fastapi 0.163.2, TinySesam 0.25.6, authlib 1.9.9, further transitive updates); the TinySesam
  pin in `pyproject.toml` follows `app/requirements.in` (the hygiene test requires both to match).
- Docs fast lane: a classifier job runs `scripts/_nur_text.sh`; on a text-only PR the image probe and the audit skip
  (a skipped job is a green check; the `if:` is the fail-safe form checked by the kit). Push, schedule and manual runs
  behave as before.

### Behoben — browser test: Chrome start on a cold CI runner (B-1)

- Cause of the rare „Chrome schrieb keinen DevTools-Port binnen 30 s“: the test ran the runner image's preinstalled
  `google-chrome` instead of the Chrome that `setup-chrome` had just unpacked, and on a fresh runner its files still sat
  cold on the image disk; Chrome faulted them in page by page (main process in state D, `folio_wait_bit_common`). The
  D-Bus „Could not parse server address“ lines are present in every start without a session bus and are not the cause.
- CI now passes `CHROME` (setup-chrome's `chrome-path`); `find_chrome()` honours it first and fails on a wrong path.
- `prewarm_chrome()` reads Chrome's binary, its siblings and linked libraries once before the timed start and prints
  the time; the 30 s limit is unchanged. An abort now also names load, free memory and state plus `wchan` of every
  Chrome process and thread. Repro (page cache dropped, disk at 30 read IOPS) red before, green after; mutation without
  the read is red again.

## [0.5.9] — 2026-11-15

### Geändert

Patch-Release der Release-Automatik nach Dependabot-Merges:

- ci: bump the klein group in /app with 10 updates (#134)
- ci: bump markdown-it-py in /.github/audit in the klein group (#133)

## [Unveröffentlicht]

### Hinzugefügt — Release-Automatik (Kit 0.45.0)

- A merged Dependabot PR that changes `app/Dockerfile`, `app/requirements.txt` or `app/requirements.in` now cuts a patch
  release by itself: the auto-merge dispatches `release.yml` (`automatik=vorbereiten`), `scripts/_release_automatik.py` opens the
  PR `release/v<version>` (version in `pyproject.toml`, the example pins and this changelog), the tag follows its merge,
  and the tag run opens the pin PR in the fleet repo after publishing (`fc-pin`, target from the variable `PIN_REPO`).

## [0.5.8] — 2026-11-14

### Sicherheit — opentelemetry-api 1.45.2

- opentelemetry-api 1.45.1 → **1.45.2** in the image lock (CVE-2026-126360; transitive via FastAPI). `audit` on `main`
  was red since 2026-11-14. No other package changed.

### Geändert — Dependabot hebt auch transitive Pakete

- Dependabot (`uv`, `/app`) now also bumps transitive packages (`allow: dependency-type: all`) and runs weekly instead
  of monthly. Until now a fixed transitive package only arrived as a security update through the pip ecosystem, whose
  regenerated lock drops the uv output (#131 red).

## [0.5.7] — 2026-11-13

### Geändert — TinySesam 0.25.5 (vorher 0.24.13): die Datenbank migriert auf Schema 16, nur vorwärts

- **Vor dem Update sichern**, mit der laufenden Fassung: `docker compose exec dashmyboard tinysesam backup --db
  /data/tinysesam.db /data/tinysesam-backup.db`. Beim ersten Start benennt TinySesam Tabellen, Spalten und
  Einstellungen ins Englische um (Schema 14 → 16). Ein Abbild bis 0.5.6 startet auf der migrierten Datei nicht mehr
  (`no such column: quelle`); der Rückweg ist der alte Tag plus `tinysesam restore … --ja` mit dem alten Abbild
  ([Zurück auf eine ältere Fassung](docs/configuration.md#going-back-to-an-older-version)).
- Gemessen an der Kopie einer echten Instanz-Datenbank (Schema 14): Migration mit gleicher Zeilenzahl je Tabelle,
  `integrity_check` ok, `/healthz` 200; das alte Abbild stirbt danach am Start, nach `restore` mit dem alten Abbild ist
  es gesund (Schema 14), und 0.5.7 migriert erneut sauber.
- Die Schlüsseldatei `tinysesam.db.key` gehört nicht zur Sicherung, muss aber mit: Eine Datenbank ohne ihren Schlüssel
  verhindert den Start („The key does not match the stored secrets“). Steht jetzt in der Doku.
- An der App ändert sich nichts: Sie nutzt keinen der in 0.25 umbenannten Namen (`ensure_csrf`, `csrf_cookie_name`,
  `router`, `require_user` und Co. sind unverändert). Der Abmelde-Parameter `?abgemeldet=1` gehört der App
  (`logout_redirect`), nicht TinySesam. Meldungen von TinySesam im Log sind jetzt Englisch.
- Löst den Dependabot-PR #127 (0.25.3) ab: Er hob nur `app/requirements.in`, `tests/test_repo.py` verlangt dieselbe
  Version in `pyproject.toml`.

### Geändert — Browser-Test nennt bei einem Chrome-Abbruch Zustand und stderr (B-1)

- „Chrome schrieb keinen DevTools-Port“ war zweimal rot (2026-09-23 in PR #17, 2026-11-13 in PR #129, je ein Bein der
  Matrix) und sagte nichts über die Ursache, weil Chromes stderr nach `/dev/null` ging. Jetzt landet stderr in einer
  Datei neben dem Profil; beide Abbruchwege nennen, ob Chrome noch läuft, und die letzten 20 Zeilen. Die Frist von 30 s
  bleibt bewusst (B-1: erst die Ursache). Eine Probe mit einem Prozess, der nur auf stderr schreibt, hält die Spur fest;
  Mutationen (stderr-Rest oder Zustand aus der Meldung entfernt) machen sie rot.

### Behoben — Dependabot konnte die Generalprobe-Ziele nicht heben

- `.github/generalprobe/` → `tools/generalprobe/`. Unter `.github/` darf Dependabot für docker-Dateien keinen PR anlegen
  („The request contains invalid or unauthorized changes“, belegt bei TinySesam am 2026-11-12 und einem weiteren Repo am
  2026-11-05). Hier lief es bisher nur nicht auf, weil kein Update anstand. `release.yml` liest von der neuen Stelle;
  `tests/test_repo.py` wird rot, wenn ein docker-Eintrag in `dependabot.yml` wieder nach `.github/` zeigt.

### Behoben — Dependabot `uv in /app` scheiterte an Python 3.12

- Der Kopf von `app/requirements.txt` nannte noch `--python-version 3.12`, `requires-python` verlangt seit dem Testkit
  mit 3.15 `>=3.13`. Dependabot löst mit dem Wert aus dem Kopf auf; tinysesam 0.25 verlangt Python ≥ 3.13, darum endete
  der Update-Lauf am 2026-11-12 mit „your requirements are unsatisfiable“, und kein PR entstand. Die Datei ist mit 3.13
  neu erzeugt (gleiche Pins). `tests/test_repo.py` hält den Kopf jetzt an der Untergrenze von `requires-python`.

## [0.5.6] — 2026-11-12

### Sicherheit — Abbild auf Python 3.15.2 (vorher 3.14.7)

- Basisabbild `python:3.14-slim@51dafde…` (3.14.7, CVE-2026-19445 und CVE-2026-115557) → `python:3.15-slim@65a65fc…`
  (3.15.2, neueste stabile Linie). Das Abbild trägt außerdem authlib 1.9.1 und certifi 2026.10.19 aus den früheren
  Böden. Gemessen mit syft 1.54.0 und grype 0.120.0 über die SBOM: v0.5.5 hatte 4 kritische und 21 hohe Funde, jetzt
  0 kritische und 2 hohe (nur `zlib1g` der Debian-Basis, in trixie-security behoben, noch nicht im Basisabbild).
- `uvicorn[standard]` → `uvicorn` plus `httptools` und `uvloop` (uvicorn nimmt beide von selbst, der Server verhält sich
  wie vorher). `[standard]` zog außerdem pyyaml, watchfiles, websockets und python-dotenv, die hier niemand nutzt;
  pyyaml 6.0.3 hat kein Wheel für CPython 3.15, der Abbild-Bau hätte es übersetzen müssen. pydantic 2.14.3 (core
  2.50.4), httptools 0.9.0, uvloop 0.23.0 und markupsafe 3.0.4 bringen ihre 3.15-Wheels mit.

### Geändert — Dependabot prüft das Basisabbild täglich

- Die Wartezeit (cooldown) des docker-Ökosystems zählt ab dem letzten Push des Tags auf Docker Hub. `python:3.x-slim`
  wird alle paar Tage neu gepusht; der Monatslauf fand jeden Kandidaten in der Wartezeit (2026-11-07: „Skipping tag
  3.15-slim / 3.14-slim due to cooldown period“), schloss PR #111 und behielt den alten Digest. Der `docker`-Eintrag
  läuft jetzt täglich, die drei Tage Wartezeit bleiben.

### Geändert — Testkit 0.40.0

- pre-push: Text-Schnellweg vor ci-local (reine Text-Änderung prüft nur die Hygiene), Auto-Merge-Vorlage mit
  `create-github-app-token` v3.3.0.

### Behoben — Browsertest wartet auf den Maßstab

- „Maßstab liegt an“ wartet bis zu 5 s auf die verkleinerte Seite statt fest 0,9 s; auf einem belasteten Runner
  lief die Transition noch (rot in PR #117 unter Python 3.15, ohne App-Änderung).

### Hinzugefügt — Bildschirmfotos (T-1)

- Start- und News-Seite als Bild in `docs/`, eingebunden in beide READMEs. Sie zeigen die Beispieldaten des
  Abbilds (`app/links.default.json`).

### Sicherheit — joserfc-Boden 1.7.6

- `joserfc>=1.7.6` als direkte Untergrenze (Abbild und `pyproject.toml`): 1.7.5 trägt CVE-2026-119284, das
  Schwachstellen-Tor (`audit`) war deshalb rot.

### Sicherheit — authlib-Boden 1.9.1

- `authlib>=1.9.1` als direkte Untergrenze (Abbild und `pyproject.toml`): 1.8.0 trug bekannte Lücken, das
  Schwachstellen-Tor (`audit`) war deshalb rot. tinysesam selbst verlangt nur `>=1.6.12`.

### Geändert — Python 3.13–3.15 (Testkit 0.37.0)

- Die Matrix fährt 3.13/3.14/3.15, `requires-python` ist `>=3.13` (die letzten drei stable Python-Reihen; 3.15.0 erschien am 2026-10-09).

### Geändert — Testkit 0.36.3: Text-Schnellweg, Textprüfung, Pins der Auto-Merge-Vorlage

- Ändert ein Stand nur Text von der Erlaubnisliste des Kits (`*.md` in der Wurzel, `docs/`, `backlog/`,
  `changelog.d/`), fährt `scripts/check.sh` nur `tests/test_repo.py` (Hygiene, Links, Anker, Frontmatter) statt der
  vollen Suite; die Pflicht-Checks laufen weiter und melden grün. Entscheidung: `scripts/_nur_text.sh`, im Zweifel
  volle Suite.
- Neue Prüfung auf tote Links und Anker sowie kaputtes Frontmatter in Markdown.
- Dependabot hebt `actions/create-github-app-token` hier nicht mehr (`ignore`): Den Pin besitzt die Vorlage, er
  kommt mit `repokit sync`. Vorher wurde jeder solche PR nie grün.
- Audit-Werkzeuge: certifi 2026.10.19 und uv 0.13.4 (PYSEC-2026-4320/-4321). Die Dependabot-PRs hoben je nur eines
  der beiden, der Pflicht-Check `audit` blieb auf jedem rot.
- certifi 2026.10.19 auch in `app/requirements.txt` (PYSEC-2026-4320).

### Geändert — Auto-Merge mit GitHub App (Kit 0.33.0)

- Veraltete Dependabot-Zweige (Branch-Schutz „aktuell“) zieht der Auto-Merge per App-Token und Rebase nach;
  gemergt wird mit dem App-Token, der Push startet die Workflows des Standardzweigs selbst. Ohne App unverändert.

### Geändert — Updates mergen selbst, auch Majors (PO 2026-10-11)

- **Generalprobe auf jedem PR:** `release.yml` läuft auch auf Pull Requests durch wie beim Tag,
  schiebt das Abbild (beide Plattformen) aber in eine Wegwerf-Registry auf dem Runner
  (`.github/generalprobe/`). Anmeldung und schiebender Bau laufen mit genau den Actions des Tags,
  ihre Updates nimmt damit ein Pflicht-Check ab.
- **Startprobe des Abbilds** (`scripts/_abbild_probe.sh`, Job `image`): bauen, als Nutzer 1000
  ohne Netz starten, HEALTHCHECK `healthy` und `/healthz` 200. Damit nehmen die Pflicht-Checks
  auch das Basis-Abbild und `app/requirements.txt` ab.
- **Dependabot-Auto-Merge aus der repokit-Vorlage (Kit 0.30.1):** mergt, sobald `CI`, `audit`
  und `Release` für genau diesen Kopf grün sind, auch Majors. Neu abgenommen: `uv`, `docker`,
  `docker_compose`. Von Hand bleiben nur fremde Commits und rote Läufe; dann steht ein Kommentar
  am PR.

## [0.5.5] — 2026-10-11

### Sicherheit

- **Content-Security-Policy auch für die eigenen Seiten** (DAST-Befund 2026-10-11, ZAP 10038 „CSP Header Not Set“
  auf `/`, `/demo`, `/news`, `/status`). Bisher trugen nur die TinySesam-Seiten unter `/auth/*` eine CSP. Jetzt
  setzt eine ASGI-Middleware auf jede HTML-Antwort ohne eigene CSP eine strikte Policy: Skripte und Stile kommen
  nur vom eigenen Ursprung oder mit dem Nonce der Antwort, `'unsafe-inline'` und `'unsafe-eval'` fehlen. Dazu
  `img-src 'self' data:`, `connect-src 'self'`, `base-uri 'none'`, `object-src 'none'` und `frame-ancestors 'self'`.
  `form-action` erlaubt `'self'` und den Identitätsanbieter, weil Chrome auch die Weiterleitung beim Abmelden prüft.
  `frame-src` nennt genau die Ursprünge der Reiter, die der Nutzer auf dieser Seite sieht, sonst `'none'`. Eine Liste
  aller Reiter würde im Kopf die Adressen rollenbeschränkter Seiten verraten.
- Dafür ist **kein `style=` mehr im Markup.** Akzentfarbe einer Sektion und Füllstand der Balken stehen als
  `data-accent` bzw. `data-w` am Element; das neue `static/vars.js` setzt sie über das CSSOM, auch nach jedem
  htmx-Austausch. Das erste Hintergrundbild steht im Nonce-`<style>` des Kopfes, die Demo-Abstände ebenso. htmx legt
  kein eigenes `<style>` mehr an (`includeIndicatorStyles: false`, dazu `allowEval: false`).
- **`/demo/hw` lieferte 500** (ZAP 90022/10023): Die Route las Rechnerwerte über `psutil`, das nie in den
  Abhängigkeiten stand. Sie liefert jetzt Beispielwerte. Eine öffentliche Seite ohne Anmeldung soll Last,
  Prozesszahl und Laufzeit des Hosts ohnehin nicht zeigen.

## [0.5.4] — 2026-10-11

### Sicherheit

- **TinySesam 0.24.12 → 0.24.13**: Die CSP der eingebauten Anmeldeseiten trägt `form-action` (DAST-Befund 2026-10-11).
  Kein Schema-Wechsel.

## [0.5.3] — 2026-10-11

### Geändert

- **TinySesam 0.23.0 → 0.24.12** (`pyproject.toml`, `app/requirements.in`, Hash-Lock). Am Code der App ändert sich
  nichts, 0.24 bricht die API nicht. Der erste Start hebt die Benutzer-DB auf Schema 14 (Tabelle `gate_link`) — vorher
  die Datenbank und ihren Schlüssel (`*.db.key`) sichern. Sichtbar: Die eingebauten Anmeldeseiten tragen ein
  eingebautes Favicon (0.24.7); dasselbe falsche Passwort zählt nur einmal als Fehlversuch (0.24.9).
- **Dependabot: der `pip`-Eintrag für `/` pflegt nur noch `pyproject.toml`** (`exclude-paths` für `app/**` und
  `.github/**`). Er hatte `app/requirements.txt` mitgelesen und beim Zeilen-Update Einträge verloren (#81, #85); die
  Datei erzeugt der `uv`-Eintrag ganz neu.
- **websockets 17.2** im Hash-Lock des Abbilds (`app/requirements.txt`), mit `uv pip compile` neu erzeugt. Dependabots
  Zeilen-Update (#81, #85) hatte die Datei beschädigt (Zeilen für `tinysesam` und `uvicorn` fehlten).

### Sicherheit

- **Untergrenze `jinja2>=3.1.6`** (`pyproject.toml`, `app/requirements.in`). Bisher erlaubte
  `>=3.1` Fassungen mit bekannten Lücken (`xmlattr`-XSS, Sandbox-Ausbrüche, behoben in 3.1.3 bis
  3.1.6). Das Abbild war nicht betroffen — sein Hash-Lock zog schon 3.1.6 —, wohl aber jede
  Installation aus `pyproject.toml`. Gefunden vom neuen Schwachstellen-Tor (Auflösung `boden`).

### Hinzugefügt — Schwachstellen-Tor (`audit.yml`)

Bis jetzt prüfte kein Lauf, ob eine Abhängigkeit eine bekannte Lücke hat: Dependabot meldet
höchstens, aber eine Meldung ist kein Tor. Der neue Workflow `audit` löst `pyproject.toml` samt
`dev`-Extra einmal in der neuesten und einmal in der niedrigsten erlaubten Fassung auf und prüft
beides mit `pip-audit --strict`, dazu den Hash-Lock des Abbilds (`app/requirements.txt`);
nächtlich zusätzlich, weil Advisories ohne Codeänderung erscheinen. Das Prüfwerkzeug liegt
gepinnt samt Hashes unter `.github/audit/` (`pip-audit`, `uv`) und wird von Dependabot
mitgepflegt. Ein Lauf, der nichts auflöst, ist rot. `audit` wird Pflicht-Check auf `main`.
Vorlage: das Tor aus C22.

### Geändert — Workflow-Rechte

- `release.yml`: getrennt in `pruefen` (nur Lesen: Versionsprüfung, Suite) und
  `veroeffentlichen` (Schreiben: Abbild, Release). Bisher galten `contents`/`packages: write` für
  den ganzen Lauf, also auch für `pip install` und die Suite. `setup-buildx-action` lädt seine
  Fassung nicht mehr aus dem Actions-Cache (`cache-binary: false`, zizmor `cache-poisoning`); der
  Digest gelangt über `env` statt per Ausdruck in den Shell-Text.
- `dependabot-auto-merge.yml`: Schreibrechte nur noch am Job, oben `permissions: {}`. Ausgelöst
  auch nach `audit`, damit ein Werkzeug-Update (`/.github/audit`) gemergt wird, wenn das Tor als
  Letztes fertig wird; der Nachlauf auf `main` fährt `audit.yml` mit.
- `release.yml`, Trockenlauf: Der Abbild-Tag kommt ohne `/` aus dem Ref. Auf einem Branch wie
  `ci/…` brach der Bau bisher mit „invalid reference format“ ab.

## [0.5.2] — 2026-10-07

### Geändert

- **TinySesam 0.20.1 → 0.23.0** (`pyproject.toml`, `app/requirements.in`, Hash-Lock). Am Code der App ändert
  sich nichts: Die in TinySesam 0.22.0 umbenannten Namen nutzt DashMyBoard nicht. Der erste Start hebt die
  Benutzer-DB auf Schema 13 — vorher die Datenbank und ihren Schlüssel (`*.db.key`) sichern. Ersetzt den
  Dependabot-PR #76, der nur den Lock hob und an der Gleichheitsprüfung von `pyproject.toml` und
  `app/requirements.in` scheiterte.

### Geändert — Tests

- Geteilte Testbasis auf repokit 0.27.1. `tests/test_repo.py` ruft die neue Prüfung
  `pruefe_parallel_worker`: Die Worker-Zahl paralleler Testläufe kommt aus `CI_KERNE`, nie aus
  einer Erkennung der Kerne (`nproc`, `cpu_count`, `-n auto`).

## [0.5.1] — 2026-09-27

Ein reines Basisabbild-Release: kein Funktionsunterschied, keine neue TinySesam-Fassung. Wer
aktuell bleiben will, hebt gefahrlos — ein Rollback auf v0.5.0 liest dieselbe Datenbank.

### Geändert — Docker-Basisabbild auf Python 3.14, per Digest gepinnt

- **`app/Dockerfile` läuft jetzt auf `python:3.14-slim`** (bisher 3.12) — die Matrix
  (`tests/_kit/python_matrix.json`) führt 3.12/3.13/3.14 schon länger, das ausgelieferte Abbild
  hinkte hinterher. `requires-python = ">=3.12"` bleibt unverändert (Untergrenze der Matrix).
- **Beide Bau-Stufen sind per Digest gepinnt**, nicht per Tag (`python:3.14-slim@sha256:…`) —
  wie in `TinySesam/Dockerfile` vorgemacht. Ein Tag zeigt heute hierhin und morgen woanders;
  zwei Bauläufe desselben Commits ergäben sonst verschiedene Abbilder. Hochziehen: `docker pull
  python:3.14-slim` (Digest in der Ausgabe), Dependabot pflegt den Pin über das schon
  konfigurierte `docker`-Ökosystem in `app/`.
  Bau der App auf dem gepinnten Digest: `pip install --require-hashes` durchläuft
  `app/requirements.txt` unverändert (der bestehende `uv`-Lock ist bereits `--universal`
  aufgelöst und enthält die `cp314`-Wheels); Abbild lokal gebaut und per Healthcheck (`/healthz`
  → 200) sowie vollem `scripts/check.sh` verifiziert.
- Der Aufräum-Schritt für das System-`pip` im Runtime-Abbild löscht jetzt `pip3.*` (Muster)
  statt der festen Version `pip3.12` — sonst griffe er nach jedem weiteren Versionssprung nicht
  mehr (derselbe Fund stand schon in TinySesams Historie, #74).

### Behoben — `.dockerignore` griff nie

- **Die Ignore-Liste liegt jetzt im Build-Kontext (`app/.dockerignore`).** Gebaut wird aus `./app`,
  Docker liest die Liste aber nur im Wurzelverzeichnis des Kontexts — die bisherige `.dockerignore`
  neben dem Repo war seit ihrer Einführung wirkungslos. Folgenlos nur, weil das Dockerfile jede Datei
  gezielt kopiert. Neuer Test: jeder Build-Kontext aus den Workflows hat seine `.dockerignore`
  (mit `.env` und `**/__pycache__`), und keine liegt außerhalb eines Kontexts.

### Geändert — Abhängigkeiten kommen mit Prüfsumme von PyPI

- **TinySesam wird nicht mehr über einen Git-Tag bezogen, sondern von PyPI** (`tinysesam[oidc]==0.20.1`).
  Ein Git-Tag lässt sich umhängen — und genau das ist am 2026-09-24 passiert: Eine
  Historienbereinigung im TinySesam-Repo setzte alle Tags auf neue Commits (Inhalt gleich). Der
  nächste Abbild-Bau hätte gezogen, was immer der Tag gerade meint. Eine Datei auf PyPI dagegen
  lässt sich nicht ersetzen.
- **Das Abbild installiert jetzt genau `app/requirements.txt`**: jede Abhängigkeit mit Version UND
  SHA-256-Prüfsumme, per `pip install --require-hashes`. Erzeugt wird die Datei mit
  `uv pip compile --universal --python-version 3.12 --generate-hashes` aus `app/requirements.in`
  (Befehl steht im Kopf). Weicht eine heruntergeladene Datei ab, bricht der Bau ab. Vorher
  standen im Dockerfile Bereiche wie `fastapi==0.141.*` — derselbe Bau konnte an zwei Tagen
  Verschiedenes ergeben.
- **Die Bau-Stufe braucht kein `git` mehr.**
- **Dependabot pflegt die Datei** über das `uv`-Ökosystem (hebt den Pin in `app/requirements.in`
  und erzeugt die Prüfsummen neu). Für TinySesam ist der `pip`-Eintrag ausgenommen, damit ein
  Sprung nicht zwei PRs erzeugt; die Zeile in `pyproject.toml` wird im selben PR nachgezogen —
  `tests/test_repo.py` meldet es, wenn nicht.
- Neue Hygiene-Prüfungen halten `pyproject.toml`, `app/requirements.in` und
  `app/requirements.txt` zusammen: gleiche Version und Extras, jede Zeile mit Prüfsumme, keine
  Git-Bezüge, Erzeugungsbefehl im Kopf, `--require-hashes` im Dockerfile.

## [0.5.0] — 2026-09-24

**Sicherheits-Update der Anmeldung: TinySesam v0.17.0 → v0.20.1.** Wer DashMyBoard betreibt, sollte
zügig heben — aber nicht blind: **Vor dem Update** (unten, im Abschnitt zu v0.20.0) die Datenbank
sichern; sie wandert auf Schema 10, und 0.4.0 kann sie danach nicht mehr lesen. Nach dem Update
ist jeder einmal abgemeldet, Abmelden ist ein POST-Formular.

### Geändert — TinySesam auf v0.20.1 (Sicherheits-Nachschlag, von v0.20.0)

Reiner Sicherheits-Nachschlag zu 0.20.0 in der Bibliothek selbst (Step-up und `/auth/pin`
nahmen einen API-Key als Ersatz für einen Faktor bzw. eine volle Sitzung — beides
vorbestehend, siehe TinySesam-`CHANGELOG.md` [0.20.1]). Für DashMyBoard ändert sich dadurch
nichts an der Laufzeit, nur eine Vereinfachung im eigenen Code:

- **`with_csrf()` nutzt jetzt `auth.ensure_csrf(request, response)`** statt den eigenen
  Nachbau aus `csrf_cookie_name` + `issue_csrf()` + händisch kopierter `Set-Cookie`-Zeile.
  Gleiches Verhalten (ein vorhandenes gültiges Token bleibt stehen), weniger Code. Die
  Bibliothek liefert das seit 0.20.1 fertig — vorher gab es nur `issue_csrf()` (würfelt immer
  neu) und `csrf_token()` (setzt kein Cookie). `render_page()` rendert nie eine Antwort, die
  an- oder abmeldet, darum passt hier die einfache Reihenfolge „erst `csrf_token()` für den
  Wert, danach `ensure_csrf()` auf der fertigen Antwort" (siehe TinySesam-README, „CSRF in
  your own pages").
- **`REQUIRED_API` verlangt jetzt `ensure_csrf`** statt `issue_csrf` und damit mindestens
  v0.20.1.
- **`current_user()` geprüft, nicht ersetzt:** TinySesam 0.20.1 bringt `auth.session_user()`
  für Stellen, die einen Faktor auf die Sitzung anwenden oder sie auffrischen/beenden — dort
  fällt `current_user()` sonst auf einen API-Key zurück. DashMyBoard ruft `current_user()`
  nur einmal (`index()`), um rein lesend zu entscheiden, ob es weiterleitet oder rendert; es
  wendet nirgends selbst einen Faktor an. Der API-Key-Fallback greift hier zusätzlich nie, weil
  DashMyBoard `apikey_enabled=False` setzt — kein Wechsel nötig.

### Geändert — TinySesam auf v0.20.0 (von v0.17.0)

Drei Sicherheits-Releases auf einmal (0.18.0, 0.19.0, 0.20.0). Anders als beim letzten Sprung
trifft diese Spanne DashMyBoard selbst: Sie verlangt eine neuere FastAPI, gibt dem CSRF-Cookie
einen neuen Namen und macht das Abmelden zu einem POST. Die Blocker aus den Audits zu LDAP und
SAML betreffen DashMyBoard nicht — hier meldet man sich nur über OIDC an.

**Vor dem Update:**

1. **Jeder ist einmal abgemeldet.** Sitzungs- und CSRF-Cookie heißen unter HTTPS jetzt
   `__Host-tinysesam_session` und `__Host-tinysesam_csrf`; die alten Cookies gelten nicht mehr.
   Weil `/` ohne Sitzung direkt zum Identity Provider leitet, ist das meist nur ein Umweg über
   dessen Anmeldung.
2. **Die Datenbank wandert beim ersten Start auf Schema 10**, und 0.4.0 kommt mit der migrierten
   Datei nicht mehr zurecht (nachgestellt: jede Sitzungsabfrage endet in
   `no such column: token`). Den alten Tag zurückzusetzen genügt für einen Rückweg also nicht.
   Wer ihn offenhalten will, sichert vorher `tinysesam.db` samt `-wal` und `-shm` bei
   **angehaltenem** Container — die
   TinySesam-Fassung in 0.4.0 bringt `tinysesam backup` noch nicht mit (ab jetzt liegt es im
   Abbild, siehe [Konfiguration](i18n/docs/configuration.de.md#sicherung)). Ohne Sicherung geht der
   Rückweg auch: die Datei löschen. Sie hält hier nur Sitzungen und die aus OIDC angelegten Konten;
   die Rolle kommt bei der nächsten Anmeldung wieder aus der Gruppe.
3. **OIDC:** TinySesam schickt jetzt immer PKCE (S256) mit und weist ID-Token ohne `exp` ab. Der
   Identity Provider muss beides können.
4. **Nach dem ersten Start:** Meldet das Log, die Datenbank sei für andere Konten lesbar (644),
   stammt die Datei noch aus einer älteren Fassung — neue legt TinySesam mit 0600 an, bestehende
   stellt es nicht um. Abhilfe: `docker compose exec dashmyboard chmod 600 /data/tinysesam.db`.

**Was sich in DashMyBoard ändert:**

- **Das CSRF-Cookie setzt TinySesam, nicht mehr die Anwendung.** `with_csrf` setzte es bisher selbst
  unter `auth.cfg.csrf_cookie`, und `admin.js` suchte es fest unter `tinysesam_csrf`. Unter 0.20
  hätte TinySesam dieses Cookie nie gelesen: Jede Änderung im Bearbeiten-Modus wäre mit 403
  geendet. Jetzt kommen Name und Cookie aus `auth.csrf_cookie_name` und `auth.issue_csrf`, und
  `admin.js` liest den Namen aus der Seite (`window.GO_CSRF_COOKIE`). Ein vorhandenes Token bleibt
  stehen, statt bei jedem Seitenaufruf neu gewürfelt zu werden — sonst liefe das Abmelde-Formular
  in einem zweiten offenen Tab ins Leere.
- **Abmelden ist ein Formular** (`POST /auth/logout` mit CSRF-Token) statt eines Links. TinySesam
  meldet über ein `GET` von fremder Seite nicht mehr ab, sondern fragt nach. Dafür bekommt jetzt
  jede angemeldete Seite das CSRF-Cookie, nicht nur die der Administratoren. Das Token berechtigt
  zu nichts: Die Schreib-Routen prüfen zuerst die Rolle.
- **Die CSRF-Prüfung schaut vor dem Token auf die Herkunft** (`Origin` bzw. `Sec-Fetch-Site`). Eine
  fremde Seite scheitert auch mit einem gültigen Token. Weil DashMyBoard `base_url` immer aus
  `BASE_URL` setzt, besteht auch ein Reverse-Proxy, der den Host umschreibt, die Prüfung.
- **Eine zu alte TinySesam-Fassung verweigert den Start** (`REQUIRED_API` neben
  `REQUIRED_CONFIG`), statt jede Seite mit 500 zu beantworten: Ohne `auth.csrf_cookie_name` kennt
  die Anwendung den Namen ihres CSRF-Cookies nicht.
- **FastAPI im Abbild auf 0.141** (von 0.115): TinySesam verlangt seit 0.19.0 `fastapi>=0.133.0`,
  mit dem alten Deckel wäre der Bau schon an der Auflösung gescheitert. Uvicorn im selben Zug auf
  0.53 (von 0.32) — die Fassung, mit der die Suite ohnehin läuft. `pyproject.toml` hebt den Boden
  auf `fastapi>=0.133.0`.

### Hinzugefügt — Sitzung, CSRF und Abmelden gegen das echte TinySesam

Keine der bisherigen Suiten hätte die Brüche oben bemerkt. `test_cookies.py` prüfte das Cookie,
das die Anwendung selbst setzte — also genau den Nachbau, nicht den Namen, den TinySesam liest. Der
Browser-Test schaltete über `tests/_fakeauth.py` die CSRF-Prüfung ab und nahm dem Cookie das
`Secure`-Flag (und damit das Präfix).

- **`tests/test_sitzung.py`** (neu) legt Konto und Sitzung über TinySesam selbst an, ohne
  gefälschten Nutzer: Schreiben mit Token, ohne Token, mit falschem Token, mit fremder Herkunft;
  ein Nutzer ohne Rolle mit gültigem Token; Abmelden per Formular, ohne Token, von fremder Seite,
  und dass die Sitzung danach in TinySesam wirklich beendet ist.
- **`test_cookies.py`** prüft die Flags unter `auth.csrf_cookie_name` an der Antwort einer echten
  Seite, dazu: kein Cookie unter dem alten Namen, ein vorhandenes Token bleibt stehen.
- **Der Browser-Test** fälscht nur noch den Nutzer. CSRF-Prüfung und Cookie-Flags sind echt; er
  prüft das `__Host-`-Präfix im Browser, weist ein falsches Token ab und meldet sich über das
  Formular ab. Gegengeprüft: Mit dem alten, fest eingetragenen Cookie-Namen in `admin.js` wird er
  rot.

### Behoben — `HTTPS_MODE=require` verhinderte den Start

Die Konfigurationsdoku und `.env.example` nannten `require` für direktes HTTPS. TinySesam kennt nur
`off`, `warn` und `force` und bricht bei jedem anderen Wert den Start ab — schon vor diesem Update.
Die Doku nennt jetzt die gültigen Werte und sagt dazu, dass DashMyBoard nicht selbst auf HTTPS
umleitet.

### Geändert — Python 3.12 ist die neue Untergrenze (Matrix 3.12 / 3.13 / 3.14)

`requires-python` steigt von `>=3.10` auf `>=3.12`, die CI fährt **3.12, 3.13, 3.14** statt
3.10 / 3.12 / 3.13.

Dahinter steht keine Zahl, sondern ein Fenster: **die letzten drei stable Minors**. Python 3.10
geht am 31.10.2026 EOL — eine Version, die niemand mehr fährt, ist eine Zusage ohne Deckung.
Die Obergrenze bleibt bewusst bei 3.14: 3.15 erscheint am 01.10.2026, kommt aber erst ins Gate,
wenn sie auch wirklich gelaufen ist.

Geführt wird die Matrix jetzt an **einer** Stelle (`repokit`, `tests/_kit/python_matrix.json`);
das CI-Abbild `ci-python-web` trägt dieselben drei Interpreter.

## [0.4.0] — 2026-09-20

Ein Wartungs-Release: neue TinySesam-Fassung, sonst unverändert. Es lohnt für jede Instanz, die
hinter einem Identity Provider hängt — die Spanne bringt unter anderem die Forward-Auth-Korrekturen,
die nonce-basierte CSP und Release-Artefakte mit signierter Herkunft.

### Geändert — TinySesam auf v0.17.0 (von v0.13.1)

Vier Minor-Versionen übersprungen. Betroffen ist DashMyBoard davon nicht: Es nutzt `router`,
`require_user`, `require_csrf`, `has_role` und `current_user` — alle fünf unverändert. Die
Brüche dieser Spanne lagen woanders (Endpunkte für E-Mail-Bestätigung und Einladung, keyword-only
gewordene Parameter an `require_role`), und nichts davon wird hier benutzt.

Mitgenommen wird unter anderem die Forward-Auth-Korrektur, die nonce-basierte CSP und die
signierten Release-Artefakte.

### Hinzugefügt — Backlog im Repo (`backlog/`)

Meilensteine, Aufgaben und **Entscheidungen** liegen als Markdown mit Frontmatter unter
`backlog/`, geprüft von der Testsuite (`python3 scripts/_backlog.py list|check|index`).
Drei bereits getroffene Entscheidungen sind als ADR nachgetragen: Abbild statt Paket,
eine Instanz je Mandant, Ordner sind keine Seiten. `TODO.md` verweist dorthin.

### Hinzugefügt — die Flags des CSRF-Cookies stehen unter Aufsicht

Die Anwendung setzt genau ein eigenes Cookie: das Double-Submit-Token für die Schreib-Routen
(`with_csrf`). Seine Flags standen im Code richtig, aber kein Test hielt sie fest — fiele `secure`
bei einem Refactor weg, ginge das Token künftig auch über `http://` und niemand hätte es gemerkt.
`tests/test_cookies.py` nagelt es fest: Secure, SameSite, Path, ein frisches Token je Aufruf, und
kein Cookie für Nicht-Administratoren.

Das Cookie ist **absichtlich nicht HttpOnly** — JavaScript muss es lesen, sonst funktioniert
Double-Submit nicht. Genau darum steht die Erwartung je Cookie und nicht als eine Regel für alle:
Ein pauschales „alle Cookies HttpOnly" hätte hier das einzige, korrekt gebaute Cookie angemeckert.
Der Test hält beide Richtungen fest, das Fehlen *und* das fälschliche Vorhandensein.

Parser und Prüfregel kommen aus dem geteilten Kit (`_kit/headers.py`, repokit 0.7.0); die Suite
braucht weder Client noch laufenden Server, weil `with_csrf()` die Response direkt entgegennimmt.

### Geändert — Kit auf repokit 0.7.0

`repokit sync` zieht `_kit/headers.py` nach (Security-Header und Cookie-Flags) und bringt die
Sperrlisten auf den Stand von 0.7.0.

### Geändert — einheitliches Layout der Doku-Unterseiten

`CONTRIBUTING`, `SECURITY` und die deutschen `i18n/`-Fassungen tragen den Sprachwechsler jetzt
direkt unter der Überschrift und das Logo rechtsbündig am Fuß der Seite — dasselbe Muster in allen
eigenen Repos. Die englische `CODE_OF_CONDUCT.md` bleibt davon unberührt und **pur**, damit GitHub
sie als Contributor Covenant erkennt und nicht als „Other".

### Geändert — Bildnachweis verweist direkt auf die Autorenseite

Der Flaticon-Link zeigt jetzt auf die Autorenseite (Iconjam) statt auf die Suchseite und öffnet in
neuem Tab; die Beschreibung ist präzisiert (Ei). Format wie in den übrigen Repos:
`Icon: … PNG Image by … - flaticon.com`.

### Hinzugefügt — Repo-Logo

- **`docs/logo.png`** im README-Kopf beider Sprachfassungen (Logo und Titel zentriert), mit
  Flaticon-Attribution (Iconjam). `flaticon.com` ist damit ein erlaubter Attributions-Host in der
  Hygiene (wie `contributor-covenant.org`).

### Hinzugefügt — Verhaltenskodex

- **`CODE_OF_CONDUCT.md`** (+ deutsche Fassung): der Contributor Covenant 2.1, Kontakt
  `dashmyboard-github@ollornog.de`. Er steht auf GitHubs *community profile checklist* und fehlte bisher.
  (`contributor-covenant.org` ist als Attributions-Verweis nun ein erlaubter Host in der Hygiene.)

### Geändert — die Testbasis ist geteilt, nicht mehr kopiert

Die allgemeinen Hygiene-Prüfungen, die Sperrlisten und der Rückstands-Check standen in jedem
Projekt als eigene Kopie — und liefen auseinander. Jetzt liegen sie unter `tests/_kit/` als
eingecheckte, geteilte Basis: die Regeln als reine Daten (`hygiene_policy.json`), die Prüfungen
als stdlib-only Funktionen. Sie werden erzeugt, nicht von Hand geschrieben.

**Es kommt nichts hinzu, was geladen werden müsste.** Kein pip-Paket, kein Submodul, kein Netz zur
Testzeit — `tests/_kit/` liegt in jedem `git clone`, jedem ZIP und jedem Release-Tarball. Käme der
Wächter, der „keine private Infrastruktur" erzwingt, selbst über das Netz, wäre er das Leck, das er
verhindern soll.

Diese Suite behält ihren sammelnden `r.check()`-Stil: die geteilten Prüfungen geben Listen von
Verstößen zurück, statt zu werfen, und passen darum auch in das `assert`-Idiom des
Schwesterprojekts. 139 Zeilen weg, 53 dazu.

### Hinzugefügt — belegte Standards werden jetzt maschinell erzwungen

Vier Regeln aus einer Standards-Recherche (mit Primärquellen) prüft die Hygiene-Suite jetzt selbst:
Actions per vollem **Commit-SHA** gepinnt (nicht per Tag; `.github/dependabot.yml` hält sie aktuell),
**`permissions:`** auf oberster Ebene jedes Workflows, **CHANGELOG-Kategorien** aus Keep a Changelog,
und **`README.de.md` folgt der Struktur von `README.md`** — GitHub wählt die README nach Ort aus,
nicht nach Sprache, eine Übersetzung veraltet also unbemerkt. Der Check fand sofort, dass der
Abschnitt „Bildschirmfotos" auf Deutsch fehlte; er ist ergänzt.

Dazu aktiviert: Private Vulnerability Reporting und Dependabot Security Updates.

### Behoben — die CI ignorierte `.ci-allow-dirty`

Der Rückstands-Check existierte fünffach. Der `pre-push`-Hook und `ci-local` lasen
`.ci-allow-dirty`; die CI prüfte rohes `git status --porcelain` und kannte die Datei nicht. Das
verbindliche Gate widersprach damit dem lokalen Netz. Hook und CI fahren jetzt dieselbe Datei,
`scripts/_residue_check.sh`.

### Behoben — der eigene Name stand auf der Sperrliste

Die Namens-Sperrliste enthielt den GitHub-Owner. Der ist aber ausdrücklich erlaubt: Repo-URL,
Copyright-Zeile und Impressumsadresse müssen ihn nennen dürfen. Hier fiel das nie auf, weil die
Identitäts-Maskierung die URL-Zeilen zufällig traf — im Schwesterprojekt, das ein Impressum und
eine Pages-Adresse hat, schlug er sofort an. Der Eintrag ist entfernt; eine Dienst-Subdomain
trifft weiterhin das Subdomain-Muster, die nackte Domain nicht.

### Geändert

- **`pre-push` fährt wieder einen einfachen `ci-local`-Lauf** statt `--full`. Der Doppellauf, der
  die Wiederholbarkeit beweist, gehört in die CI und vor den Release — nicht in die kurze Schleife
  vor jedem Push.
- **Der Hook rät nicht mehr zum falschen Befehl, wenn Docker nicht antwortet.** Er unterscheidet
  jetzt drei Fälle: die Gruppe `docker` fehlt wirklich (dann ist `usermod` richtig), nur die
  aktuelle Shell kennt sie noch nicht (dann genügt `sg docker -c '…'` — es fehlt kein Recht), oder
  der Daemon läuft nicht. Bisher riet er zu `docker info`, das alle drei Ursachen gleich
  beantwortet, und bot als Ausweg nur `--no-verify` an.
- **Der native Rückstands-Check kennt `.ci-allow-dirty`** und vergleicht zeilenweise gegen den
  Zustand *vor* dem Lauf, statt den Arbeitsbaum als Ganzes. Ein schon vorher schmutziger Baum gilt
  damit nicht mehr als Rückstand der Suite — dasselbe Verhalten wie in `ci-local`.
- **Vor dem Container-Lauf prüft der Hook, ob Docker erreichbar ist**, statt `ci-local` blind zu
  starten. Auf Feature-Branches bricht er dann ab (dort läuft keine CI), auf `main` fällt er auf
  den nativen Lauf zurück, weil die CI anschließend als Gate greift.

## [0.3.0] — 2026-07-10

### Hinzugefügt

- **Ziehgriff an jeder Seite** in der Navigation, sobald der Bearbeiten-Modus läuft — dasselbe
  Zeichen wie im Linktree, damit erkennbar ist, was sich schieben lässt.
- **Adressen dürfen leer bleiben.** Eine Seite ohne Adresse ist eine Beschriftung in der Leiste,
  ein Lesezeichen ohne Adresse bleibt in der Leiste stehen — beides nicht anklickbar, im
  Bearbeiten-Modus dennoch änderbar. So verhält es sich schon lange bei Einträgen im Linktree.
  Der Export ins Browser-Format lässt Lesezeichen ohne Adresse aus, dort haben sie keinen Platz.
  Der Unterschied zur Startseite bleibt eindeutig: **fehlender** Schlüssel heißt „keine Adresse",
  **leerer** Schlüssel heißt „Startseite".

## [0.2.0] — 2026-07-10

### Geändert

- **Seiten werden dort bearbeitet, wo sie stehen.** Die Verwaltung ist aus den Einstellungen in die
  Navigation gewandert: im Bearbeiten-Modus lassen sich Seiten waagerecht ziehen, per Klick im Dialog
  ändern und über „+“ anlegen. Gelieferte Seiten (Startseite, eingebaute Ansichten) bleiben
  unveränderlich und sagen das, statt einen Dialog zu öffnen.

### Sicherheit

- **Auth-Bibliothek auf v0.13.1.** Deren 0.12.0 hat das Selbst-Update ersatzlos entfernt: Die
  Zielversion war ein Einstellungswert, im Admin-Panel frei setzbar — wer eine Admin-Sitzung
  übernahm, konnte auf eine alte Fassung mit bekannter Lücke zurückschalten, dauerhaft über
  Neustarts hinweg.

### Hinzugefügt

- **Ein Release-Workflow.** Ein Tag prüft die Paketversion, fährt die Suite, baut ein mehrarchiges
  Container-Abbild nach GHCR und legt das Release an. **Kein `latest`**: genau ein Abbild-Tag,
  gleich dem Git-Tag.
- **`TODO.md`** — offen, erledigt und *entschieden* getrennt, damit Entscheidungen nicht alle drei
  Monate neu aufgerollt werden.
- **`.dockerignore`** — kleiner Kontext, sicherer Kontext.

- **Ordner als Seitenart.** Ein Ordner ist keine Seite, sondern ein Auswahlmenü in der Navigation;
  er trägt Seiten, hat selbst weder Adresse noch Inhalt und darf keine Ordner enthalten. Solange er
  leer ist, sehen ihn nur Administratoren — ein totes Menü hilft niemandem.

### Geändert

- **Ein Bleistift statt zwei.** Der schwebende Knopf im Inhalt und der in der Lesezeichenleiste
  sind entfallen; in der Titelleiste steht nun ein Schalter, der beide Bereiche zugleich öffnet.
  Getrennte Modi waren eine Unterscheidung ohne Nutzen.
- **Die Kopfzeile rechts trägt keine Rahmen mehr.** Symbole und Kontoname sind größer, die
  Abgrenzung übernimmt eine Fläche beim Überfahren. Der aktive Bleistift bleibt eingefärbt.

### Geändert

- **Das Container-Abbild ist mehrstufig** und trägt weder `pip` noch `git`. Wer im laufenden
  Container Code nachladen kann, hat gewonnen. Ein venv bringt sein eigenes `pip` mit; das wird
  eigens entfernt.
- **Die Einstellungen-Schublade verkleinert die Seite, statt sie umzubrechen.** Zuvor rückte der
  Rumpf um ihre Breite ein: die Kopfzeile brach in zwei Zeilen um, Container sprangen in eine
  Spalte, rechts blieb Leere. Jetzt wird der ganze Rumpf maßstäblich verkleinert (`transform:
  scale`), die Anordnung bleibt erhalten. Unter 900 px liegt die Schublade weiterhin darüber.
- **Der Hygiene-Test nennt keine Namen mehr.** Statt einer wörtlichen Verbotsliste prüft er
  generische Muster (Dienst-Subdomains, private Adressbereiche, Container-Nummern) und trägt die
  wenigen Eigennamen nur als Anfang ihrer SHA256-Summe. Eine Liste im Klartext hätte in einem
  öffentlichen Repo genau das veröffentlicht, was sie schützen soll. Für Dokumentation reservierte
  Werte (RFC 2606, RFC 5737) bleiben erlaubt — sonst ließe sich die Regel nicht erklären.

- **Der pre-push-Hook prüft auch im nativen Lauf auf Rückstände.** Den Vergleich macht sonst nur die
  Container-CI; wer ohne sie auf `main` pusht, bekam ihn nie — eine Suite, die Dateien liegen lässt,
  wäre erst in der entfernten CI aufgefallen.

- **Zwei Regeln aus der ersten Schubladen-Fassung entfernt.** Sie rückten Titelleiste,
  Lesezeichenleiste und Inhalt einzeln um die Breite der Schublade ein. Zusammen mit dem neuen
  Maßstab schob das die Seite ein zweites Mal — sichtbar als breiter Streifen neben den Leisten.
  Der Browser-Test verlangt jetzt **Bündigkeit** statt bloß „keine Überlappung"; genau diese
  Lücke hatte er durchgelassen.
- **Der Maßstab wird nach dem Umbruch neu gemessen.** Der verkleinerte Rumpf wird höher und holt
  damit oft erst die senkrechte Bildlaufleiste ins Fenster; die schmälert die nutzbare Breite, und
  die Seite ragte vier Pixel unter die Schublade.

### Entfernt

- Zwei Notbehelfe in `scripts/check.sh` (eigener Paket-Cache, Zurücksetzen einer Umgebungsvariablen).
  Sie umgingen Fehler des Container-Abbilds, die dort inzwischen behoben sind. Der Interpreter wird
  weiterhin explizit angegeben, weil `VIRTUAL_ENV` allein nicht genügt.

### Hinzugefügt

- `.ci-network` — steuert, ob die lokale Container-CI Netzzugang bekommt. Nötig, weil `check.sh` die
  gepinnte Auth-Bibliothek selbst installiert.

## [0.1.0] — 2026-07-10

Erster Stand des Codes. **Nie veröffentlicht** — kein Tag, kein Abbild; die erste Fassung, die man
installieren kann, ist 0.2.0.

### Hinzugefügt

- **Dashboard hinter Single Sign-On** (OIDC über TinySesam). Ohne Sitzung führt `/` direkt
  zum Anbieter; die Anmeldekarte erscheint nur nach dem Abmelden.
- **Seiten als Daten**: Startseite, weitere Linktree-Seiten, Reiter-Seiten mit eingebettetem
  Inhalt (`iframe`) und eingebaute Ansichten (News, Status). Anlegen, sortieren, löschen in
  der Oberfläche — kein Code nötig.
- **Bearbeiten auf der Seite**: Texte inline, Ziehen und Ablegen bis zu drei Verschachtelungs-
  ebenen, Dialoge für Adresse, Logo, Abzeichen, Rolle und Startzustand.
- **Lesezeichenleiste** je Seite, mit Ordnern, Import und Export im Browser-Format.
- **Drei Designs** (hell, ambient, dunkel), Hintergrund-Diashow je Seite, Flächenfarben und
  Deckkraft je Design, Größen für Titelleiste, Lesezeichenleiste und Inhalt.
- **Rollen aus der OIDC-Gruppe**: Container, Lesezeichen und ganze Seiten lassen sich auf eine
  Rolle beschränken. Ein lokaler Administrator erbt keine Rollen (`admin_implies_roles=False`).
- **Einbettbarkeits-Prüfung** (`GET /api/embeddable`): warnt beim Anlegen eines Reiters, wenn
  das Ziel `X-Frame-Options` oder `frame-ancestors` setzt und deshalb leer bliebe.
- **Testsuite**: Fachtests, Browser-Test über das DevTools-Protokoll, Hygiene-Test.
  Jede Suite bringt ihr eigenes Datenverzeichnis mit und ist wiederholbar.

[0.3.0]: https://github.com/Ollornog/DashMyBoard/releases/tag/v0.3.0
[0.2.0]: https://github.com/Ollornog/DashMyBoard/releases/tag/v0.2.0
