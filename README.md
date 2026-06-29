# tty-odoo

A **TTY frontend for Odoo 18.0** in the style of the classic *openerp-text*:
a **view-driven** terminal client that talks to an Odoo server through the
external XML-RPC API. Navigation comes from Odoo's own menus (`ir.ui.menu`),
lists and forms are rendered from Odoo's own view definitions
(`get_view` arch), including notebook tabs, embedded *order lines* and
workflow buttons.

Built with Python's standard **`curses`** and targeting **VT220** (monochrome,
DEC line-drawing, 80×24, no mouse) — it scales up on modern terminals via
terminfo.

```
 1 Menu  2 Quotations  3 Quotations
          Customer: Gemini Furniture
  Quotation Templ.:                       Order Date: 2026-06-16 18:33:06
                                       Payment Terms: ____________________
   Order Lines   Optional Products   Quote Builder   Other Info
  Order Lines
 ┌────────────────────────────────────────────────────────────────────┐
 │Sequ Product          Description       Quan Deli Invo Unit  Tax  Amt │
 │10   [E-COM06] Corner  Hoekbureau        10.0 0.0  0.0  199.0      199 │
 └────────────────────────────────────────────────────────────────────┘
  Status: Sales Order  [Create Invoice]  [Send by Email]  [Preview]  [Cancel]
```

## Features

- **Menu-driven**: two-column main menu (categories on the left, submenu tree
  on the right) built from `ir.ui.menu`; actions (`ir.actions.act_window`) open
  as numbered windows in the tab bar at the top.
- **View-driven lists**: box table with the columns from the Odoo list view,
  paginated, with the `N S D < > L F` button bar.
- **View-driven forms**: groups in two columns, notebook pages,
  embedded one2many tables, status bar and workflow buttons — rendered from
  the form arch. `invisible` modifiers (Python expressions) are evaluated
  against the current record, so fields appear/disappear just like in Odoo.
- **Read and edit**: char/text/integer/float/selection/boolean/date/
  datetime and many2one (with search popup) are editable; one2many/many2many and
  binary fields are shown read-only. Save (`write`/`create`),
  delete (`unlink`) and run workflow actions.
- **Connection profiles** in `~/.config/tty-odoo/config.toml` + a curses
  login screen. Authentication with password or API key.
- **Language**: the terminal chrome (hints, buttons, messages) is **English**; all
  Odoo content (menus, field labels, selections, column headers) arrives in **Odoo's own
  language**. On login the client fetches the user context
  (`res.users.context_get` → `lang`/`tz`) and passes it along in every API call, so
  a user with language `nl_NL` sees *Klant*, *Verkoop*, *Orderregels* etc.

## Installation

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -e ".[dev]"
```

No external runtime dependencies besides `tomli-w` (writing config);
`curses` is in the standard library. `pyte` is only a test dependency.

## Usage

```bash
.venv/bin/tty-odoo                      # show login screen
.venv/bin/tty-odoo --profile local      # use a saved profile
TTY_ODOO_URL=http://localhost:8069 TTY_ODOO_DB=odoo \
  TTY_ODOO_USER=admin TTY_ODOO_SECRET=admin .venv/bin/tty-odoo
```

The connection is determined via (1) env vars `TTY_ODOO_URL/_DB/_USER/_SECRET`,
(2) a config profile (`--profile` or the first one), or (3) the login screen.

### Keys

| Context     | Key              | Action                                   |
|-------------|------------------|------------------------------------------|
| Global      | `1`–`9`          | Switch to window (tab)                   |
| Global      | `F10`            | Quit                                     |
| Menu        | `↑`/`↓`          | Choose item                             |
| Menu        | `→`/`Tab` / `←`  | To right / left column                   |
| Menu        | `Enter`          | Open action                             |
| List        | `↑`/`↓`          | Choose row                              |
| List        | `<` / `>` / PgUp/PgDn | Previous / next page                |
| List        | `Enter`          | Open record · `n` new · `d` delete      |
| Form        | `Tab`/`↑`/`↓`    | Next/previous field                      |
| Form        | `←`/`→`          | Switch notebook page                     |
| Form        | `Enter`          | Edit field / choose (selection, many2one) |
| Form        | `F2` or `Ctrl-S` | Save · `F3` workflow actions             |
| Anywhere    | `Esc`            | Back / close window                      |

### Config file

```toml
[[profile]]
name = "local"
url = "http://localhost:8069"
db = "odoo"
username = "admin"
api_key = "admin"   # password or API key; omit => prompt in the login screen
```

You create an API key in Odoo under *Settings → Account Security → API Keys*.
The file is written with `0600` permissions.

## Test environment (Docker)

A complete Odoo 18.0 + PostgreSQL environment for local testing:

```bash
docker compose up -d                    # start Odoo + Postgres
# Webclient: http://localhost:8069  (master password = "admin")
```

Create the test database once (with demo data) and install the business apps,
so that there are menus/views/records as in the screenshots:

```bash
# database 'odoo' with demo data
.venv/bin/python -c "import xmlrpc.client as x; \
  x.ServerProxy('http://localhost:8069/xmlrpc/2/db').create_database('admin','odoo',True,'nl_NL','admin','admin','NL')"

# install Sales/Purchase/Stock/Contacts
docker compose stop odoo
docker compose run --rm odoo odoo -d odoo -i sale_management,purchase,stock,contacts --stop-after-init --no-http
docker compose start odoo
```

Then connect with url `http://localhost:8069`, database `odoo`, user
`admin`, secret `admin`. To stop: `docker compose down` (data persists) or
`docker compose down -v` (wipes everything).

## Tests

```bash
.venv/bin/python -m pytest          # unit tests + vt220 render tests (no server needed)
```

The render tests run the real curses app in a pseudo-terminal with
`TERM=vt220` and read the screen back via the **pyte** vt100/vt220 emulator
(see `tests/vtharness.py` and `tests/fakeapp.py`).

## Architecture

| Module                | Responsibility |
|-----------------------|----------------------|
| `odoo_client.py`      | XML-RPC: auth, CRUD, `get_view`, menus/actions, error translation |
| `config.py`           | Load/save connection profiles (TOML) |
| `menu.py`             | Menu tree from `ir.ui.menu` |
| `arch.py`             | View arch (XML) → node tree; columns for lists |
| `expr.py`             | Safe evaluation of `invisible`/`readonly` expressions |
| `formlayout.py`       | Form arch → render model (groups, notebook, embedded) |
| `fields.py`           | Field type → display/input (pure functions) |
| `ui/`                 | curses layer: `app`, `draw`, screens (`menu/list/form/login`), `popup`, `editbuffer` |

## Deliberately out of scope (v1)

Editing one2many/many2many and binary fields (shown read-only),
kanban/calendar/pivot views, and `onchange` recomputation while filling in.
</content>
</invoke>
