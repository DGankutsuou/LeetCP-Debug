<div align="center">

# leetCP Debug

**A zero-login, single-laptop walk-up debugging arena built for the leetCP club.**

*Sit down. Spot the bug. Hit `Ctrl+Enter`. Squash it.*

![Languages](https://img.shields.io/badge/Languages-C%20%7C%20Python%20%7C%20x86__64%20ASM-c47218?style=flat-square&labelColor=181715)
![Challenges](https://img.shields.io/badge/Challenges-27%20(9%C3%973)-6ba37a?style=flat-square&labelColor=181715)
![Auth](https://img.shields.io/badge/Auth-None%20%E2%80%94%20Zero%20Login-c9943e?style=flat-square&labelColor=181715)
![Docker](https://img.shields.io/badge/Docker-Multi--Arch%20amd64%20%7C%20arm64-c45c52?style=flat-square&labelColor=181715)

---

**Overview (`README.md`)** · [User & Booth Guide (`USR_README.md`)](USR_README.md) · [Developer Guide (`DEV_README.md`)](DEV_README.md) · [Offline Deep Dive (`docs/project-deep-dive.html`)](docs/project-deep-dive.html) · [Quick Start](#quick-start-run-locally) · [Challenge Index](#the-27-challenge-arena)

</div>

> [!NOTE]
> **Local-only project:** There is no hosted public deployment. To play, demo at a club table, or evaluate the codebase, clone this repository and run it locally on your laptop via Docker or Python.

---

## Why leetCP Debug Exists

At a campus club fair or study night, nobody wants to spend four minutes verifying an email address, picking a username, and fighting OAuth redirects just to debug a 12-line C program. Most online judges are built for solo, account-bound grind sessions—not a shared booth laptop where twenty students rotate through in an hour.

**leetCP Debug** strips everything down to the pure debugging loop: walk up to the browser, read a short buggy program, fix it in Monaco Editor, press `Ctrl+Enter`, watch the test cases flip to `PASS` and trigger **`BUG SQUASHED!`** with your exact `MM:SS` solve time, then tap **Reset Code** or **Random** for the next challenger.

| Dimension | Account-Gated Coding Platforms | **leetCP Debug** |
| :--- | :--- | :--- |
| **Login / Accounts** | Required (email, OAuth, cookies, session cleanup) | **Zero login, zero database, zero state** |
| **Languages** | General-purpose high-level suites | **C, Python, and Intel `x86_64` Assembly** |
| **Built-in Test Validation** | Remote cloud queue with rate limits | **Instant local compile, execute & diff** |
| **One-Click Booth Reset** | Manual code clearing & sign-out | **1-click Reset Code & Random buttons** |
| **Container Portability** | Cloud-dependent SaaS | **Self-contained multi-arch Docker image** |

---

## Key Features

| Capability | Implementation Details |
| :--- | :--- |
| **Zero Registration & Stateless** | No database, no user accounts, no cookies. Every `GET /api/challenges` reads `challenges/*.json` directly from disk and strips `solution_code` and `driver_c` before sending anything to the browser. |
| **Flat 2D Anti-Eye-Strain UI** | Strictly flat 2D design (`4px` radius, `1px` borders, zero shadows/gradients) in a warm low-blue-light palette designed to reduce halation under bright booth lights: App `#181715`, Panels `#21201d`, Editor `#141311`, Primary Action `#c47218`, Easy `#6ba37a`, Medium `#c9943e`, Hard/Error `#c45c52`. |
| **Monaco Editor + Custom ASM Grammar** | Loads Monaco Editor `0.52.2` with a custom `leetcp-warm-dark` theme, 4-space indentation, no minimap, `Ctrl+Enter` / `Cmd+Enter` run binding, a custom Monarch tokenizer for Intel `asm_x86_64` (`;` comments, instructions, `rax`–`r15` registers, directives, labels), and a clean `<textarea>` fallback if the CDN is unreachable. |
| **Strict C Compilation** | Compiles every C submission with `gcc -O0 -Wall -Wextra -Werror`, turning subtle bugs (like assignments inside `if` conditions) into immediate compiler diagnostics. |
| **Multi-Arch `x86_64` Intel Assembly** | Assembles student NASM ELF64 functions, statically links them with a hidden C driver (`-static -z noexecstack`), and runs them natively on `x86_64`/`amd64` or seamlessly through `qemu-x86_64-static` on `arm64`/`aarch64` (including Apple Silicon Docker). |
| **Resource-Bounded Execution** | Runs every submission inside a fresh `tempfile.TemporaryDirectory()` with POSIX `RLIMIT_CPU`, `RLIMIT_AS`, `RLIMIT_FSIZE`, 2-second wall-clock timeouts, and file-backed stdout/stderr truncation so infinite loops or `printf` floods cannot hang the server. |
| **Dual-Invariant Challenge Verifier** | `verify_challenges.py` proves across all 27 challenges that every `broken_code` fails (`status != "passed"`) and every `solution_code` passes 100% of test cases cleanly. |

---

## High-Level Architecture

```mermaid
flowchart LR
    Browser["Browser UI<br/>(Monaco Editor + Vanilla JS)"]
    API["FastAPI Backend<br/>(main.py :8000)"]
    JSON[("challenges/*.json<br/>(27 Challenges)")]
    Runner["Execution Engine<br/>(runner.py + tempdir)"]
    C["GCC<br/>(-Wall -Wextra -Werror)"]
    ASM["NASM + Cross/Native GCC<br/>(+ qemu-x86_64-static on ARM64)"]
    PY["Python 3<br/>(py_compile + python3 -I)"]

    Browser -- "GET / & GET /api/challenges<br/>(stripped JSON)" --> API
    Browser -- "POST /api/run<br/>(challenge_id + code)" --> API
    API -- "Load & sanitize" --> JSON
    API -- "Run full challenge" --> Runner
    Runner -- "language: c" --> C
    Runner -- "language: asm_x86_64" --> ASM
    Runner -- "language: python" --> PY
    C --> Runner
    ASM --> Runner
    PY --> Runner
    Runner -- "PASS / FAIL / TIMEOUT /<br/>RUNTIME_ERROR / compile_error" --> API
    API -- "JSON verdict" --> Browser
```

For the complete request sequence diagram, API schemas, System V AMD64 ABI notes, and execution sandbox internals, see [DEV_README.md](DEV_README.md).

---

## Quick Start (Run Locally)

**Option A (Docker)** is the fastest cross-platform path—it works on Linux, macOS (Apple Silicon and Intel), and Windows (Docker Desktop + WSL2), and automatically installs `gcc`, `nasm`, `python3`, and the ARM64 cross-compiler + `qemu-user-static` when needed.

### Option A: Docker (Recommended)

Use the included [`Makefile`](Makefile) (or raw Docker commands below):

```bash
# 1. Clone the repository
git clone https://github.com/DGankutsuou/LeetCP-Debug.git
cd LeetCP-Debug

# 2. Build the multi-arch image and start the container on http://127.0.0.1:8000
make all

# 3. Verify all 27 challenges inside the running container
make verify
```

<details>
<summary>Makefile lifecycle shortcuts &amp; raw Docker equivalents</summary>

| Make Command | What It Does |
| :--- | :--- |
| `make up` | Replace and start container on `http://127.0.0.1:8000` (override with `PORT=8080 BIND=0.0.0.0`) |
| `make stop` / `make start` | Stop or resume the existing container without rebuilding |
| `make verify` | Run `verify_challenges.py` across all 27 challenges (uses running container or local `.venv`) |
| `make dev` | Start local Uvicorn with `--reload` using `.venv` (after `make dev-setup`) |
| `make clean` | Remove container &amp; local `__pycache__`/`*.pyc`/`*.o` clutter (keeps image &amp; `.venv`) |
| `make fclean` | Full clean: also remove Docker image and `.venv` |
| `make re` | Full rebuild from scratch (`fclean` + `build` + `up`) |
| `make help` | List every available target and configurable variable |

Raw Docker commands:

```bash
docker build -t leetcp-debug .
docker run -d --name leetcp-debug --memory=2g --cpus=2 --pids-limit=256 -p 127.0.0.1:8000:8000 leetcp-debug
docker logs -f leetcp-debug
docker rm -f leetcp-debug
```

</details>

Open **[http://localhost:8000](http://localhost:8000)** in your browser and start debugging.

### Option B: Native Local Setup (Linux / WSL2)

> [!NOTE]
> `runner.py` relies on POSIX `resource.setrlimit` and `subprocess` `preexec_fn`. On **Windows**, use **Option A (Docker)** or run inside **WSL2** rather than native Windows Python.

**1. Install system toolchains (Ubuntu / Debian):**

```bash
# On x86_64 / amd64
sudo apt-get update && sudo apt-get install -y python3 python3-venv gcc nasm

# On ARM64 / aarch64 (adds cross-linker and user-mode QEMU for x86_64 ASM)
sudo apt-get update && sudo apt-get install -y \
  python3 python3-venv gcc nasm gcc-x86-64-linux-gnu qemu-user-static
```

**2. Clone, create a virtual environment, and launch Uvicorn:**

```bash
git clone https://github.com/DGankutsuou/LeetCP-Debug.git
cd LeetCP-Debug

python3 -m venv .venv
.venv/bin/pip install -r requirements.txt

# Verify all 27 challenges before launching
.venv/bin/python verify_challenges.py

# Start the server on port 8000
.venv/bin/uvicorn main:app --host 0.0.0.0 --port 8000
```

Open **[http://localhost:8000](http://localhost:8000)** in your browser.

> [!IMPORTANT]
> **Editor CDN note:** Monaco Editor (`0.52.2`) is loaded from jsDelivr CDN (`cdn.jsdelivr.net`). Internet access is typically needed on first load so the browser can fetch and cache the Monaco assets. If you run completely offline without a warm browser cache, `static/app.js` automatically falls back to a built-in plain monospace `<textarea>` so challenges remain playable.

---

## The 27-Challenge Arena

All 27 challenges are balanced evenly across **3 languages × 3 difficulties × 3 problems** (every challenge includes 3 hidden/visible test cases and an optional collapsible hint—zero spoilers below):

| Language | Difficulty | ID | Title |
| :--- | :---: | :--- | :--- |
| **C** | Easy | `c_easy_01` | Equal or Not? |
| **C** | Easy | `c_easy_02` | Sum 1 to N |
| **C** | Easy | `c_easy_03` | Average of Two |
| **C** | Medium | `c_med_01` | Broken Swap |
| **C** | Medium | `c_med_02` | Reverse a String |
| **C** | Medium | `c_med_03` | Large Sum |
| **C** | Hard | `c_hard_01` | Last Element <= X |
| **C** | Hard | `c_hard_02` | Reverse Linked List |
| **C** | Hard | `c_hard_03` | qsort Comparator Bug |
| **Python** | Easy | `py_easy_01` | Sum Two Numbers |
| **Python** | Easy | `py_easy_02` | Count Evens |
| **Python** | Easy | `py_easy_03` | Factorial |
| **Python** | Medium | `py_med_01` | Find Maximum |
| **Python** | Medium | `py_med_02` | Remove Negatives |
| **Python** | Medium | `py_med_03` | Mutable Default Bucket |
| **Python** | Hard | `py_hard_01` | Late-Binding Lambdas |
| **Python** | Hard | `py_hard_02` | Aliased Grid Rows |
| **Python** | Hard | `py_hard_03` | Floating-Point Drift |
| **ASM `x86_64`** | Easy | `asm_easy_01` | Add Two Numbers (ASM) |
| **ASM `x86_64`** | Easy | `asm_easy_02` | Max of Two (ASM) |
| **ASM `x86_64`** | Easy | `asm_easy_03` | Square a Number (ASM) |
| **ASM `x86_64`** | Medium | `asm_med_01` | Sum Array (ASM) |
| **ASM `x86_64`** | Medium | `asm_med_02` | Signed Division (ASM) |
| **ASM `x86_64`** | Medium | `asm_med_03` | String Length (ASM) |
| **ASM `x86_64`** | Hard | `asm_hard_01` | Caller-Saved Clobber (ASM) |
| **ASM `x86_64`** | Hard | `asm_hard_02` | Recursive Factorial (ASM) |
| **ASM `x86_64`** | Hard | `asm_hard_03` | Signed Array Max (ASM) |

---

## Project Structure

```text
LeetCP-Debug/
├── main.py                  # FastAPI app: /, /static, GET /api/challenges, POST /api/run
├── runner.py                # Isolated C, ASM x86_64 (native & QEMU), and Python runner
├── verify_challenges.py     # Automated verifier testing broken & solution code for all 27 JSONs
├── requirements.txt         # Minimal Python dependencies (fastapi, uvicorn)
├── Makefile                 # Docker & local dev lifecycle targets (build, up, verify, dev, clean, fclean, re)
├── Dockerfile               # Multi-arch ubuntu:24.04 image (non-root runner user, port 8000)
├── .dockerignore            # Excludes .venv, __pycache__, *.pyc, .git, docs from build context
├── .gitignore               # Ignores .venv/, bytecode, .env, and local private notes
├── challenges/              # 27 self-contained challenge JSON files (9 C, 9 Python, 9 ASM)
│   ├── asm_{easy,med,hard}_0{1..3}.json
│   ├── c_{easy,med,hard}_0{1..3}.json
│   └── py_{easy,med,hard}_0{1..3}.json
├── static/
│   ├── index.html           # 100vh split-pane shell (42% assignment / 58% editor & results)
│   ├── style.css            # Strictly flat 2D warm dark anti-eye-strain stylesheet
│   ├── app.js               # Monaco loader, asm_x86_64 grammar, filters, timer, /api/run UI
│   └── favicon.webp         # Website icon served at /static/favicon.webp and /favicon.ico
├── docs/
│   └── project-deep-dive.html # Interactive offline Architecture & Engineering Deep Dive (no CDN)
├── README.md                # Project overview & quick start (this file)
├── USR_README.md            # Player handbook & club booth volunteer playbook
└── DEV_README.md            # Engineering architecture, API spec & challenge authoring guide
```

---

## Local Self-Test & Validation

Run the full dual-invariant verifier (checks that all 27 challenges exist in exact 3E/3M/3H balance per language, every `broken_code` fails, and every `solution_code` passes 3/3 test cases):

```bash
# Native (.venv)
.venv/bin/python verify_challenges.py
```

Inside Docker (`verify_challenges.py` is kept outside the minimal runtime image, so pass it in read-only or copy it into a running container):

```bash
# One-shot check against the built image
docker run --rm \
  -v "$(pwd)/verify_challenges.py:/app/verify_challenges.py:ro" \
  leetcp-debug \
  /app/.venv/bin/python /app/verify_challenges.py

# Or run inside an already-running container via docker exec
docker cp verify_challenges.py leetcp-debug:/app/verify_challenges.py
docker exec leetcp-debug /app/.venv/bin/python /app/verify_challenges.py
```

> [!TIP]
> The one-shot `docker run --rm -v ...` command mounts `verify_challenges.py` directly at `/app/verify_challenges.py` so `BASE_DIR / "challenges"` resolves automatically to `/app/challenges`.

---

## Where to Go Next

- **Playing or staffing a club booth?** Read the **[User & Booth Guide (`USR_README.md`)](USR_README.md)** for interface walkthroughs, verdict explanations, language cheat cards, themed progression routes, and the volunteer booth playbook.
- **Contributing code or authoring new bugs?** Read the **[Developer Guide (`DEV_README.md`)](DEV_README.md)** for full API specs, `runner.py` resource-limit mechanics, the multi-arch `x86_64` Assembly linking pipeline, and step-by-step challenge templates.
- **Want the full interactive textbook walkthrough?** Open **[`docs/project-deep-dive.html`](docs/project-deep-dive.html)** (*Interactive Architecture & Engineering Deep Dive — open locally in any browser, works offline*; or run `make guide` for the local path).

---

*Built with care for the **leetCP** club. Want to add a new bug or improve the arena? Open an issue or PR—just make sure `verify_challenges.py` stays green.*
