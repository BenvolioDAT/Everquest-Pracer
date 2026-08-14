# EQL Combat Journal

EQL Combat Journal is a Windows desktop combat, healing, pet, kill, and loot parser for **EverQuest Legends**. It watches one selected character's normal `eqlog_<Character>_<Server>.txt` file, turns recognized lines into typed events, and stores the useful results permanently in SQLite.

The application is completely **log-only**. It does not inject into EverQuest, read game memory, modify the client, automate gameplay, send keys, or require a game API.

This is an early parser release. EverQuest log wording varies by server feature, class, spell, and client version, so unrecognized meaningful lines are deliberately saved on the **Raw / Debug** page instead of being guessed or discarded.

## What is included

- Incremental live log monitoring that reads only appended bytes
- Recovery when the log is truncated, replaced, rotated, or temporarily unavailable
- Separate typed parsers for combat, healing, loot, pets, and zone changes
- Overlapping multi-creature encounters with a configurable inactivity timeout
- Player, summoned/charmed pet, combined DPS, HPS, and DTPS
- Player and pet ability breakdowns with hits, average, maximum, criticals, DPS, and contribution
- Direct healing, HoT ticks, attempted healing, actual healing, and known overhealing
- Conservative pet ownership with confirmed/provisional state and charm-loss detection
- Permanent fights, kills, loot, pet history, zones, sessions, and unknown lines in SQLite
- Correct observed-drop math: recorded kills, kills where an item was seen, and total quantity remain separate
- Sample confidence labels and optional 95% Wilson intervals
- Searchable Fights, Healing, Drops, Bestiary, Sessions, and Raw / Debug screens
- Fight detail dialogs, CSV exports, historical import, and duplicate-file fingerprints
- Optional movable, resizable, always-on-top, semi-transparent mini overlay
- Parser, encounter, database, drop-math, import, and watcher regression tests

## 1. Turn on EverQuest Legends logging

In EverQuest Legends, enter this command in the chat window:

```text
/log on
```

The client should begin writing a file named like:

```text
eqlog_Aria_MyServer.txt
```

The current common EverQuest Legends location is:

```text
C:\Users\Public\Daybreak Game Company\Installed Games\EverQuest Legends\Logs
```

The exact directory still depends on where the game was installed. The Settings screen also searches common Steam, Daybreak, Documents, and classic EverQuest `Logs` folders without scanning entire drives. **Browse…** can select any log manually, and found logs are listed newest first.

To confirm loot is being written, loot one item, open the selected `eqlog` in a text editor, and search near the bottom for `looted`. The **Raw / Debug** page can perform the same check while the app is running.

## 2. Install Python

