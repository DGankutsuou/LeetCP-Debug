(() => {
  "use strict";

  const MONACO_VERSION = "0.52.2";
  const MONACO_BASE_URL = `https://cdn.jsdelivr.net/npm/monaco-editor@${MONACO_VERSION}/min`;
  const MONACO_VS_URL = `${MONACO_BASE_URL}/vs`;

  // Application state
  let allChallenges = [];
  let filteredChallenges = [];
  let currentChallenge = null;
  let isRunning = false;

  // Editor state (Monaco or graceful fallback textarea)
  let monacoEditor = null;
  let fallbackTextarea = null;
  let pendingEditorState = { code: "", language: "plaintext", readOnly: true };

  // Stopwatch state
  let timerIntervalId = null;
  let timerStartMs = 0;

  // DOM references
  const languageFilterEl = document.getElementById("language-filter");
  const difficultyFilterEl = document.getElementById("difficulty-filter");
  const challengeSelectEl = document.getElementById("challenge-select");
  const stopwatchEl = document.getElementById("stopwatch");
  const resetBtnEl = document.getElementById("reset-btn");
  const randomBtnEl = document.getElementById("random-btn");
  const runBtnEl = document.getElementById("run-btn");

  const assignmentContentEl = document.getElementById("assignment-content");
  const emptyStateEl = document.getElementById("empty-state");
  const emptyStateTitleEl = document.getElementById("empty-state-title");
  const emptyStateMessageEl = document.getElementById("empty-state-message");

  const challengeTitleEl = document.getElementById("challenge-title");
  const badgeLanguageEl = document.getElementById("badge-language");
  const badgeDifficultyEl = document.getElementById("badge-difficulty");
  const challengeDescriptionEl = document.getElementById("challenge-description");
  const testCasesListEl = document.getElementById("test-cases-list");
  const hintSectionEl = document.getElementById("hint-section");
  const hintToggleBtnEl = document.getElementById("hint-toggle-btn");
  const hintBoxEl = document.getElementById("hint-box");

  const editorContainerEl = document.getElementById("editor-container");
  const resultsMetaEl = document.getElementById("results-meta");
  const resultsOutputEl = document.getElementById("results-output");

  // ---------------------------------------------------------------------------
  // Helpers: language & difficulty normalization
  // ---------------------------------------------------------------------------

  function normalizeLanguage(lang) {
    const raw = String(lang || "").trim().toLowerCase();
    if (raw === "c") return "c";
    if (["asm", "asm_x86_64", "x86_64", "x86-64", "assembly", "nasm"].includes(raw)) {
      return "asm_x86_64";
    }
    if (["python", "py", "python3"].includes(raw)) return "python";
    return raw;
  }

  function formatLanguageLabel(lang) {
    const norm = normalizeLanguage(lang);
    if (norm === "c") return "C";
    if (norm === "asm_x86_64") return "ASM x86_64";
    if (norm === "python") return "Python";
    return String(lang || "Unknown").toUpperCase();
  }

  function formatDifficultyLabel(diff) {
    const raw = String(diff || "").trim().toLowerCase();
    if (!raw) return "Unknown";
    return raw.charAt(0).toUpperCase() + raw.slice(1);
  }

  function getMonacoLanguage(lang) {
    const norm = normalizeLanguage(lang);
    if (norm === "c") return "c";
    if (norm === "python") return "python";
    if (norm === "asm_x86_64") return "asm_x86_64";
    return "plaintext";
  }

  function formatTestIO(value) {
    if (value === null || value === undefined || value === "") {
      return { text: "(empty)", isEmpty: true };
    }
    const cleaned = String(value).replace(/\r\n/g, "\n").replace(/\n$/, "");
    if (cleaned === "") {
      return { text: "(empty)", isEmpty: true };
    }
    return { text: cleaned, isEmpty: false };
  }

  // ---------------------------------------------------------------------------
  // Stopwatch (MM:SS)
  // ---------------------------------------------------------------------------

  function formatElapsed(totalSeconds) {
    const mins = Math.floor(totalSeconds / 60);
    const secs = totalSeconds % 60;
    return `${String(mins).padStart(2, "0")}:${String(secs).padStart(2, "0")}`;
  }

  function updateStopwatchDisplay() {
    const elapsedSec = Math.max(0, Math.floor((Date.now() - timerStartMs) / 1000));
    stopwatchEl.textContent = formatElapsed(elapsedSec);
  }

  function startStopwatch() {
    if (timerIntervalId !== null) {
      clearInterval(timerIntervalId);
    }
    stopwatchEl.classList.remove("stopwatch-solved");
    timerStartMs = Date.now();
    stopwatchEl.textContent = "00:00";
    timerIntervalId = setInterval(updateStopwatchDisplay, 500);
  }

  function pauseStopwatch() {
    if (timerIntervalId !== null) {
      updateStopwatchDisplay();
      clearInterval(timerIntervalId);
      timerIntervalId = null;
    }
    stopwatchEl.classList.add("stopwatch-solved");
    return stopwatchEl.textContent;
  }

  function stopStopwatch() {
    if (timerIntervalId !== null) {
      clearInterval(timerIntervalId);
      timerIntervalId = null;
    }
    stopwatchEl.classList.remove("stopwatch-solved");
    stopwatchEl.textContent = "00:00";
  }

  // ---------------------------------------------------------------------------
  // Editor abstraction (Monaco + graceful fallback)
  // ---------------------------------------------------------------------------

  function applyEditorState(code, language, readOnly) {
    pendingEditorState = { code, language, readOnly };

    if (monacoEditor && window.monaco) {
      const model = monacoEditor.getModel();
      if (model) {
        window.monaco.editor.setModelLanguage(model, language);
        model.updateOptions({ tabSize: 4, insertSpaces: true });
      }
      monacoEditor.updateOptions({ readOnly });
      monacoEditor.setValue(code);
      monacoEditor.setScrollTop(0);
      monacoEditor.setPosition({ lineNumber: 1, column: 1 });
      return;
    }

    if (fallbackTextarea) {
      fallbackTextarea.value = code;
      fallbackTextarea.readOnly = readOnly;
    }
  }

  function getEditorCode() {
    if (monacoEditor) {
      return monacoEditor.getValue();
    }
    if (fallbackTextarea) {
      return fallbackTextarea.value;
    }
    return pendingEditorState.code;
  }

  function mountFallbackEditor() {
    if (fallbackTextarea || monacoEditor) return;
    editorContainerEl.innerHTML = "";
    const textarea = document.createElement("textarea");
    textarea.className = "editor-fallback";
    textarea.spellcheck = false;
    textarea.setAttribute("aria-label", "Code editor");
    textarea.value = pendingEditorState.code;
    textarea.readOnly = pendingEditorState.readOnly;
    editorContainerEl.appendChild(textarea);
    fallbackTextarea = textarea;
  }

  function registerAsmX8664Language(monaco) {
    if (monaco.languages.getLanguages().some((l) => l.id === "asm_x86_64")) {
      return;
    }
    monaco.languages.register({ id: "asm_x86_64" });
    monaco.languages.setMonarchTokensProvider("asm_x86_64", {
      ignoreCase: true,
      instructions: [
        "mov", "movzx", "movsx", "movsxd", "lea", "add", "sub", "imul", "idiv",
        "mul", "div", "inc", "dec", "neg", "and", "or", "xor", "not", "shl",
        "shr", "sar", "sal", "rol", "ror", "cmp", "test", "jmp", "je", "jne",
        "jz", "jnz", "jg", "jge", "jl", "jle", "ja", "jae", "jb", "jbe", "js",
        "jns", "ret", "call", "push", "pop", "syscall", "nop", "cqo", "cdq",
        "cmove", "cmovne", "cmovg", "cmovge", "cmovl", "cmovle", "sete",
        "setne", "setg", "setge", "setl", "setle", "xchg",
      ],
      registers: [
        "rax", "rbx", "rcx", "rdx", "rsi", "rdi", "rsp", "rbp", "rip",
        "r8", "r9", "r10", "r11", "r12", "r13", "r14", "r15",
        "eax", "ebx", "ecx", "edx", "esi", "edi", "esp", "ebp",
        "r8d", "r9d", "r10d", "r11d", "r12d", "r13d", "r14d", "r15d",
        "ax", "bx", "cx", "dx", "si", "di", "sp", "bp",
        "r8w", "r9w", "r10w", "r11w", "r12w", "r13w", "r14w", "r15w",
        "al", "ah", "bl", "bh", "cl", "ch", "dl", "dh", "sil", "dil", "spl", "bpl",
        "r8b", "r9b", "r10b", "r11b", "r12b", "r13b", "r14b", "r15b",
      ],
      directives: [
        "section", "global", "extern", "default", "rel", "bits", "equ",
        "db", "dw", "dd", "dq", "resb", "resw", "resd", "resq",
        "byte", "word", "dword", "qword", "ptr",
      ],
      tokenizer: {
        root: [
          [/;.*$/, "comment"],
          [/^\s*[a-zA-Z_.$][\w.$]*:/, "type.identifier"],
          [/\.[a-zA-Z_][\w.]*/, "meta.directive"],
          [/\b0x[0-9a-fA-F]+\b/, "number.hex"],
          [/\b0b[01]+\b/, "number"],
          [/\b\d+\b/, "number"],
          [/"([^"\\]|\\.)*"/, "string"],
          [/'([^'\\]|\\.)*'/, "string"],
          [/[a-zA-Z_]\w*/, {
            cases: {
              "@instructions": "keyword",
              "@registers": "variable.predefined",
              "@directives": "meta.directive",
              "@default": "identifier",
            },
          }],
          [/[\[\],+\-*]/, "delimiter"],
        ],
      },
    });
  }

  function initMonacoEditor() {
    if (typeof window.require !== "function") {
      mountFallbackEditor();
      return;
    }

    // Avoid cross-origin worker issues when loading Monaco from jsDelivr
    window.MonacoEnvironment = {
      getWorkerUrl() {
        const proxy = `self.MonacoEnvironment = { baseUrl: '${MONACO_BASE_URL}/' }; importScripts('${MONACO_VS_URL}/base/worker/workerMain.js');`;
        return "data:text/javascript;charset=utf-8," + encodeURIComponent(proxy);
      },
    };

    window.require.config({ paths: { vs: MONACO_VS_URL } });

    window.require(
      ["vs/editor/editor.main"],
      () => {
        const monaco = window.monaco;
        registerAsmX8664Language(monaco);

        monaco.editor.defineTheme("leetcp-warm-dark", {
          base: "vs-dark",
          inherit: true,
          rules: [
            { token: "", foreground: "e6e1d6", background: "141311" },
            { token: "comment", foreground: "7d776b", fontStyle: "italic" },
            { token: "keyword", foreground: "c9943e" },
            { token: "meta.directive", foreground: "c47218" },
            { token: "string", foreground: "6ba37a" },
            { token: "number", foreground: "d68224" },
            { token: "number.hex", foreground: "d68224" },
            { token: "type", foreground: "d4b589" },
            { token: "type.identifier", foreground: "e0a96d", fontStyle: "bold" },
            { token: "variable.predefined", foreground: "8bb096" },
            { token: "delimiter", foreground: "9e988c" },
            { token: "operator", foreground: "c9b99b" },
          ],
          colors: {
            "editor.background": "#141311",
            "editor.foreground": "#e6e1d6",
            "editorGutter.background": "#141311",
            "editorLineNumber.foreground": "#6d685e",
            "editorLineNumber.activeForeground": "#c47218",
            "editorCursor.foreground": "#c47218",
            "editor.lineHighlightBackground": "#1c1a17",
            "editor.lineHighlightBorder": "#26231f",
            "editor.selectionBackground": "#3d3428",
            "editor.inactiveSelectionBackground": "#2b261f",
            "editorIndentGuide.background1": "#262420",
            "editorIndentGuide.activeBackground1": "#444038",
            "editorWidget.background": "#21201d",
            "editorWidget.border": "#36332d",
            "editorSuggestWidget.background": "#21201d",
            "editorSuggestWidget.border": "#36332d",
            "editorSuggestWidget.selectedBackground": "#2b2925",
            "scrollbarSlider.background": "#3d3932aa",
            "scrollbarSlider.hoverBackground": "#4e4940cc",
            "scrollbarSlider.activeBackground": "#5c564b",
          },
        });

        monacoEditor = monaco.editor.create(editorContainerEl, {
          value: pendingEditorState.code,
          language: pendingEditorState.language,
          theme: "leetcp-warm-dark",
          readOnly: pendingEditorState.readOnly,
          lineNumbers: "on",
          tabSize: 4,
          insertSpaces: true,
          detectIndentation: false,
          minimap: { enabled: false },
          automaticLayout: true,
          scrollBeyondLastLine: false,
          renderLineHighlight: "line",
          overviewRulerBorder: false,
          fontSize: 14,
          lineHeight: 22,
          fontFamily:
            '"JetBrains Mono", "Fira Code", "Cascadia Code", ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, monospace',
          padding: { top: 12, bottom: 12 },
          scrollbar: {
            verticalScrollbarSize: 8,
            horizontalScrollbarSize: 8,
          },
        });

        // Bind Ctrl+Enter / Cmd+Enter inside Monaco to Run & Validate
        monacoEditor.addCommand(
          monaco.KeyMod.CtrlCmd | monaco.KeyCode.Enter,
          () => handleRunAndValidate()
        );

        // Apply latest state in case challenges finished loading during init
        applyEditorState(
          pendingEditorState.code,
          pendingEditorState.language,
          pendingEditorState.readOnly
        );
      },
      () => {
        mountFallbackEditor();
      }
    );
  }

  // ---------------------------------------------------------------------------
  // Rendering: Left Pane, Dropdown, Test Results
  // ---------------------------------------------------------------------------

  function resetResultsPanel() {
    resultsMetaEl.textContent = "";
    resultsOutputEl.innerHTML = "";
    const p = document.createElement("p");
    p.className = "results-idle";
    p.textContent =
      'Click "Run & Validate" or press Ctrl+Enter to test your fix.';
    resultsOutputEl.appendChild(p);
  }

  function createIOColumn(labelText, rawValue, isErrorStyle = false) {
    const col = document.createElement("div");
    col.className = "test-io-col";

    const label = document.createElement("span");
    label.className = "test-io-label";
    label.textContent = labelText;

    const pre = document.createElement("pre");
    if (isErrorStyle) {
      pre.className = "code-box code-box-error";
      pre.textContent = String(rawValue || "Unknown error");
    } else {
      const formatted = formatTestIO(rawValue);
      pre.className = formatted.isEmpty
        ? "code-box code-box-empty"
        : "code-box";
      pre.textContent = formatted.text;
    }

    col.append(label, pre);
    return col;
  }

  function renderCompileError(compilerOutput) {
    resultsMetaEl.textContent = "Compile Error";
    resultsOutputEl.innerHTML = "";

    const block = document.createElement("div");
    block.className = "compile-error-block";

    const label = document.createElement("p");
    label.className = "compile-error-label";
    label.textContent = "Compilation Error";

    const pre = document.createElement("pre");
    pre.className = "code-box compile-output";
    pre.textContent =
      (compilerOutput && compilerOutput.trim()) ||
      "Compilation failed with no output.";

    block.append(label, pre);
    resultsOutputEl.appendChild(block);
  }

  function renderUnsupported(message) {
    resultsMetaEl.textContent = "Unsupported";
    resultsOutputEl.innerHTML = "";

    const banner = document.createElement("div");
    banner.className = "result-banner";

    const title = document.createElement("p");
    title.className = "result-status-title";
    title.textContent =
      message || "Runner for this language is not enabled yet.";

    banner.appendChild(title);
    resultsOutputEl.appendChild(banner);
  }

  function renderRequestError(message) {
    resultsMetaEl.textContent = "Request Error";
    resultsOutputEl.innerHTML = "";

    const block = document.createElement("div");
    block.className = "compile-error-block";

    const label = document.createElement("p");
    label.className = "compile-error-label";
    label.textContent = "Execution Request Failed";

    const pre = document.createElement("pre");
    pre.className = "code-box compile-output";
    pre.textContent = message;

    block.append(label, pre);
    resultsOutputEl.appendChild(block);
  }

  function handleNextChallenge(noteEl) {
    if (!currentChallenge) return;

    if (filteredChallenges.length > 1) {
      const idx = filteredChallenges.findIndex(
        (ch) => ch.id === currentChallenge.id
      );
      const next = filteredChallenges[(idx + 1) % filteredChallenges.length];
      challengeSelectEl.value = next.id;
      renderChallenge(next);
      return;
    }

    if (allChallenges.length > 1) {
      const idx = allChallenges.findIndex(
        (ch) => ch.id === currentChallenge.id
      );
      const next = allChallenges[(idx + 1) % allChallenges.length];
      languageFilterEl.value = "all";
      difficultyFilterEl.value = "all";
      filteredChallenges = [...allChallenges];
      rebuildChallengeDropdown();
      challengeSelectEl.value = next.id;
      renderChallenge(next);
      return;
    }

    if (noteEl) {
      noteEl.textContent = "No other challenges loaded yet.";
    }
  }

  function renderRunResults(data) {
    if (data.status === "unsupported") {
      renderUnsupported(data.compiler_output);
      return;
    }

    if (data.status === "compile_error") {
      renderCompileError(data.compiler_output);
      return;
    }

    const passedCount = Number(data.passed_count || 0);
    const totalCount = Number(data.total_count || 0);
    const isPassed = data.status === "passed";

    resultsMetaEl.textContent = `${passedCount} / ${totalCount} passed`;
    resultsOutputEl.innerHTML = "";

    // 1. Victory Banner on full pass
    if (isPassed) {
      const solveTime = pauseStopwatch();

      const victory = document.createElement("div");
      victory.className = "victory-banner";

      const info = document.createElement("div");
      info.className = "victory-info";

      const title = document.createElement("p");
      title.className = "victory-title";
      title.textContent = "BUG SQUASHED!";

      const timeLine = document.createElement("p");
      timeLine.className = "victory-time";
      timeLine.append("Solved in ");
      const timeVal = document.createElement("span");
      timeVal.className = "victory-time-val";
      timeVal.textContent = solveTime;
      timeLine.appendChild(timeVal);

      info.append(title, timeLine);

      const actions = document.createElement("div");
      actions.className = "victory-actions";

      const noteEl = document.createElement("span");
      noteEl.className = "victory-note";

      const nextBtn = document.createElement("button");
      nextBtn.type = "button";
      nextBtn.className = "btn btn-primary";
      nextBtn.textContent = "Next Challenge";
      nextBtn.addEventListener("click", () => handleNextChallenge(noteEl));

      actions.append(noteEl, nextBtn);
      victory.append(info, actions);
      resultsOutputEl.appendChild(victory);
    }

    // 2. Compact summary bar
    const summary = document.createElement("div");
    summary.className = isPassed
      ? "results-summary results-summary-passed"
      : "results-summary results-summary-failed";
    summary.textContent = `${passedCount} / ${totalCount} Test Cases Passed`;
    resultsOutputEl.appendChild(summary);

    // 3. Optional GCC compiler warnings
    if (data.compiler_output && data.compiler_output.trim()) {
      const warnBlock = document.createElement("div");
      warnBlock.className = "compiler-warnings-block";

      const warnLabel = document.createElement("p");
      warnLabel.className = "compiler-warnings-label";
      warnLabel.textContent = "Compiler Warnings";

      const warnPre = document.createElement("pre");
      warnPre.className = "code-box compile-output";
      warnPre.textContent = data.compiler_output.trim();

      warnBlock.append(warnLabel, warnPre);
      resultsOutputEl.appendChild(warnBlock);
    }

    // 4. Individual test case cards
    const casesList = document.createElement("div");
    casesList.className = "result-cases-list";

    const cases = Array.isArray(data.results) ? data.results : [];
    cases.forEach((tc, index) => {
      const caseNum = tc.case || index + 1;
      const caseStatus = String(tc.status || "FAIL").toUpperCase();
      const casePassed = caseStatus === "PASS";

      const card = document.createElement("div");
      card.className = "result-case-card";

      const header = document.createElement("div");
      header.className = "result-case-header";

      const nameEl = document.createElement("span");
      nameEl.className = "result-case-name";
      nameEl.textContent = `Case ${caseNum}`;

      const badge = document.createElement("span");
      badge.className = casePassed
        ? "result-badge result-badge-pass"
        : "result-badge result-badge-fail";
      badge.textContent = caseStatus;

      header.append(nameEl, badge);

      const grid = document.createElement("div");
      grid.className = "result-io-grid";

      grid.appendChild(createIOColumn("Input", tc.input));
      grid.appendChild(createIOColumn("Expected", tc.expected));

      if (tc.error) {
        grid.appendChild(createIOColumn("Error", tc.error, true));
      } else {
        grid.appendChild(createIOColumn("Actual", tc.actual));
      }

      card.append(header, grid);

      if (tc.error && tc.actual && String(tc.actual).trim() !== "") {
        const partialRow = document.createElement("div");
        partialRow.className = "result-partial-row";
        partialRow.appendChild(createIOColumn("Actual Output (Before Error)", tc.actual));
        card.appendChild(partialRow);
      }

      casesList.appendChild(card);
    });

    resultsOutputEl.appendChild(casesList);
  }

  function setHintExpanded(expanded) {
    hintBoxEl.hidden = !expanded;
    hintToggleBtnEl.setAttribute("aria-expanded", String(expanded));
    hintToggleBtnEl.textContent = expanded ? "Hide Hint" : "Show Hint";
  }

  function renderEmptyState(title, message) {
    currentChallenge = null;
    assignmentContentEl.hidden = true;
    emptyStateEl.hidden = false;
    emptyStateTitleEl.textContent = title;
    emptyStateMessageEl.textContent = message;

    resetBtnEl.disabled = true;
    randomBtnEl.disabled = true;
    runBtnEl.disabled = true;

    stopStopwatch();
    applyEditorState("", "plaintext", true);
    resetResultsPanel();
  }

  function renderChallenge(challenge) {
    currentChallenge = challenge;
    assignmentContentEl.hidden = false;
    emptyStateEl.hidden = true;

    resetBtnEl.disabled = false;
    randomBtnEl.disabled = filteredChallenges.length === 0;
    runBtnEl.disabled = isRunning;

    // Header & badges
    challengeTitleEl.textContent = challenge.title || challenge.id;
    badgeLanguageEl.textContent = formatLanguageLabel(challenge.language);

    const diffRaw = String(challenge.difficulty || "").toLowerCase();
    badgeDifficultyEl.textContent = formatDifficultyLabel(diffRaw);
    badgeDifficultyEl.className = "badge";
    if (diffRaw === "easy") {
      badgeDifficultyEl.classList.add("badge-easy");
    } else if (diffRaw === "medium") {
      badgeDifficultyEl.classList.add("badge-medium");
    } else {
      badgeDifficultyEl.classList.add("badge-hard");
    }

    // Problem description
    challengeDescriptionEl.textContent = challenge.description || "";

    // Expected test cases
    testCasesListEl.innerHTML = "";
    const testCases = Array.isArray(challenge.test_cases) ? challenge.test_cases : [];
    if (testCases.length === 0) {
      const emptyMsg = document.createElement("p");
      emptyMsg.className = "results-idle";
      emptyMsg.textContent = "No sample test cases provided.";
      testCasesListEl.appendChild(emptyMsg);
    } else {
      testCases.forEach((tc, index) => {
        const card = document.createElement("div");
        card.className = "test-case-card";

        const heading = document.createElement("div");
        heading.className = "test-case-title";
        heading.textContent = `Case ${index + 1}`;

        const grid = document.createElement("div");
        grid.className = "test-case-grid";

        grid.appendChild(createIOColumn("Input", tc.input));
        grid.appendChild(createIOColumn("Expected Output", tc.expected));

        card.append(heading, grid);
        testCasesListEl.appendChild(card);
      });
    }

    // Hint section (collapsed on challenge load)
    if (challenge.hint) {
      hintSectionEl.hidden = false;
      hintBoxEl.textContent = challenge.hint;
      setHintExpanded(false);
    } else {
      hintSectionEl.hidden = true;
      hintBoxEl.textContent = "";
      setHintExpanded(false);
    }

    // Sync dropdown selection
    if (challengeSelectEl.value !== challenge.id) {
      challengeSelectEl.value = challenge.id;
    }

    // Load broken_code into Monaco and start timer
    applyEditorState(
      challenge.broken_code || "",
      getMonacoLanguage(challenge.language),
      false
    );
    resetResultsPanel();
    startStopwatch();
  }

  function rebuildChallengeDropdown() {
    challengeSelectEl.innerHTML = "";

    if (filteredChallenges.length === 0) {
      const opt = document.createElement("option");
      opt.value = "";
      opt.textContent = "No matching challenges";
      opt.disabled = true;
      opt.selected = true;
      challengeSelectEl.appendChild(opt);
      challengeSelectEl.disabled = true;
      return;
    }

    challengeSelectEl.disabled = false;
    filteredChallenges.forEach((ch) => {
      const opt = document.createElement("option");
      opt.value = ch.id;
      opt.textContent = `${ch.title} (${formatLanguageLabel(ch.language)} · ${formatDifficultyLabel(ch.difficulty)})`;
      challengeSelectEl.appendChild(opt);
    });
  }

  function applyFilters() {
    const selectedLang = languageFilterEl.value;
    const selectedDiff = difficultyFilterEl.value;

    filteredChallenges = allChallenges.filter((ch) => {
      const langMatches =
        selectedLang === "all" || normalizeLanguage(ch.language) === selectedLang;
      const diffMatches =
        selectedDiff === "all" ||
        String(ch.difficulty || "").toLowerCase() === selectedDiff;
      return langMatches && diffMatches;
    });

    rebuildChallengeDropdown();

    if (filteredChallenges.length === 0) {
      const langName =
        selectedLang === "all" ? "any language" : formatLanguageLabel(selectedLang);
      const diffName =
        selectedDiff === "all"
          ? "any difficulty"
          : formatDifficultyLabel(selectedDiff);
      renderEmptyState(
        "No Matching Challenges",
        `No challenges are available yet for ${langName} (${diffName}). Switch a filter back to "All" to continue.`
      );
      return;
    }

    renderChallenge(filteredChallenges[0]);
  }

  // ---------------------------------------------------------------------------
  // User Actions
  // ---------------------------------------------------------------------------

  function handleResetCode() {
    if (!currentChallenge) return;
    applyEditorState(
      currentChallenge.broken_code || "",
      getMonacoLanguage(currentChallenge.language),
      false
    );
    resetResultsPanel();
    startStopwatch();
  }

  function handleRandomChallenge() {
    if (filteredChallenges.length === 0) return;

    let pool = filteredChallenges;
    if (filteredChallenges.length > 1 && currentChallenge) {
      pool = filteredChallenges.filter((ch) => ch.id !== currentChallenge.id);
    }
    const picked = pool[Math.floor(Math.random() * pool.length)];
    challengeSelectEl.value = picked.id;
    renderChallenge(picked);
  }

  async function handleRunAndValidate() {
    if (!currentChallenge || isRunning) return;

    const targetChallengeId = currentChallenge.id;
    const liveCode = getEditorCode();

    isRunning = true;
    runBtnEl.disabled = true;
    runBtnEl.textContent = "Running...";
    resultsMetaEl.textContent = "Running...";
    resultsOutputEl.innerHTML = "";

    const runningMsg = document.createElement("p");
    runningMsg.className = "results-idle";
    runningMsg.textContent = "Compiling and executing test cases...";
    resultsOutputEl.appendChild(runningMsg);

    try {
      const response = await fetch("/api/run", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          challenge_id: targetChallengeId,
          code: liveCode,
        }),
      });

      if (!response.ok) {
        let detail = `HTTP ${response.status}`;
        try {
          const errJson = await response.json();
          if (errJson && errJson.detail) {
            detail = `${detail}: ${errJson.detail}`;
          }
        } catch (_) {
          // Ignore non-JSON error body
        }
        throw new Error(detail);
      }

      const data = await response.json();

      // Guard against stale response if user switched challenges mid-run
      if (!currentChallenge || currentChallenge.id !== targetChallengeId) {
        return;
      }

      renderRunResults(data);
    } catch (err) {
      if (currentChallenge && currentChallenge.id === targetChallengeId) {
        renderRequestError(err.message || "Unexpected network error.");
      }
    } finally {
      isRunning = false;
      runBtnEl.textContent = "Run & Validate";
      runBtnEl.disabled = !currentChallenge;
    }
  }

  // ---------------------------------------------------------------------------
  // Event Listeners & Bootstrap
  // ---------------------------------------------------------------------------

  languageFilterEl.addEventListener("change", applyFilters);
  difficultyFilterEl.addEventListener("change", applyFilters);

  challengeSelectEl.addEventListener("change", () => {
    const selectedId = challengeSelectEl.value;
    const found = filteredChallenges.find((ch) => ch.id === selectedId);
    if (found) {
      renderChallenge(found);
    }
  });

  hintToggleBtnEl.addEventListener("click", () => {
    setHintExpanded(hintBoxEl.hidden);
  });

  resetBtnEl.addEventListener("click", handleResetCode);
  randomBtnEl.addEventListener("click", handleRandomChallenge);
  runBtnEl.addEventListener("click", handleRunAndValidate);

  // Global Ctrl+Enter / Cmd+Enter shortcut when focus is outside Monaco
  document.addEventListener("keydown", (event) => {
    if ((event.ctrlKey || event.metaKey) && event.key === "Enter") {
      if (monacoEditor && monacoEditor.hasTextFocus()) {
        return; // Handled by Monaco's own command binding
      }
      event.preventDefault();
      handleRunAndValidate();
    }
  });

  async function bootstrap() {
    initMonacoEditor();

    try {
      const response = await fetch("/api/challenges");
      if (!response.ok) {
        throw new Error(`HTTP ${response.status}`);
      }
      const data = await response.json();
      allChallenges = Array.isArray(data) ? data : [];

      if (allChallenges.length === 0) {
        rebuildChallengeDropdown();
        renderEmptyState(
          "No Challenges Loaded",
          "The backend returned an empty challenge list."
        );
        return;
      }

      applyFilters();
    } catch (err) {
      renderEmptyState(
        "Failed to Load Challenges",
        `Could not fetch /api/challenges: ${err.message}`
      );
    }
  }

  bootstrap();
})();
