<div align="center">

# 🧗 Kilter Logbook Analysis

### Pull your own Kilter Board logbook and see how your climbing is really progressing.

Sessions, grades, send rates, tries, benchmarks and a monthly points score,<br/>
all from your own data, in one Jupyter notebook.<br/>
<sub>Built on <a href="https://github.com/lemeryfertitta/BoardLib">BoardLib</a> by Luke Emery-Fertitta.</sub>

<br/>

![Python](https://img.shields.io/badge/Python-3.9+-3776AB?style=for-the-badge&logo=python&logoColor=white)
![Jupyter](https://img.shields.io/badge/Jupyter-notebook-F37626?style=for-the-badge&logo=jupyter&logoColor=white)
![Kilter Board](https://img.shields.io/badge/Kilter-Board-111111?style=for-the-badge)
![Status](https://img.shields.io/badge/status-personal%20project-8A2BE2?style=for-the-badge)
[![License: MIT](https://img.shields.io/badge/license-MIT-22C55E?style=for-the-badge)](LICENSE)
[![Buy Me a Coffee](https://img.shields.io/badge/Buy%20me%20a%20coffee-FFDD00?style=for-the-badge&logo=buymeacoffee&logoColor=black)](https://buymeacoffee.com/daniloaleixo)

<br/>

**[How it works](#-how-it-works)** ·
**[Gallery](#%EF%B8%8F-gallery)** ·
**[Quickstart](#-quickstart)** ·
**[Why Kilter is special](#-why-kilter-is-special)** ·
**[Make it yours](#-make-it-yours)** ·
**[Limitations](#%EF%B8%8F-limitations)**

</div>

---

## ✨ At a glance

These are my own numbers, from April 2025 to November 2026. Fork the repo and the notebook will show yours.

<table>
<tr>
<td align="center"><h2>172</h2>sends<br/><sub>out of 208 logged climbs</sub></td>
<td align="center"><h2>29</h2>sessions</td>
<td align="center"><h2>6C+</h2>hardest send</td>
<td align="center"><h2>19</h2>months<br/>of data</td>
</tr>
</table>

---

## 🧠 How it works

The official Kilter app shows you a list of your ascents. It doesn't show you trends. This repo pulls your full logbook into a CSV and runs a notebook over it.

```mermaid
flowchart LR
    A["🔑 Kilter login<br/>idp.kiltergrips.com"] --> B["🔄 Your logbook<br/>PowerSync logs table"]
    C[("📚 Climb catalogue<br/>kilter.sqlite3<br/>names + grades")] --> D
    B --> D["🧩 tools/kilter_logbook.py<br/>join + tidy"]
    D --> E["📄 output<br/>one row per climb per session"]
    E --> F["📊 analysis.ipynb<br/>charts + stats"]
```

1. **Your logbook** comes from Kilter's sync service, using your own Kilter login. It is read-only: nothing is ever written back to your account.
2. **The climb catalogue** is a SQLite database from the old Kilter Android app. Your logbook only stores climb IDs, and the catalogue turns those into names and grades.
3. **`tools/kilter_logbook.py`** joins the two and writes a CSV called `output`. It works out sessions, total tries and repeats for you.
4. **`analysis.ipynb`** reads `output` and draws everything below.

---

## 🖼️ Gallery

All charts below come straight from the notebook, using my data.

<table>
<tr>
<td width="50%"><img src="docs/images/11-grade-progression.png" alt="Grade progression over time"/><br/><sub><b>Grade progression.</b> Hardest and average grade sent per session, with trend lines.</sub></td>
<td width="50%"><img src="docs/images/19-benchmarks-b.png" alt="Time to first benchmark send at each grade"/><br/><sub><b>Benchmark milestones.</b> When you first sent a benchmark at each grade, and how long it took.</sub></td>
</tr>
<tr>
<td><img src="docs/images/23-monthly-points.png" alt="Monthly top-10 points score"/><br/><sub><b>Monthly points.</b> Your 10 best sends each month, scored by grade, with a flash bonus.</sub></td>
<td><img src="docs/images/13-send-rate.png" alt="Send rate and flash rate by grade"/><br/><sub><b>Send rate.</b> How often you send, and flash, at each grade.</sub></td>
</tr>
<tr>
<td><img src="docs/images/09-sessions.png" alt="Sessions over time"/><br/><sub><b>Sessions.</b> How often you climb, per week and per month.</sub></td>
<td><img src="docs/images/15-tries.png" alt="Tries distribution and average tries by grade"/><br/><sub><b>Tries.</b> How many attempts a send takes, overall and by grade.</sub></td>
</tr>
<tr>
<td><img src="docs/images/19-benchmarks-a.png" alt="Benchmark climbs sent over time"/><br/><sub><b>Benchmarks.</b> Every benchmark you sent, over time.</sub></td>
<td><img src="docs/images/21-angles.png" alt="Performance by wall angle"/><br/><sub><b>Angles.</b> How you do at each wall angle.</sub></td>
</tr>
<tr>
<td colspan="2"><img src="docs/images/17-top-routes.png" alt="Most climbed routes"/><br/><sub><b>Favourite problems.</b> The climbs you come back to most.</sub></td>
</tr>
</table>

---

## 🚀 Quickstart

You need Python **3.9 or newer** (ignore the `>=3.8` in `pyproject.toml`; the code uses 3.9 syntax), git, and your Kilter app login.

**1. Fork and clone**

Fork this repo on GitHub, then:

```bash
git clone git@github.com:<you>/kilter-analysis.git
cd kilter-analysis
```

**2. Install**

```bash
python3 -m venv .venv
.venv/bin/pip install -e ".[analysis]"
```

The `[analysis]` extra adds matplotlib, numpy and seaborn for the notebook. You also need Jupyter: `.venv/bin/pip install notebook`.

**3. Add your Kilter login**

Create a file called `.env` in the repo root. It's already in `.gitignore`, so it won't be committed.

```bash
KILTER_USERNAME=you@example.com
KILTER_PASSWORD=your-kilter-password
```

Use the **email** you log into the Kilter app with, not your display name. Don't wrap values in quotes: they would be sent as part of the password.

**4. Download the climb catalogue (once)**

```bash
.venv/bin/boardlib database kilter kilter.sqlite3
```

This downloads the last Aurora-era Kilter Android app from apkpure and pulls the climb database out of it. It's about 190 MB and takes under a minute. **Don't pass `--username`**: that would try to sync with the old Kilter server, which no longer exists.

> [!IMPORTANT]
> Do this before step 5. Without the catalogue, the export stops with `missing kilter.sqlite3`.

**5. Export your logbook**

```bash
KILTER_USERNAME="$(sed -n 's/^KILTER_USERNAME=//p' .env)" \
KILTER_PASSWORD="$(sed -n 's/^KILTER_PASSWORD=//p' .env)" \
.venv/bin/python tools/kilter_logbook.py
```

You should see `wrote output: N rows`. The `sed` form passes your password through exactly as written, even if it contains spaces or quotes. `source .env` is less reliable for that.

**6. Run the notebook**

```bash
.venv/bin/jupyter notebook analysis.ipynb
```

Then **Run All**. Every chart now shows your own climbing.

To refresh later, just repeat step 5 and re-run the notebook. The catalogue only needs downloading once.

**7. Build the progress page (optional)**

```bash
.venv/bin/python tools/build_page.py
```

This writes `site/index.html`, a single dark-themed page for checking in after a session. It opens on your latest session: logs, sends, hardest send and benchmark flashes, compared with your usual, then any personal bests and every problem you tried. Below that are the notebook's charts, which you can hover over. Open the file in a browser. It also works on a phone.

<img src="docs/images/progress-page.png" alt="Progress page: latest session recap"/>

The page and the notebook get their numbers from the same place, `tools/logbook_stats.py`, so they always agree.

To put it online, deploy the folder with the [Vercel CLI](https://vercel.com/docs/cli): `vercel deploy site --prod`. The page contains your whole logbook, including which days you climbed and what you tried, so anyone with the link can see it. That's also why `site/` is gitignored and never committed.

---

## 🔌 Why Kilter is special

This repo started as a fork of [BoardLib](https://github.com/lemeryfertitta/BoardLib), which talks to every board built on the Aurora Climbing platform (Kilter, Tension, Decoy and others).

In **March 2026** Kilter left Aurora. The old Kilter server (`kilterboardapp.com`) shut down, so BoardLib's `boardlib logbook kilter` can no longer work for anyone. The new Kilter app uses a different stack:

- **Login** through Keycloak at `idp.kiltergrips.com`.
- **Data sync** through PowerSync at `sync1.kiltergrips.com`.

`tools/kilter_sync.py` is a small read-only client for that new stack, and `tools/kilter_logbook.py` turns its output into the same CSV format BoardLib always produced.

The new sync gives you *what* you climbed (a climb ID, date, angle and tries) but not climb names or grades. Those come from the old app's catalogue. That still works because Kilter kept the same climb IDs and the same 39 grade IDs across the move.

> [!WARNING]
> The catalogue download depends on apkpure still serving the old Aurora-era Kilter app (version 3.9.18, checked in December 2026). If that version disappears, step 4 stops working. Keep your `kilter.sqlite3` once you have it.

---

## 🎨 Make it yours

The notebook is plain pandas and matplotlib, so change anything you like. Places most people will want to touch:

- **Points score (section 10).** In `tools/logbook_stats.py`, `FONT_GRADE_POINTS` sets how much each grade is worth, and grades not listed score 0. Mine stops at 6C+. If you climb harder, add 7A and up, give each new grade a colour in `GRADE_COLORS`, and append it to `GRADE_ORDER`. The chart only draws grades listed there. The progress page reads the same points and `GRADE_ORDER`, but colours grades on its own dark-theme ramp, so `GRADE_COLORS` only affects the notebook.
- **Notebook title and intro.** The first cell says what the notebook is. Make it about you.
- **New charts.** `output` has one row per climb per session, with these columns: `board`, `angle`, `climb_name`, `date`, `logged_grade`, `displayed_grade`, `is_benchmark`, `tries`, `is_mirror`, `sessions_count`, `tries_total`, `is_repeat`, `is_ascent`, `comment`.

---

## ⚠️ Limitations

- **New climbs have no name.** Climbs set after March 2026 aren't in the old catalogue, so they show up as `(unknown climb <id>)` with no grade and drop out of grade charts. The export tells you how many there are.
- **No comments or mirror info.** The new sync doesn't include them, so `comment` is always empty and `is_mirror` is always `False`.
- **Login errors are vague.** Kilter's login gives the same error for a wrong email and a wrong password. Check both in `.env` before trying again, because repeated failures can lock your account.
- **Kilter only, for the notebook.** Tension, Moonboard and other boards can still export a logbook with the original CLI (below), but I haven't tested the notebook with their data.

---

## 🧰 The original BoardLib CLI

Everything from [lemeryfertitta/BoardLib](https://github.com/lemeryfertitta/BoardLib) still works for boards other than Kilter. Run `boardlib --help` for the full list of boards and flags.

**Climb database** (Aurora boards: Tension, Decoy, Grasshopper, Soill, Touchstone, Aurora):

```bash
boardlib database <board> <database_path> --username <board_username>
```

This downloads the board's SQLite database, then syncs it with the latest public data. If the file already exists, it only syncs.

**Logbook** (Aurora boards and Moonboard; run `database` first for Aurora boards):

```bash
boardlib logbook <board> --username=<board_username> --output=<file> --database-path=<database_path>
```

Passwords come from a `<BOARD>_PASSWORD` environment variable, for example `TENSION_PASSWORD`, or an interactive prompt. The output CSV has the same columns as `output` above, so the notebook can read it.

**Images:**

```bash
boardlib images <board> <database_file> <output_directory>
```

All credit for the library goes to [@lemeryfertitta](https://github.com/lemeryfertitta) and the BoardLib contributors.

---

## ☕ Support the project

If this helped you understand your climbing, you can buy me a coffee:

<a href="https://buymeacoffee.com/daniloaleixo"><img src="https://img.buymeacoffee.com/button-api/?text=Buy%20me%20a%20coffee&emoji=%E2%98%95&slug=daniloaleixo&button_colour=FFDD00&font_colour=000000&font_family=Inter&outline_colour=000000&coffee_colour=ffffff" alt="Buy me a coffee" height="45"/></a>

## 📜 License

[MIT](LICENSE). Original BoardLib code © 2023 Luke Emery-Fertitta; the copyright notice is kept in `LICENSE` as MIT requires.
