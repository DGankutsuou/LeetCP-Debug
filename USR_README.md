<div align="center">

# leetCP Debug — Player & Club Booth Field Guide

**Your spoiler-free playbook for squashing bugs—and running a smooth leetCP booth.**

![Arena](https://img.shields.io/badge/Arena-27%20Bugs%20to%20Squash-c47218?style=flat-square&labelColor=181715)
![Mode](https://img.shields.io/badge/Mode-Zero%20Login%20%7C%20Instant%20Play-6ba37a?style=flat-square&labelColor=181715)
![Shortcut](https://img.shields.io/badge/Run%20Shortcut-Ctrl%20%2B%20Enter-c9943e?style=flat-square&labelColor=181715)
![Club](https://img.shields.io/badge/Built%20For-leetCP%20Club-c45c52?style=flat-square&labelColor=181715)

---

[Overview (`README.md`)](README.md) · [Developer Guide (`DEV_README.md`)](DEV_README.md) · **User & Booth Guide (`USR_README.md`)** · [Offline Deep Dive (`docs/project-deep-dive.html`)](docs/project-deep-dive.html)

</div>

## Welcome to the Arena (30-Second Start)

Every challenge in **leetCP Debug** starts with a short program that is *almost* right—except for one subtle bug hiding in plain sight. Your mission is simple: spot the flaw, patch the code, and make all test cases turn green before the stopwatch climbs too high.

There is no hosted website and no account to create. To run the arena on your laptop:
1. Clone the repository and run **`make all`** (or follow **[Option A: Docker (Recommended)](README.md#option-a-docker-recommended)** in `README.md`—zero manual toolchain setup on Linux, macOS, or Windows).
2. Open **[http://localhost:8000](http://localhost:8000)** in your browser.
3. The first challenge loads automatically and your `MM:SS` stopwatch begins ticking immediately.
4. Between sessions, use `make stop` / `make start` (or `make verify` to test all 27 challenges, `make clean` / `make fclean` / `make re` to reset or rebuild, and `make dev` for local hot-reload).

---

## Tour of the Interface

The screen fills your entire browser window (`100vh`) with zero outer page scrolling—everything you need stays visible at once:

```mermaid
flowchart TD
    Top["Top Navigation Bar (52px)<br/>[leetCP DEBUG]  |  Lang · Diff · Problem  |  00:00 · Reset Code · Random"]

    subgraph Split["Split Workspace"]
        direction LR
        Left["Left Pane (42% — Scrollable)<br/>• Challenge Title + Language & Difficulty Badges<br/>• Problem Description<br/>• Expected Test Cases (Input / Expected Output)<br/>• Collapsible 'Show Hint' Button"]

        subgraph Right["Right Pane (58%)"]
            direction TB
            Editor["Code Editor (~68%)<br/>Monaco Editor in warm dark theme<br/>(4-space tabs, line numbers, no minimap)"]
            Bar["Action Bar<br/>'Ctrl+Enter to Run'  |  [Run & Validate]"]
            Results["Test Results (~32% — Scrollable)<br/>• 'BUG SQUASHED!' banner + solve time + Next Challenge<br/>• X / Y Test Cases Passed summary<br/>• Per-case PASS / FAIL / TIMEOUT / RUNTIME_ERROR cards"]
            Editor --> Bar --> Results
        end
    end

    Top --> Split
```

### Quick Visual Color Legend

The warm dark palette is tuned to stay crisp and low-glare under bright room lights:

| Color | Swatch | What It Signals |
| :--- | :---: | :--- |
| **Dark Honey Orange** (`#c47218`) | ![#c47218](https://img.shields.io/badge/%20-c47218?style=flat-square) | Primary actions (**Run & Validate**, **Random**, **Next Challenge**) and active editor cursor/line |
| **Muted Sage Green** (`#6ba37a`) | ![#6ba37a](https://img.shields.io/badge/%20-6ba37a?style=flat-square) | **Easy** difficulty badge, **`PASS`** verdict, **`BUG SQUASHED!`** victory banner, and frozen solved stopwatch |
| **Warm Amber** (`#c9943e`) | ![#c9943e](https://img.shields.io/badge/%20-c9943e?style=flat-square) | **Medium** difficulty badge, Hint box border, and non-fatal compiler warnings |
| **Muted Crimson** (`#c45c52`) | ![#c45c52](https://img.shields.io/badge/%20-c45c52?style=flat-square) | **Hard** difficulty badge, **`FAIL`** / **`TIMEOUT`** / **`RUNTIME_ERROR`**, and Compilation Errors |

---

## How to Play (5-Step Loop)

1. **Pick a challenge** — Use the **Lang** (`All`, `C`, `ASM x86_64`, `Python`), **Diff** (`All`, `Easy`, `Medium`, `Hard`), and **Problem** dropdowns, or press **Random** to roll a surprise from your current filter.
2. **Read the assignment & Expected Test Cases** — Scan the left pane first. Look closely at negative numbers, large numbers, empty inputs, or edge cases in the sample inputs—they often hint at what breaks the starter code.
3. **Spot & patch the bug** — Edit directly in the right-hand code editor. Need a nudge? Click **Show Hint** (collapsed by default so nothing gets spoiled early).
4. **Test your fix** — Press **`Ctrl+Enter`** (or **`Cmd+Enter`** on macOS) or click **Run & Validate**. The button switches to `Running...` while the backend compiles and executes all test cases.
5. **Squash it & move on** — When all test cases pass, your stopwatch freezes in green and the **`BUG SQUASHED!`** banner displays your exact `MM:SS` time alongside a **Next Challenge** button.

### Keyboard Shortcuts & Controls

| Control / Shortcut | Action |
| :--- | :--- |
| `Ctrl+Enter` *(macOS: `Cmd+Enter`)* | Run & Validate your current code (works whether your cursor is inside or outside the editor) |
| **Run & Validate** | Compiles and runs all test cases for the active challenge |
| **Reset Code** | Restores the original starter `broken_code`, clears Test Results, and resets the stopwatch to `00:00` |
| **Random** | Loads a different random challenge from the currently selected Language/Difficulty filters and restarts the timer |
| **Show Hint** / **Hide Hint** | Toggles the built-in hint box (automatically re-hides whenever you switch challenges) |
| **Next Challenge** *(after passing)* | Advances to the next problem in your active filter (or resets filters to `All` if you finished the only problem in that filter) |

---

## Reading Verdict Badges (No Guesswork)

When you hit `Ctrl+Enter`, the **Test Results** panel reports one of these verdicts:

| Verdict | Color | What It Means & What to Check First |
| :--- | :---: | :--- |
| **`PASS`** | Sage Green | Your program's output matched **Expected** (ignoring trailing whitespace and `\r\n` vs `\n` differences). |
| **`FAIL`** | Crimson | Your code ran cleanly to exit code `0`, but **Actual** differed from **Expected**. Compare all three columns (**Input**, **Expected**, **Actual**) to spot off-by-one values, wrong signs, truncation, or missing elements. |
| **Compilation Error** (`compile_error`) | Crimson | Your C, ASM, or Python code failed to build or pass syntax checking. Read the line number in the monospace output.<br/>**Important for C:** GCC runs with strict **`-Wall -Wextra -Werror`**, which turns compiler warnings into errors—often pointing straight at the bug! |
| **`TIMEOUT`** | Crimson | Execution exceeded the **2-second** time limit (usually an infinite loop, a binary search bound that stops shrinking, or a missing loop counter update). Remaining test cases stop immediately so you don't have to wait. |
| **`RUNTIME_ERROR`** | Crimson | Your program crashed or exited with a non-zero status. Look at the signal or traceback in the **Error** box:<br/>• `SIGSEGV` (signal `11`): invalid memory access, null pointer dereference, or unbalanced stack `ret` in Assembly.<br/>• `SIGFPE` (signal `8`): division by zero or signed `idiv` overflow.<br/>• `SIGXFSZ` (signal `25`): output exceeded 1 MB (usually an infinite `printf`/`print` loop).<br/>• Python `Traceback`: read the **bottom line** first for the exception type and line number. |

---

## Language Quick-Reference Cards

Keep these mental checklists handy—zero challenge answers here, just the fundamentals that catch programmers most often:

<details>
<summary><strong>C Quick-Reference Card</strong></summary>

- **Read `-Wall -Wextra -Werror` warnings carefully:** GCC flags suspicious patterns (like assignments inside conditionals, mismatched format specifiers, or unused variables) as hard errors. Fixing the warning cleanly is often half the debug.
- **`scanf` / `printf` & integer widths:**
  - Always pass addresses (`&x`) to `scanf` for scalar variables, and match format specifiers to the exact variable type (`%d` for `int`, `%lld` for `long long`, `%f` / `%.1f` for floating-point).
  - Watch 32-bit signed `int` overflow (~2.14 billion max) and remember that dividing two integers truncates before converting to a floating-point type.
- **Pointers, pass-by-value & memory:** C passes function arguments by value—modifying a caller's variable requires pointers and dereferencing. In pointer/list manipulations, check the order in which you save and overwrite links before advancing.
- **Loops & bounds:** Double-check `<` vs `<=`, midpoint termination conditions, and signed subtraction overflow when comparing extreme values.

</details>

<details>
<summary><strong>Python Quick-Reference Card</strong></summary>

- **Read tracebacks bottom-up:** The last line tells you *what* failed (`ValueError`, `TypeError`, `IndexError`); the line above tells you *where*.
- **`input()` always returns a `str`:** Convert strings explicitly before arithmetic—otherwise `+` concatenates text instead of adding numbers.
- **Watch indentation:** A single extra 4-space indent puts a `return` or `print` *inside* a loop instead of running after the loop finishes.
- **Classic Python mental checklist:**
  - `range(start, stop)` excludes `stop`.
  - Mutating a list while iterating over it shifts indices and can skip adjacent items.
  - Default parameter values are evaluated once when the function is defined, and list repetition (`*`) duplicates object references rather than cloning nested lists.
  - Functions defined inside loops look up enclosing loop variables at call time unless bound earlier.
  - Binary floating-point addition can accumulate tiny rounding drift—prefer tolerance-based or decimal comparisons over exact `==`.

</details>

<details>
<summary><strong>Intel <code>x86_64</code> Assembly (NASM) Quick-Reference Card</strong></summary>

> [!TIP]
> **New to Assembly? You don't have to write any I/O!**
> Behind the scenes, a hidden C harness (`driver.c`) reads all test inputs, calls your assembly function, and prints your return value. You only debug the short function in the editor.

- **Linux System V AMD64 Calling Convention:**
  - **1st argument:** `rdi`
  - **2nd argument:** `rsi`
  - **3rd / 4th / 5th / 6th arguments:** `rdx`, `rcx`, `r8`, `r9`
  - **Return value:** `rax`
- **Register preservation across `call`:**
  - **Caller-saved (can be overwritten by any `call`):** `rax`, `rcx`, `rdx`, `rsi`, `rdi`, `r8`–`r11`
  - **Callee-saved (preserved across `call`—save/restore with `push`/`pop` if you use them):** `rbx`, `rbp`, `r12`–`r15`
- **Signed vs. Unsigned Jumps (after `cmp a, b`):**
  - **Signed integers:** `jg` (>), `jge` (>=), `jl` (<), `jle` (<=)
  - **Unsigned integers:** `ja` (>), `jae` (>=), `jb` (<), `jbe` (<=) — negative two's-complement numbers look huge when compared unsigned!
- **64-bit types, division & stack discipline:**
  - A C `long` on 64-bit Linux is **8 bytes** wide.
  - Signed 64-bit `idiv` reads the full 128-bit signed dividend across `rdx:rax` (make sure `rdx` holds the sign extension of `rax`).
  - Keep `push` and `pop` balanced on every return path so `ret` always pops the real return address.

</details>

---

## Suggested Progression Paths

Not sure which bug to hunt next? Pick a themed playlist:

### 1. Warm-Up Sprint *(5–10 minutes — great for first-timers)*
- `py_easy_01` — **Sum Two Numbers** *(Python · Easy)*
- `c_easy_01` — **Equal or Not?** *(C · Easy)*
- `asm_easy_01` — **Add Two Numbers (ASM)** *(ASM `x86_64` · Easy)*
- `py_easy_02` — **Count Evens** *(Python · Easy)*
- `c_easy_02` — **Sum 1 to N** *(C · Easy)*

### 2. Pointer & Memory Gauntlet *(C & Assembly systems workout)*
- `c_med_01` — **Broken Swap** *(C · Medium)*
- `c_med_02` — **Reverse a String** *(C · Medium)*
- `asm_med_01` — **Sum Array (ASM)** *(ASM `x86_64` · Medium)*
- `asm_med_03` — **String Length (ASM)** *(ASM `x86_64` · Medium)*
- `c_hard_02` — **Reverse Linked List** *(C · Hard)*
- `asm_hard_02` — **Recursive Factorial (ASM)** *(ASM `x86_64` · Hard)*

### 3. Python Trap Safari *(classic interview & debugging gotchas)*
- `py_easy_01` — **Sum Two Numbers** *(Easy)*
- `py_med_01` — **Find Maximum** *(Medium)*
- `py_med_02` — **Remove Negatives** *(Medium)*
- `py_med_03` — **Mutable Default Bucket** *(Medium)*
- `py_hard_01` — **Late-Binding Lambdas** *(Hard)*
- `py_hard_02` — **Aliased Grid Rows** *(Hard)*
- `py_hard_03` — **Floating-Point Drift** *(Hard)*

### 4. Low-Level Boss Rush *(all 9 `x86_64` Assembly challenges in order)*
- **Easy:** `asm_easy_01` (*Add Two Numbers*) -> `asm_easy_02` (*Max of Two*) -> `asm_easy_03` (*Square a Number*)
- **Medium:** `asm_med_01` (*Sum Array*) -> `asm_med_02` (*Signed Division*) -> `asm_med_03` (*String Length*)
- **Hard:** `asm_hard_01` (*Caller-Saved Clobber*) -> `asm_hard_02` (*Recursive Factorial*) -> `asm_hard_03` (*Signed Array Max*)

---

## Club Booth Operator Playbook (For Volunteers)

Running **leetCP Debug** on a table laptop at an org fair, welcome week, or club night? Here is how to keep the line moving and the energy high.

### Pre-Event Laptop Checklist
- [ ] **Plug in the power adapter** and disable auto-sleep / screen lock in OS settings.
- [ ] **Pre-build & start the Docker container** (`make all && make verify`) *before* arriving at the booth so you don't download Ubuntu packages on event Wi-Fi.
- [ ] **Warm the browser cache while online:** Open `http://localhost:8000` once in Chrome/Firefox/Edge and verify Monaco Editor syntax highlighting loads cleanly. Leave that browser profile open so Monaco stays cached even if Wi-Fi drops later.
- [ ] **Go fullscreen (`F11`)** and set browser zoom to **`110%`–`125%`** so bystanders standing behind the laptop can read the code and cheer.
- [ ] **Run one sanity check:** Open `c_easy_01`, hit `Ctrl+Enter`, confirm you see the compiler error, then click **Reset Code** so the table is ready for Visitor #1.
- [ ] *(Optional)* **Bring a mini whiteboard + dry-erase marker** for a live speedrun leaderboard—since the app intentionally stores zero user accounts or scores.

### Running a Fast 2–4 Minute Turn
1. **Quick level check:** Ask *"Python, C, or feeling brave with x86 Assembly?"*
   - **Freshmen / first-year students:** Start on **Python Easy** (`py_easy_01` or `py_easy_02`) or **C Easy** (`c_easy_01` or `c_easy_02`).
   - **Upperclassmen / competitive programmers:** Pitch **C Medium/Hard** (`c_med_03`, `c_hard_01`, `c_hard_03`) or **Python Hard** (`py_hard_01`–`03`).
   - **Systems / OS / Architecture fans:** Jump straight into **ASM `x86_64`** (`asm_med_02`, `asm_hard_01`, `asm_hard_02`).
2. **Keep momentum up:** If a visitor stalls for ~60–90 seconds, suggest clicking **Show Hint**—it gives a nudge without giving away the answer.
3. **One-second handoff:** Once they hit **`BUG SQUASHED!`** (or wrap up), click **Reset Code** (same challenge for the next person) or **Random** (fresh challenge)—the editor resets and the stopwatch restarts at `00:00` automatically.

### Fun Booth Mini-Formats
- **No-Hint Bonus:** Candy, stickers, or bragging rights for squashing a Medium or Hard bug without clicking **Show Hint**.
- **Tag-Team Debug:** Two friends share the keyboard—one reads the test cases and compiler output aloud ("navigator"), the other types ("driver").
- **Whiteboard Speedrun:** Pick one featured challenge per hour (e.g., *Hour 1: `c_med_02`*, *Hour 2: `asm_easy_02`*, *Hour 3: `py_hard_02`*) and write the top 3 `MM:SS` times from the **`BUG SQUASHED!`** banner on a whiteboard.

---

## FAQ & Quick Fixes

<details>
<summary><strong>Why didn't my code save after I refreshed the page?</strong></summary>

By design! **leetCP Debug** has no login, no database, and no localStorage persistence so a shared club booth laptop never leaks one student's finished solution to the next visitor. Refreshing the page—or clicking **Reset Code**—always gives you a clean slate.

</details>

<details>
<summary><strong>Why did I get a Compilation Error on C code that compiles on my own laptop?</strong></summary>

The C runner compiles with `gcc -O0 -Wall -Wextra -Werror`, which intentionally treats compiler warnings as errors. Warnings like assigning inside an `if` condition, unused variables, or mismatched `printf` format specifiers are blocked—and fixing the warning often fixes the hidden bug too!

</details>

<details>
<summary><strong>What if campus Wi-Fi dies during our club event?</strong></summary>

All code compilation, execution, and test validation run **100% locally** on your laptop—no internet is required to grade C, Python, or ASM submissions! Only the Monaco Editor JavaScript files load from jsDelivr CDN on first visit. If you opened `http://localhost:8000` once while online, your browser cache keeps Monaco working; even on a totally cold offline load, the app automatically falls back to a clean monospace text editor so the booth never goes down.

</details>

<details>
<summary><strong>Why did my run say <code>TIMEOUT</code> after 2 seconds?</strong></summary>

Every test case has a strict 2-second CPU and wall-clock limit so infinite loops can't freeze the app. Check your loop termination condition, binary search midpoint rounding, or recursive base case.

</details>

<details>
<summary><strong>Can I contribute a new debugging challenge to the club pack?</strong></summary>

Yes! Each challenge is a single JSON file in `challenges/`. Check the **[Authoring New Challenges](DEV_README.md#authoring-new-challenges-step-by-step-guide)** section in `DEV_README.md` for the schema, templates, and how to run `make verify` before opening a PR—or open **[`docs/project-deep-dive.html`](docs/project-deep-dive.html)** (*Interactive Architecture & Engineering Deep Dive — open locally in any browser, works offline*) to explore how the whole system works under the hood.

</details>
