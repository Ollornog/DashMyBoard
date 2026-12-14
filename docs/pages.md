# Pages, tabs and the limits of embedding

*[Deutsche Fassung](../i18n/docs/pages.de.md)*

Pages live in `links.json`, not in code. An administrator creates them under
**Settings (gear) → Pages**.

## The kinds

### Link tree (`links`)

Containers, groups, entries. Entries may nest **three levels deep** below the top one; the server
refuses more (`MAX_LINK_DEPTH`) and the editor does not even offer a deeper drop — when you drag
a branch, its own height counts.

An entry without an address is allowed: it renders as a label, not a link. Addresses without a
scheme get `https://` prepended; foreign schemes (`javascript:`, `data:`) are rejected.

### Tabs (`frames`)

The bookmark bar becomes a tab bar and the content loads in an `iframe`. There is no content to
edit on such a page, so no content pencil appears — only the tabs themselves are editable.

Per page you choose which tab loads on arrival (*start tab*). The open tab is remembered in the
URL fragment (`#r=1`), so a reload keeps it.

### Markdown (`markdown`)

A page written in markdown (CommonMark plus tables and strikethrough), edited in the page dialog.
Raw HTML is not rendered; links may point to http(s), mail and relative addresses; an image from a
foreign origin is shown as a link to it, because the visitor's browser would otherwise ask a third
party for it.

The rendered page has its own look (`article.typeset` in `style.css`: headings, lists, links, quotes, code, tables,
rules, images, from the theme tokens, light and dark). Widget blocks keep their own panel look.

**Widgets** stand in a block:

```
:::widget{type=hardware id=web every=15s source=prometheus url="http://prometheus:9090" instance=web:9100}
:::
```

`type` and `id` are required (`#web` works as the id), `every` sets the refresh (`10s`, `2m`, `1h`;
at least 2 s; without it the widget's own default applies, `0` loads once). Every other attribute is
the widget's config. Values with characters other than letters, digits, `_`, `:` and `-` need
quotes. Text between the two `:::` lines is shown until the widget has loaded.
The config is checked when the page is saved: an unknown widget, a wrong value or the same
`type`/`id` twice in `links.json` is refused with the reason.

**Attribute lists** (the syntax of Python-Markdown's `attr_list`, colon optional):

```
# A heading {: #intro .lead }

A paragraph.
{: .note }

- an item {: .done }

[a link](https://example.com){: .ext title="Opens a new site" }
```

Only `id`, `class`, `title` and `lang` are accepted; a brace group asking for anything else stays
text.

### Built-in (`builtin`)

A widget shipped with the application as a whole page: `news` and `status` (both are mock-ups, see
`app/mockups.py`). They cannot be edited or deleted, only reordered. Adding one means writing a
widget module (see [Widgets](#widgets)).

The start page (empty slug) and the built-in pages are **locked**: only their order can change.

## Roles

Any page, container, group entry or bookmark may carry `role`. Only members of that OIDC group
see it. A page someone may not see answers `404`, so its existence is not disclosed.

## Reserved addresses

`api`, `auth`, `static`, `icons`, `bg`, `healthz`, `w`, `demo` — those paths belong to the application. The
generic page route is registered **last**, otherwise it would swallow them.

## Widgets

Everything a page shows comes from a widget: a template, a config model and a function that turns
the config into values (`app/dmb_contract.py`, the widgets in `app/widgets/`). Link tree, tabs and
markdown are *page widgets* — they render a whole page. The others are *embeddable*: they answer as
an HTML fragment under `/w/{type}/{id}` (HTMX loads it), with `Cache-Control: private,
max-age=<cache>`, and stand either alone on a built-in page or in a markdown block. A widget sees
the same roles as its page: on a page someone may not open, its widgets answer `404` as well.

Which widgets an instance loads is set by `WIDGETS` ([configuration](configuration.md)); a widget
that is not named brings no code into the process.

| Widget | Kind | Config |
|--------|------|--------|
| `links`, `frames`, `markdown` | page | the page itself |
| `news`, `status` | embeddable, built-in page | none (sample data) |
| `hardware` | embeddable | `source` (`demo` or `prometheus`), `url`, `instance`, `mount` (default `/`), `title` |

**`hardware`** shows CPU, memory, disk, load and uptime of one machine. With
`source=prometheus` the server queries the Prometheus HTTP API (`/api/v1/query`) for the
node_exporter metrics of `instance` — Prometheus has no login of its own, so it stays where only
the dashboard reaches it, and the browser never talks to it. A source that does not answer shows a
short notice without its address. `source=demo` (the default) shows sample values.

## Why your service probably will not embed

Measured on a typical self-hosted stack:

| Service | Header | Embeddable |
|---------|--------|------------|
| Identity provider (Pocket ID) | `X-Frame-Options: SAMEORIGIN` + `frame-ancestors 'none'` | no |
| Nextcloud, Paperless, Rocket.Chat, Vaultwarden | `X-Frame-Options: SAMEORIGIN` | no |
| AFFiNE, Immich | none | yes |

`X-Frame-Options: SAMEORIGIN` means: only pages on the service's own domain may frame it. Your
dashboard is a different domain, so the frame stays blank. This is a defence against clickjacking,
and it cannot be removed from the outside — stripping the header in a proxy would only disable the
protection for your users.

**What actually works:**

- **Public share links.** Many tools (wikis, boards, photo albums) can publish a page without a
  login. Those usually embed fine.
- **Your own applications**, where you control the headers.
- **A new tab.** Every tab bar has a button for it, and DashMyBoard warns you at creation time:
  `GET /api/embeddable?url=…` reads the target's headers and tells you what will happen.

Even when a service *allows* framing, a page that requires a login may still show the login
screen: browsers increasingly block third-party cookies, and the session cookie of the embedded
site is exactly that. Public share links avoid the problem entirely.
