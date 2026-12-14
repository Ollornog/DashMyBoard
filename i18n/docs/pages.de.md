# Seiten, Reiter und die Grenzen der Einbettung

*[English version](../../docs/pages.md)*

Seiten stehen in `links.json`, nicht im Code. Ein Administrator legt sie unter
**Einstellungen (Zahnrad) → Seiten** an.

## Die Arten

### Linktree (`links`)

Container, Gruppen, Einträge. Einträge lassen sich **dreimal verschachteln**; tiefer nimmt der
Server nichts an (`MAX_LINK_DEPTH`), und der Bearbeiten-Modus bietet eine zu tiefe Ablage gar
nicht erst an — beim Ziehen zählt die Höhe des mitgenommenen Astes.

Ein Eintrag ohne Adresse ist erlaubt: er wird zur Beschriftung, nicht zum Link. Adressen ohne
Schema bekommen `https://` vorangestellt; fremde Schemata (`javascript:`, `data:`) werden
abgelehnt.

### Reiter (`frames`)

Die Lesezeichenleiste wird zur Reiterleiste, der Inhalt lädt in einem `iframe`. Auf so einer Seite
gibt es keinen Inhalt zu bearbeiten, also erscheint auch kein Inhalts-Bleistift — editierbar sind
nur die Reiter selbst.

Je Seite legt man fest, welcher Reiter beim Aufruf lädt (*Startreiter*). Der offene Reiter steht
im Adress-Fragment (`#r=1`) und übersteht damit ein Neuladen.

### Markdown (`markdown`)

Eine Seite in Markdown (CommonMark plus Tabellen und Durchstreichen), bearbeitet im Seitendialog.
Rohes HTML wird nicht gerendert; Links dürfen auf http(s)-, Mail- und relative Adressen zeigen; ein
Bild von fremder Herkunft erscheint als Link darauf, weil der Browser des Besuchers sonst einen
Dritten danach fragen würde.

Die gerenderte Seite hat ein eigenes Aussehen (`article.typeset` in `style.css`: Überschriften, Listen, Links,
Zitate, Code, Tabellen, Linien, Bilder, aus den Theme-Tokens, hell und dunkel). Widget-Blöcke behalten ihr Panel-Aussehen.

**Widgets** stehen in einem Block:

```
:::widget{type=hardware id=web every=15s source=prometheus url="http://prometheus:9090" instance=web:9100}
:::
```

`type` und `id` sind Pflicht (`#web` geht auch als id), `every` setzt die Auffrischung (`10s`, `2m`,
`1h`; mindestens 2 s; ohne gilt die Vorgabe des Widgets, `0` lädt einmal). Alle übrigen Attribute
sind die Konfiguration des Widgets. Werte mit anderen Zeichen als Buchstaben, Ziffern, `_`, `:` und
`-` brauchen Anführungszeichen. Text zwischen den beiden `:::`-Zeilen erscheint, bis das Widget
geladen ist. Geprüft wird beim Speichern: ein unbekanntes Widget, ein falscher Wert oder dasselbe
`type`/`id` zweimal in `links.json` wird mit Begründung abgelehnt.

**Attributlisten** (die Schreibweise von Python-Markdowns `attr_list`, Doppelpunkt optional):

```
# Eine Überschrift {: #intro .lead }

Ein Absatz.
{: .note }

- ein Punkt {: .done }

[ein Link](https://example.com){: .ext title="Öffnet eine neue Seite" }
```

Angenommen werden nur `id`, `class`, `title` und `lang`; eine Klammer, die anderes verlangt, bleibt
Text.

### Eingebaut (`builtin`)

