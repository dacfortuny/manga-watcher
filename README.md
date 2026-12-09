# 📚 Manga Watcher

Manga Watcher monitors the [Listado Manga release calendar](https://www.listadomanga.es/calendario)
for a list of tracked series and sends an email whenever their upcoming
releases change.

------------------------------------------------------------------------

## 🚀 Features

-   Track multiple manga series from a plain-text watch list
-   Check the next 12 months of the calendar on every run
-   Email a summary of what changed since the last run:
    -   **new** volumes
    -   **rescheduled** volumes, shown as `old date → new date`, including
        releases announced for a month without an exact day
    -   **removed** volumes (only future ones: past dates leaving the
        calendar are not reported)
-   Ignore text-only edits (title, author...) of volumes that keep their date
-   Survive temporary errors: a month whose page can't be downloaded keeps
    its previous entries instead of being reported as removed

------------------------------------------------------------------------

## ⚙️ How It Works

1.  For each of the next 12 months, the calendar page
    (`/calendario/YYYY/MM`) is downloaded and every release is extracted
    with its date and a stable identifier (collection id + volume number).
2.  Releases whose text contains a title from `watch.txt` are kept
    (case-insensitive; if several titles match, the longest one wins, so
    `Dragon Ball Super` takes precedence over `Dragon Ball`).
3.  The result is compared with the previous run, saved in `state.json`.
    Thanks to the identifier, a volume whose text or date changed is
    recognised as the same volume.
4.  If anything changed, an email is sent, and `state.json` is updated.

------------------------------------------------------------------------

## 🛠️ Setup

This project uses [`uv`](https://github.com/astral-sh/uv) for the Python
environment and dependencies.

``` bash
git clone <repository-url>
cd manga-watcher
uv sync
```

------------------------------------------------------------------------

## 🧩 Configuration

### Watch list

List the series to track in `watch.txt`, one per line. Empty lines and
lines starting with `#` are ignored:

``` text
# Shonen
One Piece
Dragon Ball
```

### Email settings

Set these environment variables, or put them in a `.env` file next to
`checker.py` (it is loaded automatically and ignored by git):

  Variable     Required   Description
  ------------ ---------- --------------------------------------------
  SMTP_HOST    yes        SMTP server host (e.g. smtp.gmail.com)
  SMTP_USER    yes        SMTP username
  SMTP_PASS    yes        SMTP password or app password
  EMAIL_TO     yes        Recipient email address
  SMTP_PORT    no         SMTP server port (default: 587, STARTTLS)
  EMAIL_FROM   no         Sender email address (default: SMTP_USER)

Example `.env`:

``` bash
SMTP_HOST=smtp.gmail.com
SMTP_PORT=587
SMTP_USER=your_email@gmail.com
SMTP_PASS=your_app_password
EMAIL_TO=recipient@gmail.com
```

------------------------------------------------------------------------

## ▶️ Running

``` bash
uv run python checker.py
```

Run it from the project directory, where `watch.txt` and `state.json`
live. On the first run there is no `state.json` yet, so every upcoming
release of the watched series is reported as new. To check regularly,
schedule it, e.g.
daily with cron:

``` cron
0 9 * * * cd /path/to/manga-watcher && uv run python checker.py
```

------------------------------------------------------------------------

## 🧪 Tests

``` bash
uv run pytest
```

Tests also run on GitHub Actions on every push.

------------------------------------------------------------------------

## 🗂️ Project Structure

  Path                      Purpose
  ------------------------- ---------------------------------------------
  `checker.py`              Entry point: fetch, compare, notify, save
  `src/scrapping.py`        Download and parse the calendar pages
  `src/changes.py`          Compare states: added, rescheduled, removed
  `src/dates.py`            Spanish date parsing and calendar URLs
  `src/email.py`            Build and send the notification email
  `src/files.py`            Watch list and state file
  `src/entry.py`            `Entry` and `State` types
  `src/global_variables.py` URLs, file names and user agent
