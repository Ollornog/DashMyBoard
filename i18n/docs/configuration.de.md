# Konfiguration

*[English version](../../docs/configuration.md)*

Alles wird über Umgebungsvariablen gesetzt. `BASE_URL` und `OIDC_ISSUER` haben **keinen
Vorgabewert**: ein Dashboard, das stillschweigend mit fremder Adresse startet, ist schlimmer als
eines, das den Start verweigert.

| Variable | Pflicht | Bedeutung |
|----------|---------|-----------|
| `BASE_URL` | ja | Öffentliche Adresse, z. B. `https://dashboard.example.com`. Dient dem OIDC-Rücksprung und der Passkey-Kennung. |
| `OIDC_ISSUER` | ja | Der Anbieter, z. B. `https://id.example.com`. |
| `OIDC_CLIENT_ID` | ja | Beim Anbieter registrierte Client-Kennung. |
| `OIDC_CLIENT_SECRET` | ja | Client-Geheimnis. Nicht ins Image; `.env` oder eingehängtes Secret. |
| `OIDC_NAME` | nein | Name auf der Anmeldekarte. Vorgabe `Single Sign-On`. |
| `ADMIN_ROLE` | nein | Die OIDC-**Gruppe**, die zur Bearbeitungsrolle wird. Vorgabe `admin`. |
| `DATA_DIR` | nein | Inhalte, Logos, Hintergrundbilder. Vorgabe `/data`. |
| `DB_PATH` | nein | Sitzungen und Nutzer (SQLite). Vorgabe `/data/tinysesam.db`. |
| `HTTPS_MODE` | nein | Vorgabe `warn` — der richtige Wert hinter einem TLS-Proxy. TinySesam kennt `off`, `warn` und `force`; alles andere bricht den Start ab. DashMyBoard leitet nicht selbst auf HTTPS um: TLS gehört dem Proxy. |
| `TRUSTED_PROXIES` | nein | Kommaliste von CIDRs, deren `X-Forwarded-For` geglaubt wird. Die Vorgabe deckt localhost und das Docker-Bridge-Netz ab. |
| `WIDGETS` | nein | Die Widgets, die diese Instanz lädt, durch Komma getrennt. Vorgabe `links,frames,markdown,news,status,hardware`; `links` ist immer an. Ein nicht genanntes Widget bringt keinen Code in den Prozess: seine Seitenart und seine `/w/`-Adresse gibt es dann nicht. Ein unbekannter Name bricht den Start ab. Siehe [Seiten](pages.de.md#widgets). |
| `UI_LANG` | nein | Sprache der Widget-Texte: `de` (Vorgabe) oder `en`. Die älteren Teile der Oberfläche sind vorerst nur deutsch. |

## Der Anbieter

Genau diese Rücksprungadresse eintragen:

```
https://dashboard.example.com/auth/oidc/callback
```

TinySesam legt den Pfad fest. Ein falscher fällt erst **nach** der Anmeldung auf — ein
unangenehmer Ort, um einen Tippfehler zu entdecken.

Die Bereiche `openid profile email groups` anfordern. Erst der `groups`-Claim macht aus der
`ADMIN_ROLE`-Gruppe die Bearbeitungsrolle. Ohne ihn kann niemand bearbeiten.

## Reverse-Proxy

Die Anwendung spricht einfaches HTTP auf Port 8000 und erwartet TLS davor. uvicorn **nicht** mit
`--proxy-headers` starten: TinySesam liest `X-Forwarded-For` selbst, aber nur von
`TRUSTED_PROXIES`. Mit `--proxy-headers` wäre die Client-Adresse fälschbar.

Beispiel (Caddy):

```
dashboard.example.com {
    reverse_proxy 127.0.0.1:8000
}
```

## Daten

Alles, was der Administrator ändert, landet in `$DATA_DIR/links.json` und wird atomar geschrieben
(daneben schreiben, dann umbenennen). Deshalb **nicht die Datei selbst einhängen**, sondern das
Verzeichnis. Logos liegen in `$DATA_DIR/icons`, Hintergrundbilder in `$DATA_DIR/backgrounds`.

Beim ersten Start wird das Verzeichnis aus dem Image befüllt und danach nie überschrieben. Ältere
Dateien werden beim Start an Ort und Stelle migriert.

## Sicherung

`links.json`, `icons/`, `backgrounds/` und `tinysesam.db` — mehr Zustand gibt es nicht. Die
Datenbank hält Sitzungen und Nutzer; geht sie verloren, sind alle abgemeldet, mehr nicht.

Die Datenbank läuft im WAL-Modus; eine bloße Dateikopie einer laufenden Instanz kann die letzten
Schreibvorgänge verfehlen. Eine konsistente Kopie zieht das Werkzeug, das im Abbild liegt:

```
docker compose exec dashmyboard tinysesam backup --db /data/tinysesam.db /data/tinysesam-sicherung.db
```

Oder den Container anhalten und `tinysesam.db` samt `-wal` und `-shm` kopieren.

Die Schlüsseldatei `tinysesam.db.key` neben der Datenbank ist **nicht** Teil dieser Sicherung.
Aufheben: Eine Datenbank, die ohne ihren Schlüssel zurückgespielt wird, verhindert den Start
(„The key does not match the stored secrets“).

### Zurück auf eine ältere Fassung

Sagt der Changelog, dass die Datenbank migriert (0.5.7: TinySesam 0.25, Schema 16, nur vorwärts),
lehnt ein älteres Abbild die migrierte Datei ab. Die Sicherung oben **vor dem Update mit der
laufenden Fassung** ziehen, dann für den Rückweg:

```
docker compose stop dashmyboard
docker compose run --rm --entrypoint tinysesam dashmyboard \
    restore /data/tinysesam-sicherung.db --db /data/tinysesam.db --ja
docker compose up -d dashmyboard
```

Das Zurückspielen mit dem **alten** Abbild ausführen (vorher den alten Tag zurück): Fassungen bis
0.5.6 tragen TinySesam 0.24 und kennen `--ja`, ab 0.5.7 heißt die Option `--yes`.
