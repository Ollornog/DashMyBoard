# Entwicklung

*[English version](../../docs/development.md)*

```bash
pip install -e ".[dev]"
git config core.hooksPath .githooks
./scripts/check.sh
```

## Die Suite

| Suite | Was sie beweist |
|-------|-----------------|
| `tests/test_data.py` | Migrationen, Seitenarten und -adressen, Verschachtelungstiefe, Adressregeln, Rechteprüfung. Ohne Netz. |
| `tests/test_cookies.py` | Die Flags des CSRF-Cookies, unter dem Namen, den TinySesam liest (`__Host-tinysesam_csrf`). |
| `tests/test_sitzung.py` | Sitzung, CSRF und Abmelden gegen das echte TinySesam: echte Sitzung, kein gefälschter Nutzer. Schreiben braucht Rolle, Token und eigene Herkunft; Abmelden ist ein POST. |
| `tests/test_widgets.py` | Widget-Vertrag (Register, Konfigurationsprüfung, Zwischenspeicher), Markdown-Darstellung und Attributlisten, das Hardware-Widget gegen ein nachgebautes Prometheus, Sichtbarkeit unter `/w/` und der Schalter `WIDGETS` (was nicht eingeschaltet ist, wird nicht importiert). Ohne Netz. |
| `tests/test_browser.py` | Was der Nutzer wirklich sieht: headless Chrome über das DevTools-Protokoll. Startet seinen eigenen Server. Wird übersprungen (nicht rot), wenn Chrome oder `websockets` fehlt. |
| `tests/test_repo.py` | Hygiene: Pflichtdateien, Versionsgleichstand, keine Artefakte, keine Geheimnisse, **keine persönlichen Namen**. |

`tests/run_all.py` findet jede `test_*.py` von selbst — eine neue Suite muss nirgends eingetragen
werden.

## Wiederholbarkeit ist eine harte Regel

Jede Suite legt ihr eigenes temporäres Datenverzeichnis an, startet, was sie braucht, und räumt es
ab. `./scripts/check.sh` zweimal muss zweimal grün sein. Ein Test, der von Rückständen des
vorherigen Laufs lebt, ist kaputt — auch wenn er beim ersten Mal durchgeht.

Der Browser-Test fährt die Anwendung über `tests/_fakeauth.py`, das die OIDC-Sitzung durch einen
festen Administrator ersetzt. Diese Datei wird nie ausgeliefert: sie liegt unter `tests/`, nicht im
Image. Gefälscht wird nur der Nutzer — CSRF-Prüfung und Cookie-Flags bleiben echt, damit der
Browser-Test den Cookie-Namen sieht, den TinySesam wirklich verwendet. Chrome nimmt `Secure`- und
`__Host-`-Cookies auch von `http://127.0.0.1` an; deshalb geht das ohne Zertifikat.

## Keine private Infrastruktur

`tests/test_repo.py` durchsucht jede versionierte Datei nach privaten Hostnamen, Dienst-Subdomains,
RFC-1918-Adressen und Container-Nummern und lässt als Beispieladressen nur `example.com` und
Verwandte zu.

Zwei Feinheiten machen den Wächter in einem **öffentlichen** Repo überhaupt erst sinnvoll:

- Die Muster sind **generisch**. Eine wörtliche Verbotsliste (`mein-server`, `kunde-x`) würde genau
  das veröffentlichen, was sie schützen soll.
- Die wenigen Namen, die sich nicht generisch fassen lassen, stehen nur als die ersten 16
  Hex-Ziffern ihrer SHA256-Summe im Repo. Der Wächter erkennt den Namen, ohne ihn zu verraten.

Für Doku reservierte Werte bleiben erlaubt — `example.*` (RFC 2606) und die Bereiche aus RFC 5737.
Sonst ließe sich die Regel nicht erklären, ohne sie zu verletzen.

Beispiele lieber mit Platzhaltern schreiben (`dienst.<domain>`, `10.x.x.x`, `CT <nnn>`) als mit
echt aussehenden Werten; das kommt ganz ohne Ausnahme aus.

## Architektur in wenigen Sätzen

`app/main.py` enthält Datenzugriff, Prüfung, Routen und eine kleine API für den Bearbeiten-Modus. Was
eine Seite zeigt, kommt aus einem Widget: `app/dmb_contract.py` ist der Vertrag, `app/widgets/` hält
ein Modul je Widget, und importiert werden nur die Widgets aus `WIDGETS`. `app/csp.py` setzt die
Content-Security-Policy, `app/markdown_render.py` und `app/attr_list.py` rendern Markdown-Seiten.
`links.json` ist die einzige Wahrheit und wird atomar geschrieben. Der Browser
bekommt drei Skripte: `ui.js` (Klappen, Menüs, Meldungen) für alle, `frames.js` für Reiter-Seiten
und `admin.js` (Bearbeiten-Modus, Einstellungs-Schublade) nur für Administratoren. Seiten mit einem
Widget-Block bekommen zusätzlich das mitgelieferte `htmx.min.js`.

## Ein Widget schreiben

Ein Modul in `app/widgets/`, ein Template in `app/templates/widgets/`, sein Name in `ALL_WIDGETS`
(`main.py`) und in der Vorgabe von `WIDGETS`:

```python
from pydantic import BaseModel, ConfigDict
from dmb_contract import Context, widget

class ClockConfig(BaseModel):
    model_config = ConfigDict(extra="forbid")   # ein Tippfehler in der Konfiguration ist ein Fehler
    zone: str = "UTC"

@widget("clock", template="widgets/clock.html", config=ClockConfig, cache=30, refresh=60)
def fetch(config: ClockConfig, ctx: Context) -> dict:   # darf async sein
    return {"zone": config.zone}                         # das ViewModel: nur fertige Werte
```

`cache` teilen sich alle Betrachter; ein Widget mit Zwischenspeicher darf also nicht davon abhängen,
wer fragt. Eine Datenquelle fragt der Server, nie der Browser. Das Template gibt Werte aus und
rechnet nichts; Breiten und Farben reisen als `data-*`-Attribute (kein `style=`, die CSP lehnt es ab).