Install **64-bit Python 3.12 or newer** from [python.org](https://www.python.org/downloads/windows/). During setup, enable **Add Python to PATH**.

Open PowerShell in this project directory and confirm Python works:

```powershell
python --version
```

## 3. Create an isolated environment and install dependencies

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
```

If PowerShell blocks the activation script, this equivalent approach does not require activation:

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

## 4. Run the program

### One-click Windows launch

Double-click:

```text
Start EQL Combat Journal.bat
```

The launcher finds the newest installed Python 3, verifies that it is Python 3.12 or newer, creates `.venv` when needed, installs dependencies only when they are missing, and starts the app. If Python is not installed, it displays a useful download message.

### Development launch

With the environment active:

```powershell
python run.py
```

Without activating it:

```powershell
.\.venv\Scripts\python.exe run.py
```

You can select the character immediately from the command line:

```powershell
python run.py --character Aria
```

The default database is stored under `%LOCALAPPDATA%\EQL Combat Journal\journal.sqlite3`. Closing or reopening the program does not erase it.

## 5. Choose and monitor a log

1. Open **Settings**.
2. Enter the selected character name and click **Save Settings**. Restart once if the name changed. The selected character separates permanent data and helps identify lines that use the character's name instead of `You`.
3. Pick a log from the automatically found list, or click **Browse…**.
   A conventional filename such as `eqlog_Benvolio_Freeport.txt` displays the inferred character and server. The app asks before replacing a different selected character.
4. Choose **Monitor only new lines** for normal play. This ignores older contents and watches new lines only.
5. Choose **Parse selected log from beginning** only when you intentionally want to process its existing contents.
6. Click **Start Monitoring**.

Use **Import Old Log…** for historical files. The importer reports progress and records a SHA-256 fingerprint so the exact same completed file cannot be imported twice accidentally.

The log may be opened by EverQuest and EQL Combat Journal at the same time. Monitoring uses normal read-only file access.

## 6. Understanding observed drop rates

The program reports a **Personal Observed Drop Rate**, never an official server rate.

Suppose one goblin drops three Bone Chips:

- Recorded kills: 1
- Kills with Bone Chips: 1
- Total Bone Chip quantity: 3
- Observed rate: `1 / 1 = 100%`

If the next goblin drops none:

- Recorded kills: 2
- Kills with Bone Chips: 1
- Total quantity: 3
- Observed rate: `1 / 2 = 50%`

The quantity is **not** divided by kills, so the first result is never incorrectly shown as 300%. Multiple loot lines for the same item and kill still count as one kill with that item while their quantities add together.

Small samples are labeled **Very Low Sample**, **Low Sample**, **Moderate Sample**, or **Good Sample**. A 95% Wilson interval is shown as context, not as a claim about the true server probability.

Several identical corpses have no unique corpse ID in the log. EQL Combat Journal correlates chronological kill queues with short **loot batches**, so several items looted together can remain one corpse observation. When several identical recent kills are plausible, the link is marked **ambiguous** rather than silently described as exact. The Drops page shows total kills, loot-linked kills, ambiguous links, unlinked loot, and link quality.

Group loot rules, unlooted or skipped corpses, missing log sections, and loot messages that cannot be linked reliably to a recent kill can all affect personal observations.

## 7. Sessions and all-time records

Starting EQL Combat Journal creates a session. **Reset Current Session** closes it and starts another one. It does not delete all-time fights, kills, or loot.

Zones are stored exactly as the game reported them. A base name and difficulty label are stored only when a conservative tier pattern is recognized.

## 8. Exports

- **Fights → Export CSV** exports fight history.
- **Drops → Export CSV** exports observed rates.
- **Drops → Export Loot History** exports every loot record, including unlinked loot.
- **Bestiary → Export CSV** exports lifetime creature kill statistics.
- **Raw / Debug → Export Diagnostics** exports runtime metadata, unknown lines, and recent raw lines useful for parser regression fixtures.

**Raw / Debug** also shows the selected log and character, inferred server, zone, pet ownership confidence, watcher offset/file size, parser counters, filtered unknown lines, and the latest 500 raw lines held in memory. Ordinary recent lines are not permanently inserted into SQLite. Use **Export Diagnostics** to share both runtime metadata and useful parser evidence.

CSV files use UTF-8 with a Windows-friendly byte-order mark and can be opened in Excel.

## 9. Run the tests

The tests use only the standard library and can run without opening the GUI:

```powershell
python -m unittest discover -v
```

After installing the development dependencies, the same suite is also pytest-compatible:

```powershell
python -m pytest
```

Sanitized fixtures are under `tests/fixtures/`. When a new real log wording is encountered, first add a sanitized regression case and then update the smallest relevant parser.

## 10. Build a Windows executable

The one-click build path is to double-click:

```text
Build EXE.bat
```

It prepares the same `.venv`, installs missing build dependencies, and runs the existing PyInstaller specification.

The equivalent development command is:

Install the requirements, then run:

```powershell
python -m PyInstaller --clean eql-combat-journal.spec
```

Either method creates:

```text
dist\EQL Combat Journal.exe
```

The executable still writes its persistent SQLite database to `%LOCALAPPDATA%\EQL Combat Journal`; rebuilding or replacing the executable does not overwrite that database.

## Project layout

```text
eql-combat-journal/
├── run.py
├── pyproject.toml
├── requirements.txt
├── eql-combat-journal.spec
├── eql_journal/
│   ├── app.py
│   ├── journal_engine.py
│   ├── parser/          typed events and focused parser stages
│   ├── encounters/      multi-mob encounter and statistics engine
│   ├── database/        SQLite connection, migrations, repositories
│   ├── services/        incremental watcher, import, CSV export
│   └── ui/              PySide6 pages, main window, overlay, theme
└── tests/
    ├── fixtures/
    └── test_*.py
```

## Troubleshooting

### Loot is not showing

1. Enter `/log on` in EverQuest Legends and verify logging is enabled.
2. Open **Raw / Debug** in EQL Combat Journal.
3. Search **Recent Raw Log Lines** for `looted`.
4. Verify that Settings shows the correct `eqlog_<Character>_<Server>.txt` file.
5. If the raw line exists but was not recognized, click **Export Diagnostics** and preserve the sanitized line as a regression example.

If no matching raw line exists, EverQuest is either writing another log file or did not log that action. Parser changes cannot recover a line the client never wrote.

## Current parsing limitations

- No real player log was present in this repository. The included sanitized fixtures exercise traditional EverQuest-style and described Legends-style messages, but exact Legends wording may differ.
- Damage, healing, spell, pet, loot, or zone values are not inferred when the line does not state them reliably.
- Loot batches use source, zone, chronological kill queues, a five-minute eligibility window, and a two-second same-corpse grouping heuristic. Identical rapidly looted corpses can remain ambiguous because the game exposes no corpse ID; the database retains that confidence instead of fabricating certainty.
- Group pets are not assigned to the selected player unless this log contains direct ownership evidence.
- Non-numeric regeneration/hymn ticks count as ticks but contribute no invented healing amount.
- An imported file canceled partway through retains already processed rows; use a backup database if testing cancellation with irreplaceable large logs.

The most valuable next input is a short, sanitized excerpt from a real EverQuest Legends log covering player melee, player spells, DoTs, direct healing, HoTs, summoned and charmed pets, kills, stacked/automatic loot, and zone names. Use the **Raw / Debug** export to collect lines the current release does not yet recognize.
