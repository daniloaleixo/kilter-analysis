# Progress Page Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** A single dark-themed HTML page, built from `output`, that opens on the latest Kilter session and then shows long-term trends, sharing its numbers with `analysis.ipynb`.

**Architecture:** Fix the exporter's duplicate rows first. Move the notebook's grade, flash, points and benchmark logic into `tools/logbook_stats.py`, and add the session recap logic there too. `tools/build_page.py` turns that into a JSON payload and injects it into `tools/page_template.html`, writing `site/index.html`. The notebook imports the same module.

**Tech Stack:** Python 3.9+ syntax (venv is 3.13), pandas, `unittest`, Chart.js 4.4.1 from jsDelivr (pinned), plain HTML/CSS/JS.

**Spec:** `docs/superpowers/specs/2026-12-09-progress-page-design.md`

## Global Constraints

- Run everything with `.venv/bin/python` from the repo root; tests with `.venv/bin/python -m unittest discover`. The only accepted pre-existing failure is `test_logbook_entries` in `test_moon.py`.
- `.venv/bin/ruff check .` passes. Do not run `ruff format`.
- No new entries in `[project.dependencies]`; the page script needs only pandas.
- `tools/` stays a plain folder (no `__init__.py`); import it as `tools.logbook_stats` (namespace package from the repo root).
- Session day = `(date - 6 hours).date()` on the UTC timestamps in `output`.
- Flash = the first log (by `date`) of a climb (`climb_name`, `angle`) within a session day is a send with `tries == 1`.
- Dark sport palette: background `#0f1115`, tiles `#1a1d24`, accent `#c6f432`, text `#e8eaed`.
- `site/` is gitignored and never committed: it embeds the full logbook.
- Never print `.env` values. The re-export in Task 1 passes credentials with the `sed -n 's/^KEY=//p' .env` form, once, without retrying on `invalid_grant`.
- Commit subjects: short imperative sentence case, ending with the line `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>`.
- Use they/them for the user in any prose.

## Review Focus

1. A climb name containing `</script>` or quotes must not break the page: the embedded JSON escapes `<` (Task 6 test).
2. A session where nothing was sent: the hardest-send tile reads "no sends", and the page still renders (Task 4 and 6 tests).
3. Logs with no grade (`displayed_grade` empty, e.g. `(unknown climb …)`): they count as logs and appear in the climb list without a grade chip, and never raise (Task 2 and 4 tests).
4. The first session ever (no history): "avg" comparisons and personal bests must not divide by zero. Every send is a "first at grade" (Task 4 test).
5. Logs between 00:00 and 05:59 UTC belong to the previous day's session (Task 2 test).

---

### Task 1: Keep only the latest version of each synced row

**Files:**
- Modify: `tools/kilter_logbook.py:29-30` (`rows`)
- Create: `tests/tools/__init__.py` (empty), `tests/tools/test_kilter_logbook.py`

**Interfaces:**
- Produces: `rows(tables: dict, name: str) -> list[dict]`. Each entry of `tables[name]` is `{"op": "PUT" | "REMOVE", "id": str, "row": dict | None}` in stream order. Return the `row` of the last op per `id`, dropping ids whose last op is `REMOVE` or whose row isn't a dict, in first-seen order of `id`.

- [ ] **Step 1: Write the failing tests** in `tests/tools/test_kilter_logbook.py` (`unittest.TestCase`, `from tools.kilter_logbook import rows`):
  - `test_later_put_replaces_earlier`: ops `PUT a {attempts:2}`, `PUT a {attempts:3}`, `PUT b {attempts:1}` → `[{attempts:3}, {attempts:1}]`.
  - `test_remove_drops_row`: `PUT a`, `REMOVE a (row None)` → `[]`.
  - `test_missing_table_is_empty`: `rows({}, "logs") == []`.
