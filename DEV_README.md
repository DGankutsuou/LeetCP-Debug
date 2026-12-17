<div align="center">

# leetCP Debug — Developer & Architecture Guide

**Engineering handbook for contributors, maintainers, and challenge authors.**

![Stack](https://img.shields.io/badge/Backend-FastAPI%20%2B%20Uvicorn-c47218?style=flat-square&labelColor=181715)
![Frontend](https://img.shields.io/badge/Frontend-Vanilla%20JS%20%2B%20Monaco%200.52.2-6ba37a?style=flat-square&labelColor=181715)
![Sandbox](https://img.shields.io/badge/Execution-POSIX%20setrlimit%20%2B%20Tempdir-c9943e?style=flat-square&labelColor=181715)
![Arch](https://img.shields.io/badge/ASM%20Pipeline-ELF64%20Native%20%26%20QEMU-c45c52?style=flat-square&labelColor=181715)

---

[Overview (`README.md`)](README.md) · **Developer Guide (`DEV_README.md`)** · [User & Booth Guide (`USR_README.md`)](USR_README.md) · [Offline Deep Dive (`docs/project-deep-dive.html`)](docs/project-deep-dive.html)

</div>

## Table of Contents

1. [Design Philosophy & Constraints](#design-philosophy--constraints)
2. [Full System Architecture & Request Lifecycle](#full-system-architecture--request-lifecycle)
3. [API Reference](#api-reference)
4. [The Execution Engine Deep Dive (`runner.py`)](#the-execution-engine-deep-dive-runnerpy)
5. [Multi-Architecture `x86_64` Intel Assembly Pipeline](#multi-architecture-x86_64-intel-assembly-pipeline)
6. [Frontend Internals & Design System](#frontend-internals--design-system)
7. [Authoring New Challenges (Step-by-Step Guide)](#authoring-new-challenges-step-by-step-guide)
8. [Docker Internals & Local Troubleshooting](#docker-internals--local-troubleshooting)
9. [Security Boundaries & Hardening Checklist](#security-boundaries--hardening-checklist)

---

## Design Philosophy & Constraints

**leetCP Debug** is deliberately engineered around five constraints that keep it fast to boot, easy to audit, and trivial to run locally on any club laptop:

- **Stateless backend (zero database, zero auth):** `main.py` holds no session state and requires no database migrations. Both `GET /api/challenges` and `POST /api/run` read `challenges/*.json` directly from disk, so dropping in or editing a challenge file takes effect on the next request without restarting Uvicorn.
- **Zero-build vanilla frontend:** No Node.js, npm, bundler, or transpilation step exists in this repo. `static/index.html`, `static/style.css`, and `static/app.js` are served directly by FastAPI, and `requirements.txt` has only two entries: `fastapi` and `uvicorn`.
- **Isolated ephemeral execution:** Every `POST /api/run` compiles and executes inside a fresh `tempfile.TemporaryDirectory()` (`leetcp_c_`, `leetcp_asm_`, or `leetcp_py_`) that is deleted automatically when the context manager exits.
- **Single-laptop / small-group booth scope:** `POST /api/run` is implemented as a synchronous `def` endpoint so FastAPI dispatches blocking `subprocess.run` calls to its threadpool rather than stalling the asyncio event loop—plenty for a booth laptop or local study group without introducing Redis/Celery queue overhead.
- **Strict client/server trust boundary:**
  - `main.py` strips `HIDDEN_FIELDS = {"solution_code", "driver_c"}` from every challenge object returned by `GET /api/challenges`, so answers and assembly test harnesses never reach browser DevTools.
  - `POST /api/run` accepts only `{ "challenge_id", "code" }`. The browser never supplies expected outputs, test inputs, or C drivers—the server loads them directly from `challenges/*.json`.
  - `load_challenge_by_id()` scans `CHALLENGES_DIR.glob("*.json")` and matches `data.get("id") == challenge_id` instead of interpolating `challenge_id` into a file path, eliminating directory-traversal vectors (`../`).

---

## Full System Architecture & Request Lifecycle

### End-to-End Request Sequence

```mermaid
sequenceDiagram
    autonumber
    participant Browser as Browser (index.html + app.js)
    participant CDN as jsDelivr CDN
    participant API as FastAPI (main.py)
    participant Disk as challenges/*.json
    participant Runner as runner.py
    participant OS as Tempdir + Toolchain + setrlimit

    Browser->>API: GET /
    API-->>Browser: 200 text/html (static/index.html)
    Browser->>API: GET /static/style.css & /static/app.js
    API-->>Browser: 200 CSS & JS assets

    par Parallel Bootstrap
        Browser->>CDN: Load Monaco 0.52.2 AMD loader & editor.main
        CDN-->>Browser: Monaco editor (or fallback textarea if offline)
    and
        Browser->>API: GET /api/challenges
        API->>Disk: Read *.json, strip solution_code & driver_c, sort
        API-->>Browser: 200 JSON array (27 sanitized challenges)
    end

    Note over Browser: Render Challenge #1, load broken_code, start MM:SS stopwatch

    Browser->>API: POST /api/run { challenge_id, code }
    API->>Disk: load_challenge_by_id(challenge_id) (full JSON)
    alt Challenge not found
        API-->>Browser: 404 Not Found
    else Challenge found
        API->>Runner: run_challenge(challenge, code)
        Runner->>OS: Create tempdir, compile / assemble / py_compile
        alt Compile or syntax failure
            OS-->>Runner: non-zero exit + stderr
            Runner-->>API: status="compile_error", compiler_output
        else Build succeeded
            loop Each test case (short-circuits on TIMEOUT)
                Runner->>OS: fork -> setrlimit -> exec with stdin & file stdout/stderr
                OS-->>Runner: exit code / signal + truncated output files
            end
            Runner-->>API: status="passed"|"failed", results[], passed_count, total_count
        end
        API-->>Browser: 200 JSON verdict
        Note over Browser: Render cards; if passed, pause stopwatch & show BUG SQUASHED!
    end
```

### Module-by-Module Breakdown

| File | Lines | Responsibility |
| :--- | :---: | :--- |
| `main.py` | 89 | FastAPI app (`title="leetCP Debug"`), Pydantic `RunRequest`, `load_challenges()` (strips `solution_code`/`driver_c` and sorts by language -> difficulty -> id), `load_challenge_by_id()`, routes `GET /`, `GET /favicon.ico`, `GET /api/challenges`, `POST /api/run`, and `/static` mount. |
| `runner.py` | 411 | Isolated multi-language runner (`_run_c`, `_run_asm_x86_64`, `_run_python`, shared `_execute_test_cases`), host architecture detection via `platform.machine()`, POSIX `resource.setrlimit`, signal/timeout decoding, file-backed output truncation, and newline normalization. |
| `verify_challenges.py` | 121 | Automated test harness asserting the exact 27-challenge matrix (`3` easy, `3` medium, `3` hard × `3` languages) and checking both `broken_code` (must NOT pass) and `solution_code` (must pass `100%`) via `run_challenge()`. |
| `requirements.txt` | 2 | Pins runtime packages (`fastapi`, `uvicorn`). |
| `static/index.html` | 133 | Full-viewport (`100vh`) shell: 52px topbar (brand, `Lang`/`Diff`/`Problem` selects, stopwatch, `Reset Code`, `Random`), favicon links, and 42%/58% split workspace (assignment pane + Monaco container + action bar + results pane). |
| `static/style.css` | 817 | Strictly flat 2D warm dark theme (`:root` custom properties, `4px` radius, `1px` borders, zero shadows/gradients/glassmorphism, custom dark scrollbars, result/victory/warning styles). |
| `static/app.js` | 925 | IIFE vanilla JS controller: Monaco `0.52.2` AMD loader + cross-origin worker proxy + fallback `<textarea>`, custom `asm_x86_64` Monarch grammar, warm dark editor theme, filter/dropdown logic, drift-free `Date.now()` stopwatch, `Ctrl+Enter` / `Cmd+Enter` execution, and DOM rendering (using `textContent` to avoid XSS). |
| `Dockerfile` | 44 | Multi-arch `ubuntu:24.04` image: installs `python3`, `python3-venv`, `gcc`, `libc6-dev`, `nasm`, plus `gcc-x86-64-linux-gnu`, `libc6-dev-amd64-cross`, and `qemu-user-static` on `arm64`/`aarch64`; creates non-root `runner` user; installs venv deps; exposes `8000`. |
| `Makefile` | 90 | Standardizes Docker & local dev commands (`make up`, `make verify`, `make stop`, `make start`, `make clean`, `make fclean`, `make re`, `make dev`, `make guide`). |
| `.dockerignore` | 9 | Excludes `.venv`, `__pycache__`, `*.pyc`, `*.pyo`, `.pytest_cache`, `.git`, `.gitignore`, `.DS_Store`, and `docs` from Docker build contexts. |
| `docs/project-deep-dive.html` | — | Interactive Architecture & Engineering Deep Dive — open locally in any browser, works completely offline (zero external CDNs). |

---

## API Reference

All endpoints are served by `main.py` on port `8000`.

### `GET /`
- **Response:** `200 OK` (`text/html; charset=utf-8`) returning `static/index.html` via `FileResponse`.
- **Note:** Registered via `@app.get("/")` (GET-only; `HEAD /` returns `405 Method Not Allowed`).

### `GET /static/{asset_path}`
- **Response:** `200 OK` serving static files (`style.css`, `app.js`, etc.) via Starlette's `StaticFiles`.

### `GET /api/challenges`
- **Response:** `200 OK` (`application/json`) returning a JSON array of all challenge objects from `challenges/*.json`.
- **Sanitization:** Removes keys in `HIDDEN_FIELDS = {"solution_code", "driver_c"}`.
- **Sort key:** `(language.lower(), DIFFICULTY_ORDER.get(difficulty.lower(), 99), id)` where `DIFFICULTY_ORDER = {"easy": 0, "medium": 1, "hard": 2}`.

<details>
<summary>Example <code>GET /api/challenges</code> element</summary>

```json
{
  "id": "c_easy_01",
  "title": "Equal or Not?",
  "language": "c",
  "difficulty": "easy",
  "description": "Read two integers a and b. Print EQUAL if they are the same, otherwise print NOT EQUAL. Fix the bug in the condition.",
  "hint": "Look closely at the operator inside the if statement: assignment vs comparison.",
  "broken_code": "#include <stdio.h>\n...",
  "test_cases": [
    { "input": "4 4\n", "expected": "EQUAL" },
    { "input": "3 5\n", "expected": "NOT EQUAL" },
    { "input": "0 0\n", "expected": "EQUAL" }
  ]
}
```

</details>

### `POST /api/run`

Compiles (or syntax-checks) and executes submitted source code against the matching challenge's test cases.

**Request Body (`RunRequest` Pydantic model):**

```json
{
  "challenge_id": "c_easy_01",
  "code": "#include <stdio.h>\n..."
}
```

**HTTP Status Codes:**
- `200 OK`: Execution pipeline finished (check JSON `status` field for verdict).
- `404 Not Found`: `{ "detail": "Challenge '<id>' not found" }` when `challenge_id` does not match any JSON file in `challenges/`.
- `422 Unprocessable Entity`: Pydantic validation error (missing or non-string `challenge_id` / `code`).

**Top-Level Response Schema:**

| Field | Type | Description |
| :--- | :--- | :--- |
| `status` | `string` | `"passed"` \| `"failed"` \| `"compile_error"` \| `"unsupported"` |
| `compiler_output` | `string` | Compiler/assembler/linker errors, warnings, or unsupported notice (truncated to `4000` chars). |
| `results` | `array` | Per-test-case result objects (`[]` on `compile_error` or `unsupported`). |
| `passed_count` | `int` | Count of test cases with `"status": "PASS"`. |
| `total_count` | `int` | Total number of test cases defined in the challenge. |

**Per-Test-Case Object Schema (`results[]`):**

| Field | Type | Description |
| :--- | :--- | :--- |
| `case` | `int` | 1-based test case index. |
| `status` | `string` | `"PASS"` \| `"FAIL"` \| `"TIMEOUT"` \| `"RUNTIME_ERROR"` |
| `input` | `string` | Raw stdin fed to the process. |
| `expected` | `string` | Raw expected stdout from challenge JSON. |
| `actual` | `string` | Captured stdout (truncated to `2000` chars). |
| `stderr` | `string` | Captured stderr (truncated to `2000` chars). |
| `error` | `string \| null` | `null` for `PASS`/`FAIL`; `"Time limit exceeded (2s)"` for `TIMEOUT`; exit code or signal + stderr for `RUNTIME_ERROR`. |

<details>
<summary>Example <code>POST /api/run</code> responses (<code>passed</code>, <code>failed</code>, <code>compile_error</code>, <code>unsupported</code>)</summary>

**1. `passed`**
```json
{
  "status": "passed",
  "compiler_output": "",
  "results": [
    {
      "case": 1,
      "status": "PASS",
      "input": "4 4\n",
      "expected": "EQUAL",
      "actual": "EQUAL\n",
      "stderr": "",
      "error": null
    }
  ],
  "passed_count": 3,
  "total_count": 3
}
```

**2. `failed` (with `FAIL`, `TIMEOUT`, or `RUNTIME_ERROR` cases)**
```json
{
  "status": "failed",
  "compiler_output": "",
  "results": [
    {
      "case": 1,
      "status": "TIMEOUT",
      "input": "4 4\n",
      "expected": "EQUAL",
      "actual": "",
      "stderr": "",
      "error": "Time limit exceeded (2s)"
    }
  ],
  "passed_count": 0,
  "total_count": 3
}
```

**3. `compile_error`**
```json
{
  "status": "compile_error",
  "compiler_output": "solution.c: In function 'main':\nsolution.c:6:9: error: suggest parentheses around assignment used as truth value [-Werror=parentheses]\n",
  "results": [],
  "passed_count": 0,
  "total_count": 3
}
```

**4. `unsupported`**
```json
{
  "status": "unsupported",
  "compiler_output": "Runner for this language is not enabled yet.",
  "results": [],
  "passed_count": 0,
  "total_count": 3
}
```

</details>

---

## The Execution Engine Deep Dive (`runner.py`)

### Language Toolchains, Flags & Limits

| Language | Build / Check Command | Build Timeout | Run Command | `RLIMIT_CPU` | `RLIMIT_AS` | `RLIMIT_FSIZE` | Wall Timeout |
| :--- | :--- | :---: | :--- | :---: | :---: | :---: | :---: |
| `c` | `gcc -O0 -Wall -Wextra -Werror solution.c -o solution` | `5.0s` | `./solution` | `2s` soft / `3s` hard | `256 MB` | `1 MB` | `2.0s` |
| `asm_x86_64` (x86_64 host) | `nasm -f elf64 solution.asm -o solution.o`<br/>`gcc -O0 -Wall -Wextra -Werror -static -z noexecstack driver.c solution.o -o solution` | `5.0s` each | `./solution` | `2s` soft / `3s` hard | `256 MB` | `1 MB` | `2.0s` |
| `asm_x86_64` (ARM64 host) | `nasm -f elf64 solution.asm -o solution.o`<br/>`x86_64-linux-gnu-gcc -O0 -Wall -Wextra -Werror -static -z noexecstack driver.c solution.o -o solution` | `5.0s` each | `qemu-x86_64-static ./solution` *(fallback: `qemu-x86_64`)* | `2s` soft / `3s` hard | **Not set** *(QEMU reserves large virtual space)* | `1 MB` | `2.0s` |
| `python` | `python3 -m py_compile solution.py` | `3.0s` | `python3 -I solution.py` | `2s` soft / `3s` hard | `512 MB` | `1 MB` | `2.0s` |

### POSIX Process Lifecycle & Signal Handling

When `_execute_test_cases()` runs a single test case via `subprocess.run(...)`:

1. **`fork()`**: Python spawns a child process inside the isolated temporary directory (`cwd=tmpdir`).
2. **`preexec_fn` (`_apply_limits`)**: In the child process *after* `fork()` and *before* `execve()`, Python invokes `resource.setrlimit()` for `RLIMIT_CPU`, optional `RLIMIT_AS`, and `RLIMIT_FSIZE`.
3. **File descriptor redirection (`dup2`)**:
   - `stdin` receives `tc_input.encode("utf-8")` via an anonymous pipe (`input=...`).
   - `stdout` and `stderr` are redirected to **regular files** (`case_{idx}.out` and `case_{idx}.err`) inside `tmpdir` rather than `subprocess.PIPE`. Because they are regular files, the Linux kernel directly enforces `RLIMIT_FSIZE` (`1 MB`) and kills infinite `printf` floods with `SIGXFSZ` before Python ever buffers unbounded bytes in RAM.
4. **`execve()` & `waitpid()`**: The child executes the compiled binary or `python3 -I`. Python waits up to `RUN_TIMEOUT_SEC = 2.0` seconds.
5. **Exit code & signal classification**:
   - **`subprocess.TimeoutExpired`** OR **`returncode in (-signal.SIGXCPU, 128 + signal.SIGXCPU)`**: Classified as `"TIMEOUT"` (`"Time limit exceeded (2s)"`) and **breaks** out of the test-case loop immediately so infinite loops finish in ~2 seconds instead of `N × 2s`.
   - **Why `RLIMIT_CPU` uses `(2, 3)` instead of `(2, 2)`**: On Linux, setting `soft == hard == 2` causes the kernel to deliver `SIGKILL` (`-9`) immediately at 2.0s instead of `SIGXCPU` (`-24`). Setting soft = `2s` and hard = `3s` ensures CPU-bound loops receive `SIGXCPU` (unambiguously mapped to `TIMEOUT`), while hard = `3s` plus Python's `2.0s` wall timeout still guarantee termination even if a binary ignores `SIGXCPU`.
   - **Other non-zero `returncode`**: Classified as `"RUNTIME_ERROR"`. Negative return codes represent POSIX signals (`sig_num = -returncode`):
     - `-11` -> `Process terminated by signal 11 (SIGSEGV)` (null dereference, unbalanced stack `ret`)
     - `-8` -> `Process terminated by signal 8 (SIGFPE)` (divide by zero, `idiv` overflow)
     - `-25` -> `Output limit exceeded (signal 25: SIGXFSZ)` (stdout/stderr exceeded `1 MB`)
     - Positive `returncode` -> `Exited with non-zero status <code>` (plus truncated `stderr`, e.g., Python tracebacks).

### Resource Limits & Truncation Guardrails

| Guardrail | Constant / Limit | Protects Against | Notes |
| :--- | :--- | :--- | :--- |
| `RLIMIT_CPU` | `2s` soft / `3s` hard | Spin loops (`while(1){}`, `jmp loop`) | Triggers `SIGXCPU` at 2s; hard `SIGKILL` at 3s. |
| Wall-clock `timeout` | `2.0s` (`RUN_TIMEOUT_SEC`) | Blocking syscalls (`sleep()`, waiting on input) | Kills child and raises `TimeoutExpired`. |
| `RLIMIT_AS` | `256 MB` (C / x86_64 ASM)<br/>`512 MB` (Python)<br/>`None` (ARM64 QEMU) | Unbounded `malloc` / list memory bombs | Skipped for QEMU because QEMU reserves gigabytes of virtual address space at startup before running guest code. |
| `RLIMIT_FSIZE` | `1 MB` (`FILE_SIZE_LIMIT_BYTES`) | Infinite `printf` / disk-fill loops | Enforced by kernel on `case_{idx}.out` and `case_{idx}.err` (`SIGXFSZ`). |
| Disk read cap | `16384` bytes (`MAX_READ_BYTES`) | Reading huge truncated files into Python memory | `_read_truncated_file()` reads at most 16 KB from disk before decoding UTF-8 (`errors="replace"`). |
| Output truncation | `2000` chars/case (`MAX_CASE_OUTPUT_CHARS`)<br/>`4000` chars compiler (`MAX_COMPILER_OUTPUT_CHARS`) | Bloated JSON responses & frozen browser DOM | Appends `\n... [output truncated]` when exceeded. |
| Output normalization | `_normalize_output()` | Cross-platform line endings & trailing newlines | Converts `\r\n` and `\r` to `\n`, then `.strip()` before equality check (`actual == expected`). |

---

## Multi-Architecture `x86_64` Intel Assembly Pipeline

All 9 Assembly challenges target **64-bit Intel syntax (`nasm -f elf64`)** following the **Linux System V AMD64 ABI**. `runner.py` detects the host CPU via `platform.machine().lower()` and selects the appropriate link + execution path automatically:

```mermaid
flowchart TD
    Start["solution.asm + hidden driver.c<br/>(inside tempdir)"]
    NASM["Step A: nasm -f elf64 solution.asm -o solution.o<br/>(5s timeout)"]
    Arch{"platform.machine()"}

    LinkX86["Step B (x86_64 / amd64):<br/>gcc -O0 -Wall -Wextra -Werror<br/>-static -z noexecstack driver.c solution.o -o solution"]
    LinkARM["Step B (arm64 / aarch64):<br/>x86_64-linux-gnu-gcc -O0 -Wall -Wextra -Werror<br/>-static -z noexecstack driver.c solution.o -o solution"]

    RunX86["Step C (Native):<br/>./solution<br/>(RLIMIT_CPU + RLIMIT_AS 256MB + RLIMIT_FSIZE 1MB)"]
    RunARM["Step C (User-Mode Emulation):<br/>qemu-x86_64-static ./solution<br/>(RLIMIT_CPU + RLIMIT_FSIZE 1MB, no RLIMIT_AS)"]

    Judge["Compare normalized stdout vs expected"]

    Start --> NASM --> Arch
    Arch -- "x86_64 / amd64" --> LinkX86 --> RunX86 --> Judge
    Arch -- "aarch64 / arm64" --> LinkARM --> RunARM --> Judge
```

### Why These Exact Linker Flags Matter
- **`driver.c` + `solution.o` ELF64 linking:** Student assembly files export a single C-callable symbol (e.g., `global add_nums`) inside `section .text`. The hidden `driver.c` declares `extern long add_nums(...);`, reads stdin with `scanf`/`fgets`, invokes the assembly symbol, and prints the return value.
- **`-static`:** Produces a self-contained static ELF64 binary with `libc` linked in. On ARM64 hosts, `qemu-x86_64-static` can execute the binary directly without needing an x86_64 dynamic loader (`/lib64/ld-linux-x86-64.so.2`) or multi-arch shared libraries installed on the host.
- **`-z noexecstack`:** NASM ELF64 objects do not emit a `.note.GNU-stack` section by default, causing modern GNU `ld` to emit a warning that an executable stack is implied. Passing `-z noexecstack` marks the stack non-executable and keeps linking clean alongside `-Wall -Wextra -Werror`.

### System V AMD64 ABI Cheat Sheet (For Challenge Authors)

| Convention | Registers / Rule |
| :--- | :--- |
| **Integer / Pointer Arguments (1st–6th)** | `rdi`, `rsi`, `rdx`, `rcx`, `r8`, `r9` |
| **Integer Return Value** | `rax` (and `rdx` for 128-bit returns) |
| **Caller-Saved (Volatile / Scratch)** | `rax`, `rcx`, `rdx`, `rsi`, `rdi`, `r8`, `r9`, `r10`, `r11` — any `call` may overwrite these freely |
| **Callee-Saved (Must Preserve)** | `rbx`, `rbp`, `rsp`, `r12`, `r13`, `r14`, `r15` — save with `push` and restore with `pop` if modified |
| **Stack Alignment Before `call`** | `rsp` must be **16-byte aligned** immediately before executing `call`. On function entry, `call` has pushed an 8-byte return address so `rsp % 16 == 8`; pushing one 8-byte register (e.g., `push rbx` or `push rdi`) or `sub rsp, 8` restores 16-byte alignment. |

---

## Frontend Internals & Design System

### Color Token Reference (`static/style.css`)

The UI enforces a **strictly flat 2D** aesthetic (`--radius: 4px`, `1px solid` borders, zero `box-shadow`, zero `gradient`, zero `backdrop-filter`) on a warm charcoal-amber palette. Avoid pure `#000000` backgrounds with `#FFFFFF` text—reducing blue light and stark contrast prevents halation (blurred glowing text) during long coding sessions or bright event rooms.

| CSS Token | Hex | Swatch | Usage |
| :--- | :--- | :---: | :--- |
| `--bg-app` | `#181715` | ![#181715](https://img.shields.io/badge/%20-181715?style=flat-square) | App canvas & recessed test cards |
| `--bg-panel` | `#21201d` | ![#21201d](https://img.shields.io/badge/%20-21201d?style=flat-square) | Topbar (`52px`), left assignment pane, action bar, result cards |
| `--bg-code` | `#141311` | ![#141311](https://img.shields.io/badge/%20-141311?style=flat-square) | Monaco editor background, `<pre>` I/O boxes, stopwatch |
| `--border` | `#36332d` | ![#36332d](https://img.shields.io/badge/%20-36332d?style=flat-square) | Primary 1px structural dividers & input borders |
| `--text-primary` | `#e6e1d6` | ![#e6e1d6](https://img.shields.io/badge/%20-e6e1d6?style=flat-square) | Warm ivory body & code text |
| `--text-muted` | `#9e988c` | ![#9e988c](https://img.shields.io/badge/%20-9e988c?style=flat-square) | Secondary labels, headings, idle hints |
| `--btn-primary-bg` | `#c47218` | ![#c47218](https://img.shields.io/badge/%20-c47218?style=flat-square) | Dark Honey Orange primary CTAs (`Random`, `Run & Validate`, `Next Challenge`); hover `#d68224`, active `#a85f10`, text `#181715` |
| `--btn-secondary-bg` | `#2b2925` | ![#2b2925](https://img.shields.io/badge/%20-2b2925?style=flat-square) | Secondary buttons (`Reset Code`, `Show Hint`); border `#444038` |
| `--accent-easy` | `#6ba37a` | ![#6ba37a](https://img.shields.io/badge/%20-6ba37a?style=flat-square) | `Easy` badge, `PASS` verdict, `BUG SQUASHED!` banner, solved stopwatch |
| `--accent-medium` | `#c9943e` | ![#c9943e](https://img.shields.io/badge/%20-c9943e?style=flat-square) | `Medium` badge, hint callout border, compiler warnings |
| `--accent-error` | `#c45c52` | ![#c45c52](https://img.shields.io/badge/%20-c45c52?style=flat-square) | `Hard` badge, `FAIL` / `TIMEOUT` / `RUNTIME_ERROR`, compile error block |

### Monaco Editor & Custom `asm_x86_64` Grammar (`static/app.js`)

- **AMD loading & CORS worker proxy:** `static/index.html` loads `monaco-editor@0.52.2/min/vs/loader.js` from jsDelivr. Because browsers block cross-origin `new Worker("https://cdn.jsdelivr.net/...")`, `initMonacoEditor()` defines `window.MonacoEnvironment.getWorkerUrl()` returning a `data:text/javascript` bootstrap script that sets `self.MonacoEnvironment.baseUrl` and calls `importScripts(.../workerMain.js)`.
- **Offline fallback:** If `window.require` is missing or the CDN fetch rejects, `mountFallbackEditor()` swaps in a styled `<textarea class="editor-fallback">` so the entire workflow still runs without errors.
- **Custom Monarch language (`asm_x86_64`):** `registerAsmX8664Language(monaco)` registers a case-insensitive Monarch tokenizer highlighting:
  - `;.*$` comments (`#7d776b` italic)
  - Labels `/^\s*[a-zA-Z_.$][\w.$]*:/` (`#e0a96d` bold)
  - Directives (`section`, `global`, `extern`, `.text`, `db`–`dq`, `byte`–`qword`, etc. in `#c47218`)
  - Intel instructions (`mov`, `add`, `sub`, `imul`, `idiv`, `cqo`, `cmp`, `jmp`/`jg`/`jl`/`ja`/`jb`, `call`, `ret`, `push`, `pop`, `xor`, etc. in `#c9943e`)
  - 64/32/16/8-bit registers (`rax`–`r15`, `eax`–`r15d`, `ax`–`r15w`, `al`–`r15b`, `rip` in `#8bb096`)
- **Theme & Editor Settings:** Custom `leetcp-warm-dark` theme (`#141311` background, `#c47218` cursor and active line number), `tabSize: 4`, `insertSpaces: true`, `detectIndentation: false`, `minimap: { enabled: false }`, `automaticLayout: true`.

### Frontend State & Race Guards (`static/app.js`)

- **Race-free bootstrap:** `initMonacoEditor()` and `fetch("/api/challenges")` run in parallel. `pendingEditorState` buffers the selected challenge's `{ code, language, readOnly }` so whichever resolves last applies the exact state cleanly.
- **Stale-run guard:** `handleRunAndValidate()` locks `isRunning = true`, disables `#run-btn` with label `"Running..."`, captures `targetChallengeId`, and ignores the response if the user switched challenges while the run was in flight.
- **Stopwatch (`MM:SS`):** Uses `Date.now() - timerStartMs` on a 500ms display interval so elapsed time never drifts when tabs throttle. `startStopwatch()` resets on challenge load or `Reset Code`; `pauseStopwatch()` freezes the exact solve time and applies `.stopwatch-solved` on `"passed"`.
- **Shortcut deduplication:** `Ctrl+Enter` / `Cmd+Enter` is registered inside Monaco (`monacoEditor.addCommand(...)`) and globally on `document` (which checks `monacoEditor.hasTextFocus()` so it never double-fires).

---

## Authoring New Challenges (Step-by-Step Guide)

### Challenge JSON Schema (`challenges/*.json`)

| Field | Required | Type | Notes |
| :--- | :---: | :--- | :--- |
| `id` | Yes | `string` | Unique identifier matching filename convention (e.g., `c_easy_04`, `py_med_04`, `asm_hard_04`). |
| `title` | Yes | `string` | Concise display title shown in the dropdown and left pane. |
| `language` | Yes | `string` | One of `"c"`, `"python"`, or `"asm_x86_64"`. |
| `difficulty` | Yes | `string` | One of `"easy"`, `"medium"`, or `"hard"`. |
| `description` | Yes | `string` | Clear problem statement describing input format, expected output, and bug context. |
| `hint` | Yes | `string` | Shown only when the user clicks **Show Hint** (collapsed by default). |
| `broken_code` | Yes | `string` | Initial buggy code loaded into Monaco. Must fail (`status != "passed"`). |
| `solution_code` | Yes | `string` | Reference fix stripped by `GET /api/challenges`. Must pass 100% of `test_cases` with zero compiler warnings. |
| `driver_c` | ASM only | `string` | C harness linked statically with `solution.o` for `asm_x86_64` challenges; stripped by `GET /api/challenges`. Must compile cleanly under `-O0 -Wall -Wextra -Werror`. |
| `test_cases` | Yes | `array` | List of `{ "input": "...", "expected": "..." }` objects (typically 3 cases covering normal + edge inputs). |

### Annotated Challenge Templates

<details>
<summary>Template A: C Challenge (<code>challenges/c_easy_04.json</code>)</summary>

```json
{
  "id": "c_easy_04",
  "title": "Absolute Difference",
  "language": "c",
  "difficulty": "easy",
  "description": "Read two integers a and b and print |a - b|. Fix the sign bug.",
  "hint": "Check what happens when a is smaller than b.",
  "broken_code": "#include <stdio.h>\n\nint main(void) {\n    int a, b;\n    scanf(\"%d %d\", &a, &b);\n    int diff = a - b;\n    if (diff < 0) {\n        diff = diff;\n    }\n    printf(\"%d\\n\", diff);\n    return 0;\n}",
  "solution_code": "#include <stdio.h>\n\nint main(void) {\n    int a, b;\n    scanf(\"%d %d\", &a, &b);\n    int diff = a - b;\n    if (diff < 0) {\n        diff = -diff;\n    }\n    printf(\"%d\\n\", diff);\n    return 0;\n}",
  "test_cases": [
    { "input": "10 4\n", "expected": "6" },
    { "input": "4 10\n", "expected": "6" },
    { "input": "-3 5\n", "expected": "8" }
  ]
}
```

</details>

<details>
<summary>Template B: Intel <code>x86_64</code> Assembly Challenge (<code>challenges/asm_easy_04.json</code>)</summary>

```json
{
  "id": "asm_easy_04",
  "title": "Double a Number (ASM)",
  "language": "asm_x86_64",
  "difficulty": "easy",
  "description": "Fix `double_val(long x)` (`rdi = x`) so it returns `2 * x` in `rax`.",
  "hint": "Check the shift direction on `rax`.",
  "broken_code": "global double_val\nsection .text\n\n; long double_val(long x)\n; rdi = x -> return 2 * x in rax\ndouble_val:\n    mov rax, rdi\n    shr rax, 1\n    ret",
  "solution_code": "global double_val\nsection .text\n\n; long double_val(long x)\n; rdi = x -> return 2 * x in rax\ndouble_val:\n    mov rax, rdi\n    shl rax, 1\n    ret",
  "driver_c": "#include <stdio.h>\nextern long double_val(long x);\nint main(void) {\n    long x = 0;\n    if (scanf(\"%ld\", &x) != 1) return 1;\n    printf(\"%ld\\n\", double_val(x));\n    return 0;\n}\n",
  "test_cases": [
    { "input": "6\n", "expected": "12" },
    { "input": "-5\n", "expected": "-10" },
    { "input": "0\n", "expected": "0" }
  ]
}
```

</details>

### What Makes a Great Booth Debugging Challenge

1. **Compact code (~5–30 lines):** A walk-up visitor should be able to read the whole snippet without scrolling far.
2. **One crisp failure mode:** Avoid mixing three unrelated bugs; keep the "aha!" moment focused (e.g., signed vs unsigned jump, integer overflow, mutable default list, caller-saved register clobber).
3. **Zero warnings on `solution_code`:** Always use `int main(void)` in C and `driver_c`, avoid unused variables and signed/unsigned mismatches, and ensure `gcc -O0 -Wall -Wextra -Werror` emits nothing.
4. **Edge-case coverage:** Include at least one test case that catches the exact bug so `broken_code` cannot pass accidentally (for instance, testing negative numbers for `best = 0` or signed vs unsigned jumps, or extreme `int32` values for `qsort` subtraction overflow).

### Verifying New Challenges (`verify_challenges.py`)

`verify_challenges.py` enforces two invariants on every file in `challenges/`:
- **Negative invariant:** `run_challenge(ch, ch["broken_code"])["status"] != "passed"`
- **Positive invariant:** `run_challenge(ch, ch["solution_code"])["status"] == "passed"` and `passed_count == total_count`

> [!WARNING]
> **Hardcoded counts in `verify_challenges.py`:** Lines 11–14 of `verify_challenges.py` assert an exact balanced matrix (`EXPECTED_LANGUAGES = ("asm_x86_64", "c", "python")`, `EXPECTED_DIFFICULTIES = ("easy", "medium", "hard")`, `EXPECTED_PER_BUCKET = 3`, `EXPECTED_TOTAL = 27`). When adding or removing challenges, update those constants (or add one challenge to every bucket) before running `.venv/bin/python verify_challenges.py`.

---

## Docker Internals & Local Troubleshooting

### How the Multi-Arch `Dockerfile` Works

1. Starts from multi-arch `ubuntu:24.04` (resolves automatically to `linux/amd64` on x86_64 machines and `linux/arm64` on Apple Silicon / ARM64 Linux).
2. Installs `ca-certificates`, `python3`, `python3-venv`, `gcc`, `libc6-dev`, and `nasm` with `--no-install-recommends`. (`libc6-dev` is listed explicitly because `gcc` only *recommends* it, and static/standard headers require it.)
3. Inspects `dpkg --print-architecture`: when `arm64` or `aarch64`, also installs `gcc-x86-64-linux-gnu`, `libc6-dev-amd64-cross`, and `qemu-user-static`.
4. Creates an unprivileged user `runner`, builds `/app/.venv` from `requirements.txt`, copies `main.py`, `runner.py`, `challenges/`, and `static/`, transfers ownership (`chown -R runner:runner /app`), switches to `USER runner`, exposes port `8000`, and launches Uvicorn on `0.0.0.0:8000`.
5. `.dockerignore` keeps local `.venv/`, `__pycache__/`, `*.pyc`, `.git/`, and `docs/` out of the image layer cache.

### Makefile Lifecycle Commands

Run `make help` to see all targets. Common workflows:

```bash
make all        # Build Docker image and start container on http://127.0.0.1:8000
make up         # Replace and start container (supports PORT=8080 BIND=0.0.0.0)
make stop       # Stop running container
make start      # Start existing stopped container
make verify     # Run verify_challenges.py (inside running container or local .venv)
make dev        # Run local Uvicorn with --reload (run `make dev-setup` once first)
make clean      # Remove container & local bytecode/object clutter (keeps image & .venv)
make fclean     # Full clean: also remove Docker image & .venv
make re         # Full rebuild from scratch (fclean + build + up)
make guide      # Print path to docs/project-deep-dive.html (offline study guide)
```

For an interactive chapter-by-chapter study guide with inline SVG diagrams and viva Q&A, open **[`docs/project-deep-dive.html`](docs/project-deep-dive.html)** locally in any browser (works offline).

### Troubleshooting Matrix

<details>
<summary><strong>Port 8000 is already in use (<code>Errno 98: address already in use</code>)</strong></summary>

Check what owns port `8000` locally (`ss -tulpn | grep 8000` or `lsof -i :8000`) or bind to another host port:
- Docker: `docker run ... -p 8080:8000 leetcp-debug` (then open `http://localhost:8080`).
- Native: `.venv/bin/uvicorn main:app --host 0.0.0.0 --port 8080`.

</details>

<details>
<summary><strong><code>Required assembler 'nasm' is not installed</code> (or cross-GCC / QEMU missing)</strong></summary>

When running natively on Linux/WSL2:
- `x86_64`: `sudo apt-get update && sudo apt-get install -y nasm gcc`
- `arm64`/`aarch64`: `sudo apt-get update && sudo apt-get install -y nasm gcc gcc-x86-64-linux-gnu qemu-user-static`

Or switch to the Docker image, which bundles the exact toolchain for your architecture.

</details>

<details>
<summary><strong>QEMU crashes on startup with memory allocation error on ARM64</strong></summary>

`runner.py` deliberately passes `memory_limit_bytes=None` on ARM64 when invoking `qemu-x86_64-static` because QEMU reserves gigabytes of virtual address space at startup before executing the guest binary. If you customize `runner.py`, do **not** apply a `256 MB` `RLIMIT_AS` to QEMU; rely on `RLIMIT_CPU`, `RLIMIT_FSIZE`, the 2-second wall timeout, and Docker's container `--memory=2g` cap instead.

</details>

<details>
<summary><strong>Monaco Editor renders as a plain textarea or appears blank offline</strong></summary>

Monaco `0.52.2` is fetched from `https://cdn.jsdelivr.net/npm/monaco-editor@0.52.2/min/vs/loader.js`. If you have no internet access and no warm browser cache, `static/app.js` falls back to `<textarea class="editor-fallback">` so editing and `Ctrl+Enter` still work. For offline club events, open `http://localhost:8000` once while online in the same browser profile to populate the HTTP cache before unplugging.

</details>

<details>
<summary><strong><code>verify_challenges.py</code> fails with <code>AssertionError: Expected 27 challenge files</code></strong></summary>

`verify_challenges.py` checks `EXPECTED_TOTAL` (`27`) and `EXPECTED_PER_BUCKET` (`3` per language/difficulty). If you added a new challenge, update the expected counts at the top of `verify_challenges.py` (or keep all buckets balanced).

</details>

<details>
<summary><strong>Docker <code>permission denied while trying to connect to the Docker daemon socket</code> on Linux</strong></summary>

Either prefix commands with `sudo docker ...` or add your user to the `docker` group (`sudo usermod -aG docker "$USER"`) and start a new login shell.

</details>

---

## Security Boundaries & Hardening Checklist

> [!CAUTION]
> **Scope of trust:** **leetCP Debug** executes arbitrary user-submitted C, Python, and x86_64 Assembly code on the machine running the server. It is designed for **trusted local development and supervised club-booth laptops**—**not** hostile, unauthenticated multi-tenant internet exposure.

### Protections Built In Today
- Ephemeral per-run working directory (`tempfile.TemporaryDirectory`) deleted immediately after each run.
- Per-process POSIX limits (`RLIMIT_CPU` 2s/3s, `RLIMIT_AS` 256 MB / 512 MB, `RLIMIT_FSIZE` 1 MB) + `2.0s` wall-clock timeout + short-circuit on `TIMEOUT`.
- File-backed stdout/stderr with 16 KB disk read cap and 2,000-character output truncation (defeats `printf` memory floods).
- Python isolated mode (`python3 -I`) ignoring `PYTHON*` env vars and user site-packages.
- Unprivileged `runner` user inside Docker + recommended container limits (`--memory=2g --cpus=2 --pids-limit=256`).
- Server-side challenge lookup by JSON `id` (immune to path traversal) and server-side stripping of `solution_code` and `driver_c`.

### Additional Hardening Required Before Any Public / Untrusted Exposure
- [ ] **Disable container networking for execution** (e.g., isolated runner sidecar with `--network=none`) so submitted code cannot make outbound TCP/UDP requests or probe local networks.
- [ ] **Read-only root filesystem + bounded tmpfs**: run with `--read-only --tmpfs /tmp:rw,size=64m` (note: do *not* add `noexec` to `/tmp` because compiled C/ASM binaries execute inside `/tmp/leetcp_*`).
- [ ] **Stronger syscall / VM isolation**: wrap compilation and execution in `nsjail`, Bubblewrap, seccomp-BPF profiles, gVisor (`runsc`), or microVMs (Firecracker) so fork bombs, `/proc` snooping, or kernel syscall abuse cannot impact the host.
- [ ] **Drop all Linux capabilities**: `--cap-drop=ALL --security-opt=no-new-privileges:true`.
- [ ] **Concurrency limits & rate limiting**: cap simultaneous `/api/run` executions and add per-IP rate limiting behind a TLS-terminating reverse proxy.