Ein mitgeliefertes Widget als ganze Seite: `news` und `status` (beides Attrappen, siehe
`app/mockups.py`). Sie lassen sich weder ändern noch löschen, nur umsortieren. Eine neue braucht ein
Widget-Modul (siehe [Widgets](#widgets)).

Die Startseite (leere Adresse) und die eingebauten Seiten sind **gesperrt**: nur ihre Reihenfolge
ist änderbar.

## Rollen

Jede Seite, jeder Container, jeder Eintrag und jedes Lesezeichen kann ein `role` tragen. Nur
Mitglieder dieser OIDC-Gruppe sehen es. Eine Seite, die jemand nicht sehen darf, antwortet mit
`404` — ihre Existenz wird nicht verraten.

## Reservierte Adressen

`api`, `auth`, `static`, `icons`, `bg`, `healthz`, `w`, `demo` gehören der Anwendung. Die generische Seitenroute
wird **zuletzt** registriert, sonst verschluckt sie diese Pfade.

## Widgets

Alles, was eine Seite zeigt, kommt aus einem Widget: ein Template, ein Konfigurationsmodell und eine
Funktion, die aus der Konfiguration Werte macht (`app/dmb_contract.py`, die Widgets in
`app/widgets/`). Linktree, Reiter und Markdown sind *Seiten-Widgets* — sie rendern eine ganze Seite.
Die übrigen sind *einbettbar*: sie antworten als HTML-Fragment unter `/w/{type}/{id}` (HTMX lädt es),
mit `Cache-Control: private, max-age=<cache>`, und stehen entweder allein auf einer eingebauten
Seite oder in einem Markdown-Block. Ein Widget sieht dieselben Rollen wie seine Seite: auf einer
Seite, die jemand nicht öffnen darf, antworten auch ihre Widgets mit `404`.

Welche Widgets eine Instanz lädt, legt `WIDGETS` fest ([Konfiguration](configuration.de.md)); ein
nicht genanntes Widget bringt keinen Code in den Prozess.

| Widget | Art | Konfiguration |
|--------|-----|---------------|
| `links`, `frames`, `markdown` | Seite | die Seite selbst |
| `news`, `status` | einbettbar, eingebaute Seite | keine (Beispieldaten) |
| `hardware` | einbettbar | `source` (`demo` oder `prometheus`), `url`, `instance`, `mount` (Vorgabe `/`), `title` |

**`hardware`** zeigt CPU, Arbeitsspeicher, Datenträger, Last und Laufzeit eines Rechners. Mit
`source=prometheus` fragt der Server die HTTP-API von Prometheus (`/api/v1/query`) nach den
node_exporter-Metriken von `instance` — Prometheus hat keine eigene Anmeldung, bleibt also dort, wo
nur das Dashboard es erreicht, und der Browser spricht nie mit ihm. Eine Quelle, die nicht antwortet,
zeigt einen kurzen Hinweis ohne ihre Adresse. `source=demo` (Vorgabe) zeigt Beispielwerte.

## Warum sich der eigene Dienst meist nicht einbetten lässt

Gemessen an einem typischen selbst gehosteten Bestand:

| Dienst | Kopfzeile | Einbettbar |
|--------|-----------|------------|
| Identitätsanbieter (Pocket ID) | `X-Frame-Options: SAMEORIGIN` + `frame-ancestors 'none'` | nein |
| Nextcloud, Paperless, Rocket.Chat, Vaultwarden | `X-Frame-Options: SAMEORIGIN` | nein |
| AFFiNE, Immich | keine | ja |

`X-Frame-Options: SAMEORIGIN` heißt: nur Seiten auf der eigenen Domain des Dienstes dürfen ihn
rahmen. Das Dashboard ist eine andere Domain, also bleibt der Rahmen weiß. Das ist ein Schutz gegen
Clickjacking und lässt sich von außen nicht entfernen — die Kopfzeile im Proxy zu streichen würde
den Schutz nur für die eigenen Nutzer abschalten.

**Was wirklich funktioniert:**

- **Öffentliche Freigabelinks.** Viele Werkzeuge (Wikis, Boards, Fotoalben) können eine Seite ohne
  Anmeldung veröffentlichen. Die lassen sich meist problemlos einbetten.
- **Eigene Anwendungen**, bei denen man die Kopfzeilen selbst setzt.
- **Ein neuer Tab.** Jede Reiterleiste hat dafür einen Knopf, und DashMyBoard warnt schon beim
  Anlegen: `GET /api/embeddable?url=…` liest die Kopfzeilen des Ziels und sagt, was passieren wird.

Selbst wenn ein Dienst das Rahmen *erlaubt*, zeigt eine Seite mit Anmeldepflicht womöglich nur den
Anmeldebildschirm: Browser blockieren Drittanbieter-Cookies zunehmend, und das Sitzungs-Cookie der
eingebetteten Seite ist genau das. Öffentliche Freigabelinks umgehen das Problem vollständig.