- [ ] **Step 2: Run** `.venv/bin/python -m unittest tests.tools.test_kilter_logbook -v`. Expected: the first two FAIL.
- [ ] **Step 3: Implement** with a dict keyed by `id` (insertion order keeps first-seen order; assigning again keeps the position, so the last op still wins).
- [ ] **Step 4: Run** the same command. Expected: 3 tests OK.
- [ ] **Step 5: Re-export once** (network, real login):
  ```
  KILTER_USERNAME="$(sed -n 's/^KILTER_USERNAME=//p' .env)" KILTER_PASSWORD="$(sed -n 's/^KILTER_PASSWORD=//p' .env)" .venv/bin/python tools/kilter_logbook.py -d kilter.sqlite3 -o output
  ```
  Expected: `wrote output: N rows` with N below 225 (the 2026-12-09 versions collapse: Priest Drawn to 1 row, 3 tries, sent; Pinball to 1 row, 4 tries). Check with pandas that no two rows share `climb_name` and `date`. On HTTP 401, stop and report; do not retry.
- [ ] **Step 6: Commit** `tools/kilter_logbook.py tests/tools/` — "Keep only the latest version of each synced log".

### Task 2: Shared grades, session day and flash

**Files:**
- Create: `tools/logbook_stats.py`, `tests/tools/test_logbook_stats.py`

