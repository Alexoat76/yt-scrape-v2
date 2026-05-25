<p align="center">
  <img src="https://img.shields.io/badge/python-3.12+-blue?style=for-the-badge&logo=python&logoColor=white" alt="Python">
  <img src="https://img.shields.io/badge/playwright-1.58+-2EAD33?style=for-the-badge&logo=playwright&logoColor=white" alt="Playwright">
  <img src="https://img.shields.io/badge/tests-87%20passed-brightgreen?style=for-the-badge" alt="Tests">
  <img src="https://img.shields.io/badge/license-MIT-yellow?style=for-the-badge" alt="License">
</p>

<h1 align="center">🎬 yt-scrape v2.0</h1>
<p align="center">
  <strong>A production-grade YouTube channel scraper built with Playwright.</strong><br>
  Scrape metadata • Save to SQL Databases • Export to CSV/JSON/XLSX • Docker Ready
</p>

---

## 📋 Table of Contents

- [Overview](#-overview)
- [Features](#-features)
- [Architecture](#-architecture)
- [Prerequisites](#-prerequisites)
- [Installation](#-installation)
- [Docker Setup](#-docker-setup)
- [Usage](#-usage)
  - [Basic Examples](#basic-examples)
  - [Channel Input Methods](#channel-input-methods)
  - [Output Formats](#output-formats)
  - [All CLI Options](#all-cli-options)
- [SQL Database Integration](#-sql-database-integration)
- [Project Structure](#-project-structure)
- [Testing](#-testing)
- [Output Examples](#-output-examples)
- [Contributing](#-contributing)
- [License](#-license)

---

## 🔍 Overview

**yt-scrape** is a modular, scalable Python tool that automates the extraction of public metadata from YouTube channels using [Playwright](https://playwright.dev/python/) browser automation. It navigates to each channel's page, opens the "About" modal, and extracts structured data including:

| Field | Example |
|-------|---------|
| **Channel ID** | `UC9x0AN7BWHpCDHSm9NiJFJQ` |
| **URL** | `www.youtube.com/@NetworkChuck` |
| **Location** | `United States` |
| **Member Since** | `Joined Apr 27, 2014` |
| **Subscribers** | `5.24M subscribers` |
| **Videos** | `589 videos` |

And from the `/videos` tab, it seamlessly extracts up to your specified `--max-videos`:

| Field | Example |
|-------|---------|
| **Channel ID** | `UC9x0AN7BWHpCDHSm9NiJFJQ` |
| **URL** | `www.youtube.com/watch?v=G3jvn7n-68Y` |
| **Title** | `i didn't want to like this....` |
| **Duration** | `17:43` |
| **Views** | `276339` |
| **Published**| `3 weeks ago` |

Results are exported to **timestamped files** (so successive runs never overwrite previous data) in your choice of CSV, TXT, Excel, or JSON format.

---

## ✨ Features

### 🎯 Multi-Channel Batch Scraping
Scrape one channel or hundreds — the tool processes them sequentially with a single browser instance for efficiency.

### 📥 Flexible Channel Input
- **CLI arguments**: Type channel names directly on the command line.
- **File loading**: Read channel names from a text file (one per line, supports comments).
- **Combined mode**: Use both sources simultaneously — duplicates are automatically removed.

### 🎛️ Interactive Scraping Modes
Choose exactly what data you want to extract:
- **General**: Scrapes only channel metadata (subscribers, location, etc.).
- **Videos**: Scrapes only the channel's recent videos.
- **Both**: Scrapes both channel metadata and videos.
*If you don't provide a mode via the CLI (`--mode`), a colorful interactive prompt will ask you.*

### 📊 Multi-Format Export
Export results to any of four formats, all with automatic timestamps:

| Format | File | Use Case |
|--------|------|----------|
| `csv` | `yt_scrape_channels_...csv` & `yt_scrape_videos_...csv` | Data analysis, spreadsheets |
| `txt` | `yt_scrape_channels_...txt` & `yt_scrape_videos_...txt` | Quick reading, sharing |
| `xlsx` | `yt_scrape_...xlsx` (consolidated and separate video files) | Professional reports (multi-sheet) |
| `json` | `yt_scrape_channels_...json` & `yt_scrape_videos_...json` | Developers, API integration |

*Or pass `-o all` to generate all four formats simultaneously!*

### 📂 Dynamic Output Architecture
The tool organizes your exports dynamically based on your chosen scraping mode:
- **General Mode**: Saves all metadata and screenshots into a single consolidated folder (e.g., `output/yt_scrape_general_2026-05-05_120000/`).
- **Videos Mode**: Creates a dedicated folder for *each channel* (e.g., `output/NetworkChuck_2026-05-05_120000/`), containing its specific video exports and screenshot.

### 📝 Centralized Persistent Logging
A built-in custom dual-logger writes a visually pleasing summary to your console while simultaneously preserving a permanent execution log inside `output/logs/`.

### 📸 Per-Channel Screenshots
Every scraped channel can optionally have a full-page screenshot saved automatically to its respective folder. This can be toggled interactively or via CLI flags (`--screenshots` / `--no-screenshots`). Defaults to False.

### 📈 Dual Progress Bars
A `tqdm`-powered nested progress bar shows real-time scraping progress. A global bar tracks overall batch progress while a per-channel bar ticks smoothly as data is extracted and videos are dynamically loaded via infinite scroll. The bars are mathematically weighted to reflect exactly what mode you are scraping in.

### 🛡️ Smart Anti-Blocking
Built-in logic automatically detects and bypasses Google/YouTube cookie-consent walls. Playwright is aggressively configured to force an `en-US` locale so the scraper never fails due to regional language translations (e.g. `[...more]` vs `[...más]`).

### 🧪 Comprehensive Test Suite
147 unit tests covering every module — all runnable **without a browser** thanks to dependency injection and mocking.

---

## 🏗 Architecture

```
╔══════════════════════════════════════════════════════════════════════════════════════╗
║                                yt-scrape · System Architecture                       ║
╚══════════════════════════════════════════════════════════════════════════════════════╝

  [ 1. ENTRY POINTS ] ───────────────────────────────────────────────────────── cli.py ──┐
  │  • CLI: python main.py [channels] [-f file] [--mode]                               │
  │  • Interactive: python main.py (triggers wizard if no args)                        │
  └──────────────────────────────────────┬─────────────────────────────────────────────┘
                                         │  argparse.Namespace
                                         ▼
  [ 2. INPUT RESOLVER ] ─────────────────────────────────────────────────── channels.py ──┐
  │  ┌──────────────────────┐      ┌──────────────────────┐      ┌──────────────────┐  │
  │  │   File/Arg Loader    │ ──▶  │  Sanitization Layer  │ ──▶  │    Deduplicator  │  │
  │  │  • .txt parsing      │      │  • Strip @ handles   │      │  • Case-folding  │  │
  │  │  • Comment filtering │      │  • URL extraction    │      │  • Order-keeping │  │
  │  └──────────────────────┘      └──────────────────────┘      └──────────────────┘  │
  └──────────────────────────────────────┬─────────────────────────────────────────────┘
                                         │  List[ValidatedChannel]
                                         ▼
  [ 3. SCRAPING ENGINE ] ─────────────────────────────────────────────────── scraper.py ──┐
  │  ┌──────────────────────────────────────────────────────────────────────────────┐  │
  │  │  Orchestrator: scrape_channels() (Multi-progress bar via tqdm)               │  │
  │  └───────┬──────────────────────────────┬──────────────────────────────┬────────┘  │
  │          ▼                              ▼                              ▼           │
  │  ┌───────────────┐              ┌───────────────┐              ┌───────────────┐   │
  │  │   METADATA    │              │    VIDEOS     │              │    SHORTS     │   │
  │  │  • /about     │              │  • /videos    │              │  • /shorts    │   │
  │  │  • Sub counts │              │  • Inf Scroll │              │  • Inf Scroll │   │
  │  │  • Screenshots│              │  • Metadata   │              │  • Views/URLs │   │
  │  └───────────────┘              └───────────────┘              └───────────────┘   │
  │                                                                                    │
  │  [ Drivers: Playwright (Firefox Headless) | Logic: JS Selectors | Res: parse_count ]│
  └──────────────────────────────────────┬─────────────────────────────────────────────┘
                                         │  Data Objects (Channel/Video/Short)
                                         ▼
  [ 4. DATA EXPORT ] ───────────────────────────────────────────────────── exporters.py ──┐
  │  ┌───────────────┐      ┌───────────────┐      ┌───────────────┐      ┌──────────┐  │
  │  │     CSV       │      │     JSON      │      │     XLSX      │      │   TXT    │  │
  │  │ Flat files    │      │ Nested Dicts  │      │ Multi-Sheet   │      │ Summary  │  │
  │  └───────────────┘      └───────────────┘      └───────────────┘      └──────────┘  │
  └──────────────────────────────────────┬─────────────────────────────────────────────┘
                                         │  I/O Operations
                                         ▼
  [ 5. OUTPUT DIRECTORY ] ──────────────────────────────────────────────────── /output ──┐
  │  output/                                                                           │
  │  ├── logs/yt_scrape_YYMMDD.log                                                     │
  │  ├── GLOBAL_REPORT_YYMMDD/          <-- (Consolidated data for all channels)       │
  │  │   └── all_videos.xlsx, all_shorts.csv, etc.                                     │
  │  └── CHANNEL_NAME_YYMMDD/           <-- (Granular per-channel reports)             │
  │      └── screenshot.png, channel_videos.json, etc.                                 │
  └────────────────────────────────────────────────────────────────────────────────────┘

  [ GLOBAL UTILITIES ] ────────────────────────────────────────────────────────────────┐
  │  • Logger: Concurrent logging to console + file                                    │
  │  • Error Handler: Try/Except decorators for selector timeouts                      │
  │  • Signal Handler: Clean exit on Ctrl+C (closes Playwright browser)                │
  └────────────────────────────────────────────────────────────────────────────────────┘
```

Each layer has a **single responsibility** and communicates through well-typed data structures:

| Layer | Module | Responsibility | Key Data Contract |
|-------|--------|----------------|-------------------|
| 1 | `cli.py` | Parse & validate all CLI arguments; run interactive prompts | `argparse.Namespace` |
| 2 | `channels.py` | Load, validate, and deduplicate channel name lists | `list[str]` |
| 3 | `scraper.py` | Drive Playwright to extract channel/video/shorts metadata | `ChannelData`, `VideoData`, `ShortData` |
| 4 | `exporters.py` | Serialize data structs to timestamped files in all formats | `Path` objects |
| 5 | `logger.py` | Structured dual-output logging (console + rotating file) | `logging.Logger` |

### 🧩 Architecture Pattern: Pipeline (Pipes and Filters)

`yt-scrape` is built on the **Pipeline architectural pattern**, also known in the academic literature as **Pipes and Filters**. This is the same fundamental pattern used by Unix shells (`cat file | grep foo | sort | uniq`), ETL data pipelines, and compiler front-ends.

#### What is the Pipeline Pattern?

In a Pipeline architecture, data flows through a sequence of **independent processing stages** (called *filters*). Each filter:

1. **Receives** well-defined input from the previous stage.
2. **Transforms** the data according to its single responsibility.
3. **Emits** well-defined output to the next stage.
4. Has **no knowledge** of what came before it or what comes after it.

The stages are connected by **pipes** — in this project, standard Python data structures (strings, lists, dataclasses) act as the pipes between filters.

```
[User Input] ─▶ [cli.py] ─▶ [channels.py] ─▶ [scraper.py] ─▶ [exporters.py] ─▶ [Output Files]
               Filter 1      Filter 2           Filter 3          Filter 4
```

#### How Each Module Fits the Pattern

| Stage | Filter Role | Input Pipe | Output Pipe |
|-------|------------|------------|-------------|
| `cli.py` | **Command Resolver** — Translates raw terminal input into a structured configuration object. Handles interactive prompts and `--flag` validation. | `sys.argv` (raw strings) | `argparse.Namespace` |
| `channels.py` | **Input Sanitizer** — Loads channel names from files and/or CLI args, strips `@` symbols, removes duplicates, and enforces case-insensitive uniqueness. | `Namespace` + text files | `list[str]` |
| `scraper.py` | **Data Extractor** — The core filter. Drives a headless Firefox browser via Playwright, navigates YouTube's DOM, and extracts structured metadata via XPath / CSS selectors and JavaScript evaluation. | `list[str]` | `list[ChannelData]`, `list[VideoData]`, `list[ShortData]` |
| `exporters.py` | **Data Serializer** — Converts in-memory Python dataclass instances into persistent files in the user's chosen format(s). Handles directory layout, timestamped filenames, and multi-sheet XLSX construction. | Dataclass lists | Timestamped files on disk |
| `logger.py` | **Cross-Cutting Concern** — Not a pipeline stage itself, but a shared utility injected into every stage to provide consistent, timestamped, dual-output (console + file) logging. | Any message string | Console stdout + `.log` file |

#### Why the Pipeline Pattern?

This architecture was chosen deliberately for the following engineering reasons:

- **Separation of Concerns** — Each module does exactly one thing. You can read, test, or replace any single stage without touching the others. For example, swapping `playwright` for a different browser library only affects `scraper.py`.

- **Testability** — Because each filter is independent, all 147 unit tests run **without a live browser**. Playwright is replaced by `MagicMock` objects that simulate the DOM. No network calls, no dependencies on YouTube's availability.

- **Composability** — Scrape modes (`general`, `videos`, `shorts`, `everything`) are implemented by controlling which filters participate and with what parameters — not by branching logic inside a monolithic function.

- **Data Immutability** — Data crosses stage boundaries as frozen-like Python `dataclass` objects (`ChannelData`, `VideoData`, `ShortData`). This prevents accidental mutation between stages and makes the data flow explicit and auditable.

#### Supplementary SOLID Principles Applied

Beyond the Pipeline pattern, the codebase applies multiple principles from the **SOLID** design guidelines:

| Principle | How it's Applied |
|-----------|-----------------|
| **S** — Single Responsibility | Each module (and each function within it) has exactly one reason to change. `export_csv()` only writes CSV; `parse_count()` only parses numbers. |
| **O** — Open/Closed | Adding a new export format (e.g. Parquet) requires only adding a new exporter function and registering it in `_EXPORTERS` — no existing code changes. |
| **L** — Liskov Substitution | `ChannelData`, `VideoData`, and `ShortData` share the `field_names()` / `to_list()` interface, so all exporters can handle any data type uniformly. |
| **I** — Interface Segregation | `scrape_channel()`, `scrape_channel_videos()`, and `scrape_channel_shorts()` are distinct functions — callers only depend on what they actually use. |
| **D** — Dependency Inversion | `scrape_channel()` receives a `Page` object (the browser tab) as a parameter rather than creating it internally. This enables unit tests to inject a mock without any browser startup. |

#### Data Transfer Objects (DTOs)

The three dataclasses are the **contracts** between pipeline stages:

```python
@dataclass
class ChannelData:
    channel_id: str       # Immutable YouTube Channel ID
    channel: str          # Channel handle (no @)
    url: str              # Website URL
    location: str         # Country/region
    member_since: str     # Join date
    subscribers: int      # Numeric subscriber count
    videos: int           # Total video count

@dataclass
class VideoData:
    channel_id: str       # Immutable YouTube Channel ID
    channel: str          # Parent channel handle
    title: str            # Video title
    url: str              # Full YouTube watch URL
    duration: str         # HH:MM:SS
    views: int            # Numeric view count
    published: str        # Relative date ("3 weeks ago")

@dataclass
class ShortData:
    channel_id: str       # Immutable YouTube Channel ID
    channel: str          # Parent channel handle
    title: str            # Short title
    url: str              # Full YouTube shorts URL
    views: int            # Numeric view count
```

All three share a common `field_names()` / `to_list()` interface, which is why every exporter (CSV, TXT, JSON, XLSX) can handle all three types without format-specific code.

---

## 📦 Prerequisites

Before installing `yt-scrape`, ensure your environment meets the following requirements.

### 🖥️ System Requirements

| Requirement | Minimum Version | Tested On | Notes |
|-------------|----------------|-----------|-------|
| **Operating System** | Linux / macOS / Windows | Ubuntu 22.04+, macOS 13+, Windows 10+ | WSL2 is supported on Windows |
| **Python** | **≥ 3.10** | Python 3.12.3 | Required for `match` syntax, `X \| Y` union types, and `BooleanOptionalAction` |
| **RAM** | 512 MB free | — | Playwright Firefox requires ~200 MB per browser instance |
| **Disk Space** | ~500 MB | — | Playwright downloads a full Firefox binary on first install |
| **Internet** | Required at runtime | — | The scraper fetches live YouTube pages |

> **Python 3.10+ is mandatory.** The codebase uses `X | Y` type union syntax (PEP 604) and `argparse.BooleanOptionalAction` (Python 3.9+), with `match` reserved for future use. Python 3.9 will **not** work.

---

### 📚 Runtime Dependencies

These packages are installed automatically when you run `pip install -e .` or `uv pip install -e .`:

| Package | Version | Role |
|---------|---------|------|
| **`playwright`** | `~= 1.40` (tested 1.58) | Headless browser automation — drives Firefox to navigate YouTube |
| **`tqdm`** | `~= 4.60` (tested 4.67) | Dual nested progress bars during scraping |
| **`openpyxl`** | `~= 3.1` (tested 3.1.5) | XLSX workbook creation with multi-sheet support |

---

### 🛠️ Development Dependencies (optional)

Required only if you plan to run tests or contribute to the codebase:

| Package | Version | Role |
|---------|---------|------|
| **`pytest`** | `~= 8.0` | Test runner for all 147 unit tests |
| **`pytest-playwright`** | `~= 0.4` | Playwright fixtures for pytest (used for import compatibility) |
| **`ruff`** | `~= 0.4` | Linter and code formatter (replaces flake8 + black + isort) |

Install the dev extras with:

```bash
uv pip install -e ".[dev]"
# or
pip install -e ".[dev]"
```

---

### 🌐 Browser Requirement

`yt-scrape` uses **Playwright with Firefox** to render YouTube pages (YouTube requires JavaScript, so static HTTP requests are not sufficient).

After installing the Python packages, you **must** install the Firefox browser binary:

```bash
playwright install firefox
```

> **Note**: Only Firefox is needed. Chromium and WebKit are **not** required and do not need to be installed.

---

### ⚙️ Recommended Tooling

| Tool | Version | Why Recommended |
|------|---------|-----------------|
| **`uv`** | Latest (tested 0.11.1) | 10–100× faster than `pip` for environment creation and package installation. Replaces `pip` + `venv` + `pip-tools` in a single command. |
| **`git`** | ≥ 2.30 | Required to clone the repository |

Install `uv` (if not already installed):

```bash
# Linux / macOS
curl -LsSf https://astral.sh/uv/install.sh | sh

# Windows (PowerShell)
powershell -ExecutionPolicy ByPass -c "irm https://astral.sh/uv/install.ps1 | iex"
```

---

### ✅ Quick Pre-flight Check

Run this one-liner to verify your environment before installation:

```bash
python3 --version && uv --version && git --version
```

Expected output (versions may differ):

```
Python 3.12.3
uv 0.11.1 (x86_64-unknown-linux-gnu)
git version 2.43.0
```

---

## 🚀 Installation

> **Tip**: The recommended toolchain is `uv` + `python 3.10+`. If you prefer plain `pip`, see the alternative steps below each `uv` command.

---

### Step 1 — Clone the Repository

```bash
git clone https://github.com/Alexoat76/yt-scrape.git
cd yt-scrape
```

---

### Step 2 — Create a Virtual Environment

**Recommended — using `uv` (fastest):**

```bash
uv venv
```

**Alternative — using standard Python:**

```bash
python3 -m venv .venv
```

---

### Step 3 — Activate the Virtual Environment

| Platform | Command |
|----------|---------|
| **Linux / macOS** | `source .venv/bin/activate` |
| **Windows (CMD)** | `.venv\Scripts\activate.bat` |
| **Windows (PowerShell)** | `.venv\Scripts\Activate.ps1` |

You should see `(.venv)` appear at the start of your terminal prompt.

---

### Step 4 — Install Python Dependencies

**Recommended — using `uv` (10–100× faster than pip):**

```bash
# Runtime only
uv pip install -e .

# Runtime + development tools (tests, linter)
uv pip install -e ".[dev]"
```

**Alternative — using `pip`:**

```bash
# Runtime only
pip install -e .

# Runtime + development tools
pip install -e ".[dev]"
```

---

### Step 5 — Install the Playwright Firefox Browser

`yt-scrape` uses Playwright to render JavaScript-heavy YouTube pages. You must download the Firefox binary once after the Python packages are installed:

```bash
playwright install firefox
```

> **Note**: Only Firefox is needed. Chromium and WebKit do **not** need to be installed.

> **Linux system dependencies**: On some Linux distributions (e.g. minimal Ubuntu Server), Playwright may require additional system libraries. If you see a warning, run:
> ```bash
> playwright install-deps firefox
> ```

---

### ✅ Step 6 — Verify the Installation

Run the built-in help command to confirm everything is wired up correctly:

```bash
python main.py --help
```

You should see the full `yt-scrape` CLI help output. Then optionally run the test suite to verify all 147 unit tests pass:

```bash
pytest tests/
```

Expected output:

```
========================= 147 passed in X.XXs =========================
```

---

## 🐳 Docker Setup

`yt-scrape` is fully Dockerized, making it instantly portable across Windows, Mac, and Linux without worrying about Python versions or browser binary dependencies.

**Prerequisites:** You must have [Docker Desktop](https://www.docker.com/) (or Docker Engine + Compose) installed.

### Run with Docker Compose

We've provided a `docker-compose.yml` that handles all volume mounts automatically so your output files and databases are securely persisted to your local machine.

1. **Build the image (Only needed once or after updating code):**
   ```bash
   docker compose build
   ```
2. **Run a scrape:**
   ```bash
   # You simply append your normal CLI arguments to the end of the command!
   docker compose run --rm scraper NetworkChuck -o csv --max-videos 10
   ```
3. **Scrape from a local text file:**
   Because `channels.txt` is mounted as a volume in `docker-compose.yml`, you can edit it locally and instantly scrape it via Docker:
   ```bash
   docker compose run --rm scraper -f channels.txt --output json
   ```
4. **Where did the files go?**
   Because of the volume mounts, the exported files will appear immediately in your local `./output` folder, and the database will be updated in `./yt_scrape.db` right on your host machine!

---

## 💻 Usage

### Basic Examples

```bash
# Display help and all available arguments
python main.py --help

# Run interactively (will prompt for scrape mode, output format, and screenshots)
python main.py NetworkChuck

# Scrape a single channel and bypass prompts using explicit flags
python main.py NetworkChuck --mode both --output json --screenshots

# Scrape multiple channels
python main.py NetworkChuck Google FaztCode

# Scrape from a file
python main.py -f channels.txt

# Combine CLI channels with a file (duplicates auto-removed)
python main.py FaztCode -f channels.txt

# Choose output format explicitly
python main.py NetworkChuck -o xlsx
python main.py NetworkChuck -o txt

# Export to ALL formats at once
python main.py NetworkChuck -o all

# Watch the browser in action (non-headless)
python main.py NetworkChuck --no-headless

# Custom output directory
python main.py NetworkChuck --output-dir results
```

### 🐳 Docker Equivalent Commands
Any `python main.py` command can be seamlessly replaced with `docker compose run --rm scraper`.

```bash
# Display help
docker compose run --rm scraper --help

# Scrape a single channel to CSV
docker compose run --rm scraper NetworkChuck -o csv

# Scrape multiple channels from a file
docker compose run --rm scraper -f channels.txt --output json
```

### Channel Input Methods

#### Method 1: CLI Arguments
Pass channel names directly — no file needed:

```bash
python main.py NetworkChuck Google FaztCode
```

#### Method 2: Text File
Create a `channels.txt` file (one channel per line):

```text
# My YouTube channels to scrape
NetworkChuck
Google
FaztCode
```

Then run:

```bash
python main.py -f channels.txt
```

#### Method 3: Combined (CLI + File)
The ultimate flexibility — load a base list from a file and add more from the CLI:

```bash
python main.py ExtraChannel AnotherChannel -f channels.txt
```

> **Deduplication**: If a channel appears in both sources, it's scraped only once. Comparison is case-insensitive.

### Output Formats

| Flag | Format | Example Output |
|------|--------|----------------|
| `-o csv` | Comma-separated values | Standard spreadsheet format |
| `-o txt` | Human-readable report | Formatted text blocks |
| `-o xlsx` | Styled Excel workbook | Bold headers, auto-width columns, multi-sheet |
| `-o json` | JSON format | Machine-readable for developers and APIs |
| `-o all` | All of the above | Generates all 4 formats simultaneously |

### All CLI Options

| Option | Short | Default | Description |
|--------|-------|---------|-------------|
| `channels` | — | — | Channel names (positional, zero or more) |
| `--file` | `-f` | `None` | Path to channel-list text file |
| `--output` | `-o` | `None` | Export format: `txt`, `csv`, `xlsx`, `json`, or `all` |
| `--mode` | — | `None` | Scrape mode: `general`, `videos`, `shorts`, `everything` |
| `--max-videos`| — | `None` | Maximum videos to scrape per channel (Defaults to 10) |
| `--output-dir` | — | `output` | Directory for output files |
| `--headless` | — | `True` | Run browser without visible window |
| `--no-headless` | — | — | Show the browser window |
| `--screenshots` | — | `None` | Capture channel screenshots (Defaults to False) |
| `--no-screenshots`| — | — | Explicitly disable channel screenshots |
| `--destination` | — | `None` | Output destination: `files`, `database`, `both` |

> **Interactive Prompts**: If you do not provide `--mode`, `--output`, `--destination`, `--screenshots`, or `--max-videos` when applicable, the CLI will launch a colorful interactive prompt to ask you for your preferences.

### Graceful Interruption

You can safely interrupt the program at any time (during interactive prompts or while actively scraping) by pressing **`Ctrl+C`** on Windows/Linux or **`Cmd+C`** on Mac. The application catches the `KeyboardInterrupt` globally and will shut down cleanly with a red warning message:
`Operation cancelled by user. Exiting gracefully...`
This prevents messy error traces and ensures Playwright instances close safely.

---

## 🗄️ SQL Database Integration

`yt-scrape` natively supports directly persisting data to a relational SQL database. 

It implements a "stateless scraping" design: you can scrape the same channels repeatedly, and the database will automatically **deduplicate** videos/shorts and **upsert** (update) the channel statistics (subscribers, views, video counts) to their latest numbers without any complex delta-logic or configuration needed.

### Setup

To use the database functionality, you must provide a connection string via an environment variable.

1. Copy `.env.example` to a new file named `.env` in the root of the project:
   ```bash
   cp .env.example .env
   ```
2. Edit the `.env` file and uncomment the `DATABASE_URL` that matches your database engine.

**Supported Databases:**
- **SQLite (Default)**: `sqlite:///yt_scrape.db` — Works immediately out of the box with zero external servers.
- **PostgreSQL**: Uncomment in `.env` (`postgresql+psycopg2://user:pass@localhost:5432/dbname`)
- **MySQL**: Uncomment in `.env` (`mysql+pymysql://user:pass@localhost:3306/dbname`)

### Zero-Config Operation

When you run the script and select `[2] Database only` or `[3] Files + Database` from the interactive CLI, `yt-scrape` will connect to your database.

If the tables (`channels`, `videos`, `shorts`) do not exist, they will be **automatically created** on the first run. You never have to manually run `CREATE TABLE` scripts!

### Querying the Default Database

If you stick with the default SQLite database, you can view your scraped data instantly directly from your terminal using the `sqlite3` CLI tool.

1. Install it if you don't have it: `sudo apt install sqlite3` (Linux) or `brew install sqlite3` (Mac).
2. Open the database:
   ```bash
   sqlite3 yt_scrape.db
   ```
3. Run queries (don't forget the semicolon `;`):
   ```sql
   -- Turn on column formatting
   .headers on
   .mode column
   
   -- View channels
   SELECT channel, subscribers, videos FROM channels;
   
   -- View videos
   SELECT title, views, duration FROM videos;
   
   -- Exit
   .quit
   ```

---

## 📂 Project Structure

```
yt-scrape/
├── main.py                  # 🚀 Entry point — orchestrates the pipeline
├── yt-scrape.py             # 🔗 Legacy wrapper (backward compatibility)
├── channels.txt             # 📝 Example channel-list input file
├── pyproject.toml           # 📦 Modern build system and dependencies
├── README.md                # 📖 This file
│
├── yt_scrape/               # 📦 Core package
│   ├── __init__.py          #    Package metadata and docstring
│   ├── cli.py               #    CLI argument parsing (argparse)
│   ├── channels.py          #    Channel loading, validation, merging
│   ├── scraper.py           #    Playwright-based scraping engine
│   └── exporters.py         #    Multi-format file export
│
├── tests/                   # 🧪 Test suite (147 tests)
│   ├── __init__.py
│   ├── test_cli.py          #    CLI argument parsing tests
│   ├── test_channels.py     #    Channel loading/merging tests
│   ├── test_scraper.py      #    Scraper + screenshot tests
│   └── test_exporters.py    #    Export format tests
│
└── output/                  # 📁 Generated output (git-ignored)
    ├── logs/
    │   └── yt_scrape_2026-05-05_120000.log
    ├── yt_scrape_general_2026-05-05_120000/
    │   ├── yt_scrape_channels_...csv
    │   ├── yt_scrape_all_videos_...csv
    │   ├── yt_scrape_all_shorts_...csv
    │   └── screenshots/
    └── NetworkChuck_2026-05-05_120000/
        ├── yt_scrape_videos_NetworkChuck_...csv
        ├── yt_scrape_shorts_NetworkChuck_...csv
        └── NetworkChuck.png
```

---

## 🧪 Testing

The test suite contains **147 unit tests** organized across 4 test modules. All tests run **without a browser** — Playwright is fully mocked using `unittest.mock.MagicMock`.

### Run All Tests

```bash
pytest tests/ -v
```

### Expected Output

```
tests/test_cli.py          ✓ 13 passed
tests/test_channels.py     ✓ 19 passed
tests/test_exporters.py    ✓ 24 passed
tests/test_scraper.py      ✓ 21 passed
─────────────────────────────────────────
                     Total: 147 passed ✅
```

### Test Coverage by Module

| Module | Tests | What's Covered |
|--------|-------|----------------|
| `cli.py` | 13 | Argument parsing, defaults, validation, error cases |
| `channels.py` | 19 | File loading (comments, blanks, missing files), validation (`@` stripping, empty names), merging (dedup, case-insensitive, order) |
| `scraper.py` | 21 | `ChannelData` dataclass, `_safe_text` helper, `_take_screenshot` (dir creation, failure handling), `scrape_channel` (URL navigation, button clicks, timeouts, errors, screenshot toggle) |
| `exporters.py` | 24 | Filename generation, TXT report content, CSV headers/rows, XLSX headers/rows/styling/sheet title, dispatcher routing, directory creation, invalid format rejection |

### Run a Specific Test File

```bash
pytest tests/test_scraper.py -v
```

### Run Tests Matching a Pattern

```bash
pytest tests/ -v -k "screenshot"
```

---

## 📄 Output Examples

### CSV Output

```csv
channel_id,channel,url,location,member_since,subscribers,videos
UC9x0AN7BWHpCDHSm9NiJFJQ,NetworkChuck,www.youtube.com/@NetworkChuck,United States,"Joined Apr 27, 2014",5.24M subscribers,589 videos
UCK8sQmJBp8GCxrIGXEOa2vQ,Google,www.youtube.com/@Google,N/A,"Joined Sep 18, 2005",14.2M subscribers,"2,646 videos"
UCG1hR1F-R6a80L6j5FnbUGA,FaztCode,www.youtube.com/@FaztCode,Peru,"Joined May 16, 2017",309K subscribers,"1,012 videos"
```

And for videos (e.g. `yt_scrape_videos_...csv`):
```csv
channel_id,channel,title,url,duration,views,published
UC9x0AN7BWHpCDHSm9NiJFJQ,NetworkChuck,i didn't want to like this....,https://www.youtube.com/watch?v=G3jvn7n-68Y,17:43,276339,3 weeks ago
UC9x0AN7BWHpCDHSm9NiJFJQ,NetworkChuck,the WORST hack of 2026,https://www.youtube.com/watch?v=eGSsoSEppNU,11:00,475939,1 month ago
```

### TXT Output

```
============================================================
  YouTube Channel Scrape Report
  Generated: 2026-05-04 20:24:32
============================================================

--- Channel 1: @NetworkChuck ---
  Channel ID   : UC9x0AN7BWHpCDHSm9NiJFJQ
  URL          : www.youtube.com/@NetworkChuck
  Location     : United States
  Member Since : Joined Apr 27, 2014
  Subscribers  : 5.24M subscribers
  Videos       : 589 videos

--- Channel 2: @Google ---
  Channel ID   : UCK8sQmJBp8GCxrIGXEOa2vQ
  URL          : www.youtube.com/@Google
  Location     : N/A
  Member Since : Joined Sep 18, 2005
  Subscribers  : 14.2M subscribers
  Videos       : 2,646 videos

============================================================
  Total channels scraped: 2
============================================================
```

### XLSX Output

The Excel export includes:
- **Styled headers** — Bold white text on red background
- **Auto-adjusted column widths** — No manual resizing needed
- **Sheet structure** — Separate sheets for "Channels" and "Videos"

### JSON Output

```json
[
  {
    "channel_id": "UC9x0AN7BWHpCDHSm9NiJFJQ",
    "channel": "NetworkChuck",
    "url": "www.youtube.com/@NetworkChuck",
    "location": "United States",
    "member_since": "Joined Apr 27, 2014",
    "subscribers": "5.24M subscribers",
    "videos": "589 videos"
  }
]
```

And for videos (e.g. `yt_scrape_videos_...json`):
```json
[
  {
    "channel_id": "UC9x0AN7BWHpCDHSm9NiJFJQ",
    "channel": "NetworkChuck",
    "title": "i didn't want to like this....",
    "url": "https://www.youtube.com/watch?v=G3jvn7n-68Y",
    "duration": "17:43",
    "views": 276339,
    "published": "3 weeks ago"
  }
]
```

---

## 🤝 Contributing

1. **Fork** the repository
2. **Create** a feature branch: `git checkout -b feature/my-feature`
3. **Write tests** for any new functionality
4. **Ensure** all 147+ tests pass: `pytest tests/ -v`
5. **Commit** with clear messages: `git commit -m "feat: add amazing feature"`
6. **Push** and open a Pull Request

### Code Standards

- The codebase strictly adheres to **PEP-8**. Run `ruff check .` to verify and `ruff format .` to format.
- All modules and public functions must have **comprehensive docstrings**
- Follow the existing architecture: one module per responsibility
- All new features must include **unit tests**
- Use **type hints** on all function signatures

---

## 📜 License

This project is licensed under the **MIT License** — see the [LICENSE](LICENSE) file for details.

---

<p align="center">
  Made with ❤️ using <a href="https://playwright.dev/python/">Playwright</a> and Python
</p>