**Interfaces:**
- Produces (module-level): `FONT_ORDER` (the notebook's list, `"4A"`…`"8A"`), `SESSION_DAY_OFFSET = pd.Timedelta(hours=6)`.
- `parse_font_grade(grade) -> str | float` — `"6a+/V3"` → `"6A+"`; NaN/None → `np.nan`.
- `font_label(rank) -> str` — rank → Font grade, `""` for NaN.
- `prepare(df: pd.DataFrame) -> pd.DataFrame` — returns a copy with `date` as datetime64, plus `font_grade` (ordered Categorical over `FONT_ORDER`), `font_rank` (float, NaN where missing), `session_date` (`datetime.date`, per Global Constraints), `is_flash` (bool, per Global Constraints; only that first row can be True).
- `load_logbook(path: str = "output") -> pd.DataFrame` — `prepare(pd.read_csv(path, parse_dates=["date"]))`.
- `grade_stats(df) -> pd.DataFrame` — the notebook's section 5 table: columns `font_grade, total, ascents, flashes, send_rate, flash_rate`, flashes from `is_flash`.
- `summary(df) -> dict` — keys `sessions, logs, ascents, flashes, unique_climbs, highest_grade (str), send_rate, flash_rate` (rates as 0–1 floats), the notebook's summary cell with `is_flash`.

Tests build small frames with a helper `logs(*rows)` taking `(date_str, climb_name, displayed_grade, tries, is_ascent, is_benchmark=False, angle=40)` tuples and returning `prepare(...)` of a DataFrame with the CSV's columns.

- [ ] **Step 1: Write the failing tests:**
  - `test_parse_font_grade`: `"5c/V2"`→`"5C"`, `"6a+/V3"`→`"6A+"`, `None` is NaN.
  - `test_session_day_shifts_early_utc_back`: dates `2025-05-05 00:58` and `2025-05-04 22:00` share `session_date == date(2025,5,4)`; `2026-12-09 11:14` → `date(2026,12,9)`.
  - `test_flash_only_when_first_log_of_climb_that_day`: same climb same day, failed 1 try then sent 1 try → both `is_flash` False; a different climb sent at 1 try → True; same climb sent at 1 try on a later day → True.
  - `test_missing_grade_does_not_raise`: a row with `displayed_grade=None` gives NaN `font_rank` and still counts in `summary(df)["logs"]`.
  - `test_summary_counts`: 3 logs, 2 sends, 1 flash, 1 session → `sessions 1, logs 3, ascents 2, flashes 1, send_rate 2/3`; `highest_grade` is the top sent grade.
  - `test_grade_stats_rates`: two 6A logs, one sent as a flash → `send_rate 0.5, flash_rate 0.5`.
- [ ] **Step 2: Run** `.venv/bin/python -m unittest tests.tools.test_logbook_stats -v`. Expected: FAIL (module missing).
- [ ] **Step 3: Implement** the interfaces above. Move the notebook's code and comments over; don't rewrite them.
- [ ] **Step 4: Run** the tests. Expected: all OK. Then run `.venv/bin/ruff check tools tests`; expected: clean.
- [ ] **Step 5: Commit** — "Add shared logbook stats module".

### Task 3: Shared points and benchmarks

**Files:**
- Modify: `tools/logbook_stats.py`, `tests/tools/test_logbook_stats.py`

**Interfaces:**
- Produces: `FONT_GRADE_POINTS`, `GRADE_ORDER`, `GRADE_COLORS` (notebook values verbatim, the forker-tuning comment kept above them).
- `compute_points(row) -> float` — notebook formula, with the flash multiplier keyed on `row["is_flash"]` instead of `tries == 1`.
- `monthly_top10(df) -> pd.DataFrame` — ascents with a `points` column and `month` (`Period[M]` of `session_date`), filtered to `points > 0`, top 10 per month by points.
- `monthly_points_by_grade(top10) -> pd.DataFrame` — index month start `Timestamp`, columns exactly `GRADE_ORDER`, summed points, zeros filled.
- `benchmark_first_sends(df) -> pd.DataFrame` — first sent row per benchmark `climb_name`, date order, plus `cumulative` (1..n).
- `benchmark_milestones(df) -> pd.DataFrame` — columns `grade (str), date, gap_days, elapsed_days`, notebook definition (baseline = first logged date).

- [ ] **Step 1: Write the failing tests:**
  - `test_points_flash_bonus`: a flashed 6C+ scores `75 * 1.10 - 0.1`; the same 6C+ sent at 3 tries scores `75 - 0.3`; an unlisted grade (5C) scores 0.
  - `test_top10_caps_each_month`: 12 scoring sends in one month → 10 rows, the 10 highest.
  - `test_points_by_grade_has_all_columns`: one 6A send → columns equal `GRADE_ORDER`, `6A` > 0, the rest 0.
  - `test_milestones_gap_days`: first log 2025-01-01, first 6A benchmark send 2025-01-11, first 6B benchmark 2025-01-31 → gaps `[10, 20]`, elapsed `[10, 30]`.
  - `test_first_sends_dedupes_repeats`: a benchmark sent twice appears once, at the earlier date.
- [ ] **Step 2: Run** the module's tests. Expected: the new ones FAIL.
- [ ] **Step 3: Implement**, moving the notebook's code from cells 19 and 23.
- [ ] **Step 4: Run** the tests and ruff. Expected: OK, clean.
- [ ] **Step 5: Commit** — "Share points and benchmark logic".

### Task 4: Session recap, climb list and personal bests

**Files:**
- Modify: `tools/logbook_stats.py`, `tests/tools/test_logbook_stats.py`

**Interfaces:**
- `latest_session(df) -> datetime.date`.
- `session_climbs(df, day) -> list[dict]` — one dict per (`climb_name`, `angle`) logged on `day`: `name, angle, grade (str | None), is_benchmark, sent (bool), tries (int, total that day), go (int | None: tries summed up to and including the first sending row), flash (bool)`. Order: sends by `font_rank` descending, then unsent by `tries` descending; ties by name.
- `session_recap(df, day) -> dict` — `date, angles (sorted list[int]), logs, sends, benchmark_flashes, hardest (dict name, grade, go — or None when nothing was sent), avg_logs, avg_sends` (averages over all session days *before* `day`, `None` when there are none).
- `personal_bests(df, day) -> list[dict]` — each `{"kind": ..., "text": ...}` plus kind-specific fields, in this order:
  - `"new_grade"` (`grade`): a grade sent on `day` that was never sent on an earlier day. Only the hardest such grade is reported.
  - `"benchmark_grade"` (`grade, gap_days`): `day` is the date of a row in `benchmark_milestones`.
  - `"best_month"` (`points`): the month of `day` has the highest `monthly_top10` total of all months, and `day` raised it (the total without `day`'s logs is lower).
  - `"project_ticked"` (`name, grade, sessions`): a climb sent on `day` for the first time that had unsent logs on earlier days.
  The `text` is the line shown on the page, e.g. `"First 6C+ send"`, `"First 6C+ benchmark · 41 days after 6C"`, `"Best month yet · 512 pts"`, `"Project ticked: Priest Drawn (6C+) after 3 sessions"`.

- [ ] **Step 1: Write the failing tests:**
  - `test_session_climbs_one_row_per_problem`: climb A failed 2 tries then sent at 3 → one entry, `sent True, tries 5, go 5, flash False`; climb B flashed → `go 1, flash True`, listed after A only if A's grade is harder; an unsent climb comes last.
  - `test_recap_compares_with_earlier_sessions`: two earlier days with 4 and 6 logs, latest with 10 → `logs 10, avg_logs 5.0`.
  - `test_recap_no_sends`: a day with only failed logs → `sends 0, hardest None`.
  - `test_first_session_has_no_average`: one day only → `avg_logs is None`, and `personal_bests` has a `new_grade` entry for the hardest send.
  - `test_project_ticked`: unsent on day 1, sent on day 3 → a `project_ticked` entry with `sessions 2` (days with logs of that climb, including `day`).
  - `test_ungraded_climb_listed`: `displayed_grade=None` → entry with `grade None`, no exception.
- [ ] **Step 2: Run** the tests. Expected: the new ones FAIL.
- [ ] **Step 3: Implement.**
- [ ] **Step 4: Run** the tests and ruff. Expected: OK, clean.
- [ ] **Step 5: Commit** — "Add session recap and personal bests".

### Task 5: Notebook uses the shared module

**Files:**
- Modify: `analysis.ipynb` cells 1, 3, 7, 13, 19, 23, 25 (indices as listed by `json.load`), using `NotebookEdit` or a small Python edit script.

**Interfaces:**
- Consumes: everything from Tasks 2–3 via `from tools.logbook_stats import ...`.

- [ ] **Step 1: Baseline.** Execute the current notebook into the scratchpad (`jupyter nbconvert --to notebook --execute --ExecutePreprocessor.kernel_name=boardlib-venv --output <scratchpad>/before.ipynb analysis.ipynb`) and save every cell's text output (`stream` text and `text/plain` results) to `<scratchpad>/before.txt`.
- [ ] **Step 2: Edit the cells.** Cell 3 calls `load_logbook("output")`. Cell 7 keeps only the grade-distribution print. Cells 13, 19, 23 and 25 call `grade_stats`, `benchmark_first_sends` / `benchmark_milestones`, `monthly_top10` / `monthly_points_by_grade` and `summary`, and keep all their matplotlib code and printed tables. Cell 23's markdown above the points table now says to tune `FONT_GRADE_POINTS` in `tools/logbook_stats.py`.
- [ ] **Step 3: Execute in place** with the same nbconvert command plus `--inplace`. Expected: no `error` outputs in any cell.
- [ ] **Step 4: Compare** the new text outputs with `before.txt`. Expected: the only differences are flash counts/rates, points (flash bonus) and sessions/dates moved by the session-day rule. Report every other difference as a bug, not as a pass.
- [ ] **Step 5: Commit** `analysis.ipynb` — "Use shared stats in the notebook".

### Task 6: Build the page

**Files:**
- Create: `tools/build_page.py`, `tools/page_template.html`, `tests/tools/test_build_page.py`

**Interfaces:**
- Consumes: `load_logbook`, `latest_session`, `session_recap`, `session_climbs`, `personal_bests`, `summary`, `grade_stats`, `monthly_top10`, `monthly_points_by_grade`, `benchmark_milestones`, `benchmark_first_sends`, `GRADE_COLORS`, `FONT_ORDER`.
- `build_payload(df) -> dict` — JSON-serialisable (dates as ISO strings, NaN as `None`). Keys: `generated_at, recap, climbs, bests, summary, charts`. `charts` has `grade_progression` (per session: date, max_rank, mean_rank), `monthly_points` (months + one series per grade with its colour), `milestones`, `send_rate` (from `grade_stats`), `sessions_per_month`, `tries` (distribution plus average tries by grade, as in notebook section 6), `angles` (notebook section 9), `top_routes` (notebook section 7, top 15), and `font_order` for axis labels. Each per-session series marks the latest session.
- `render(payload: dict, template: str) -> str` — replaces the single placeholder `/*__PAYLOAD__*/null` in the template with `json.dumps(payload)` after replacing every `<` with `<`.
- CLI `main()`: `-i/--input` (default `output`), `-o/--output` (default `site/index.html`), creates the parent folder and prints `wrote <path>`.

- [ ] **Step 1: Write the failing tests:**
  - `test_payload_is_json_and_has_sections`: from a small `prepare`d frame, `json.dumps(build_payload(df))` succeeds and the keys above are present.
  - `test_render_escapes_script_close`: a climb named `x</script><b>` → output contains `</script>` and exactly one `</script>` per `<script>` tag in the template.
  - `test_payload_no_sends_session`: latest day with only failed logs → `payload["recap"]["hardest"] is None`, and `render` succeeds.
- [ ] **Step 2: Run** `.venv/bin/python -m unittest tests.tools.test_build_page -v`. Expected: FAIL.
- [ ] **Step 3: Implement `build_payload`, `render`, `main`.**
- [ ] **Step 4: Write `tools/page_template.html`:** layout A in the dark sport palette, following the approved mockups in `.superpowers/brainstorm/*/content/layout.html` (option A) and `style.html` (the "dark" card). From top: header (session date "Wed 9 Dec", angles, "updated …"), four tiles with "avg" notes (the hardest tile shows "no sends" when `hardest` is null), personal-best lines (section hidden when empty), climb list (grade chip, ★ for benchmark, "flash" / "sent on the 3rd go" / "5 tries, not yet"), then the eight charts in a responsive grid (one column under 700px) with the latest session in accent colour, then the totals footer. Chart.js 4.4.1 from `https://cdn.jsdelivr.net/npm/chart.js@4.4.1/dist/chart.umd.min.js`; no other external assets. Grade axes use `font_order` tick labels.
- [ ] **Step 5: Run** the tests and ruff. Expected: OK, clean.
- [ ] **Step 6: Look at it.** Run `.venv/bin/python tools/build_page.py`, open `site/index.html` in Chrome via the claude-in-chrome tools at desktop width and at 390px width, and check: today's recap shows Priest Drawn as the hardest send, "3rd go"; every chart draws; hovering shows values; no console errors. Fix and repeat until it does.
- [ ] **Step 7: Commit** `tools/build_page.py tools/page_template.html tests/tools/test_build_page.py` — "Add progress page builder".

### Task 7: Wire it into the refresh and document it

**Files:**
- Modify: `.gitignore`, `.claude/skills/refresh-logbook/SKILL.md`, `README.md`, `CLAUDE.md`
- Create: `docs/images/progress-page.png`

- [ ] **Step 1:** Add `site/` and `.superpowers/` to `.gitignore` under a comment saying the page embeds the personal logbook. Check with `git status --short` that `site/` no longer shows up.
- [ ] **Step 2:** In the refresh-logbook skill, add a step after "5. Summarise what landed": run `.venv/bin/python tools/build_page.py` and report the path. Deploy only when the user asks, because deploying publishes the logbook: `vercel deploy site --prod` (Vercel CLI from `npm i -g vercel`; the first run links the project interactively, so the user runs it themselves with `! vercel deploy site --prod`).
- [ ] **Step 3:** In the README, add a "Progress page" section after the notebook instructions: what it shows, how to build and open it, the optional Vercel deploy and its privacy note. Add the screenshot `docs/images/progress-page.png`, taken in Step 6 of Task 6 at desktop width with real data.
- [ ] **Step 4:** In `CLAUDE.md`, under "This repo": the page, `tools/logbook_stats.py` as the shared logic for notebook and page (change numbers there, not in the notebook), the session-day and flash definitions, and the new tests under `tests/tools/`.
- [ ] **Step 5: Run** `.venv/bin/python -m unittest discover` and `.venv/bin/ruff check .`. Expected: only the known moon failure; ruff clean.
- [ ] **Step 6: Commit** — "Document the progress page and build it on refresh".
