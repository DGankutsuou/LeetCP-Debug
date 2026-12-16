import platform
import resource
import shutil
import signal
import subprocess
import tempfile
from pathlib import Path
from typing import Any

COMPILE_TIMEOUT_SEC = 5.0
PYTHON_SYNTAX_TIMEOUT_SEC = 3.0
RUN_TIMEOUT_SEC = 2.0

CPU_SOFT_LIMIT_SEC = 2
CPU_HARD_LIMIT_SEC = 3
MEMORY_LIMIT_BYTES = 256 * 1024 * 1024  # 256 MB (C / native x86_64 ASM)
PYTHON_MEMORY_LIMIT_BYTES = 512 * 1024 * 1024  # 512 MB (Python interpreter)
FILE_SIZE_LIMIT_BYTES = 1 * 1024 * 1024  # 1 MB

MAX_COMPILER_OUTPUT_CHARS = 4000
MAX_CASE_OUTPUT_CHARS = 2000
MAX_READ_BYTES = 16384  # Safe upper bound when reading output files from disk


def _truncate(text: str, limit: int) -> str:
    if len(text) <= limit:
        return text
    suffix = "\n... [output truncated]"
    return text[: max(0, limit - len(suffix))] + suffix


def _normalize_output(text: str) -> str:
    return text.replace("\r\n", "\n").replace("\r", "\n").strip()


def _read_truncated_file(path: Path, char_limit: int) -> str:
    if not path.exists():
        return ""
    with path.open("rb") as f:
        raw = f.read(MAX_READ_BYTES)
    text = raw.decode("utf-8", errors="replace")
    return _truncate(text, char_limit)


def _make_resource_limiter(memory_limit_bytes: int | None):
    def _apply_limits() -> None:
        resource.setrlimit(
            resource.RLIMIT_CPU, (CPU_SOFT_LIMIT_SEC, CPU_HARD_LIMIT_SEC)
        )
        if memory_limit_bytes is not None:
            resource.setrlimit(
                resource.RLIMIT_AS, (memory_limit_bytes, memory_limit_bytes)
            )
        resource.setrlimit(
            resource.RLIMIT_FSIZE, (FILE_SIZE_LIMIT_BYTES, FILE_SIZE_LIMIT_BYTES)
        )

    return _apply_limits


def _format_runtime_error(returncode: int, stderr_text: str) -> str:
    if returncode < 0:
        sig_num = -returncode
        try:
            sig_name = signal.Signals(sig_num).name
        except ValueError:
            sig_name = f"SIG{sig_num}"
        if sig_num == signal.SIGXFSZ:
            header = f"Output limit exceeded (signal {sig_num}: {sig_name})"
        else:
            header = f"Process terminated by signal {sig_num} ({sig_name})"
    else:
        header = f"Exited with non-zero status {returncode}"

    cleaned_stderr = stderr_text.strip()
    if cleaned_stderr:
        return _truncate(f"{header}\n{cleaned_stderr}", MAX_CASE_OUTPUT_CHARS)
    return header


def _compile_error_response(output: str, total_count: int) -> dict[str, Any]:
    return {
        "status": "compile_error",
        "compiler_output": _truncate(output, MAX_COMPILER_OUTPUT_CHARS),
        "results": [],
        "passed_count": 0,
        "total_count": total_count,
    }


def _execute_test_cases(
    run_cmd: list[str],
    tmpdir: str,
    test_cases: list[dict[str, Any]],
    compiler_warnings: str,
    memory_limit_bytes: int | None,
) -> dict[str, Any]:
    tmp_path = Path(tmpdir)
    total_count = len(test_cases)
    results: list[dict[str, Any]] = []
    passed_count = 0
    limiter = _make_resource_limiter(memory_limit_bytes=memory_limit_bytes)

    for idx, tc in enumerate(test_cases, start=1):
        tc_input = str(tc.get("input", ""))
        tc_expected = str(tc.get("expected", ""))

        stdout_path = tmp_path / f"case_{idx}.out"
        stderr_path = tmp_path / f"case_{idx}.err"

        try:
            with stdout_path.open("wb") as out_f, stderr_path.open("wb") as err_f:
                proc = subprocess.run(
                    run_cmd,
                    cwd=tmpdir,
                    input=tc_input.encode("utf-8"),
                    stdout=out_f,
                    stderr=err_f,
                    timeout=RUN_TIMEOUT_SEC,
                    preexec_fn=limiter,
                )
        except FileNotFoundError:
            return _compile_error_response(
                f"Required execution tool '{run_cmd[0]}' is not installed on the server.",
                total_count,
            )
        except subprocess.TimeoutExpired:
            actual_partial = _read_truncated_file(stdout_path, MAX_CASE_OUTPUT_CHARS)
            stderr_partial = _read_truncated_file(stderr_path, MAX_CASE_OUTPUT_CHARS)
            results.append(
                {
                    "case": idx,
                    "status": "TIMEOUT",
                    "input": tc_input,
                    "expected": tc_expected,
                    "actual": actual_partial,
                    "stderr": stderr_partial,
                    "error": "Time limit exceeded (2s)",
                }
            )
            break

        actual_stdout = _read_truncated_file(stdout_path, MAX_CASE_OUTPUT_CHARS)
        actual_stderr = _read_truncated_file(stderr_path, MAX_CASE_OUTPUT_CHARS)

        # Treat kernel CPU limit termination (SIGXCPU) identically to TIMEOUT
        if proc.returncode in (-signal.SIGXCPU, 128 + signal.SIGXCPU):
            results.append(
                {
                    "case": idx,
                    "status": "TIMEOUT",
                    "input": tc_input,
                    "expected": tc_expected,
                    "actual": actual_stdout,
                    "stderr": actual_stderr,
                    "error": "Time limit exceeded (2s)",
                }
            )
            break
        elif proc.returncode != 0:
            results.append(
                {
                    "case": idx,
                    "status": "RUNTIME_ERROR",
                    "input": tc_input,
                    "expected": tc_expected,
                    "actual": actual_stdout,
                    "stderr": actual_stderr,
                    "error": _format_runtime_error(proc.returncode, actual_stderr),
                }
            )
        else:
            is_pass = _normalize_output(actual_stdout) == _normalize_output(tc_expected)
            if is_pass:
                passed_count += 1
            results.append(
                {
                    "case": idx,
                    "status": "PASS" if is_pass else "FAIL",
                    "input": tc_input,
                    "expected": tc_expected,
                    "actual": actual_stdout,
                    "stderr": actual_stderr,
                    "error": None,
                }
            )

    overall_status = "passed" if passed_count == total_count else "failed"
    return {
        "status": overall_status,
        "compiler_output": compiler_warnings,
        "results": results,
        "passed_count": passed_count,
        "total_count": total_count,
    }


def _run_c(challenge: dict[str, Any], code: str) -> dict[str, Any]:
    test_cases = challenge.get("test_cases", [])
    total_count = len(test_cases)

    with tempfile.TemporaryDirectory(prefix="leetcp_c_") as tmpdir:
        tmp_path = Path(tmpdir)
        (tmp_path / "solution.c").write_text(code, encoding="utf-8")

        try:
            compile_proc = subprocess.run(
                ["gcc", "-O0", "-Wall", "-Wextra", "-Werror", "solution.c", "-o", "solution"],
                cwd=tmpdir,
                capture_output=True,
                text=True,
                timeout=COMPILE_TIMEOUT_SEC,
            )
        except FileNotFoundError:
            return _compile_error_response(
                "Required compiler 'gcc' is not installed on the server.",
                total_count,
            )
        except subprocess.TimeoutExpired:
            return _compile_error_response("Compilation timed out (5s).", total_count)

        compiler_stderr = compile_proc.stderr or ""
        if compile_proc.returncode != 0:
            error_output = (
                compiler_stderr if compiler_stderr.strip() else (compile_proc.stdout or "")
            )
            return _compile_error_response(error_output, total_count)

        compiler_warnings = _truncate(compiler_stderr, MAX_COMPILER_OUTPUT_CHARS)
        return _execute_test_cases(
            run_cmd=["./solution"],
            tmpdir=tmpdir,
            test_cases=test_cases,
            compiler_warnings=compiler_warnings,
            memory_limit_bytes=MEMORY_LIMIT_BYTES,
        )


def _run_asm_x86_64(challenge: dict[str, Any], code: str) -> dict[str, Any]:
    test_cases = challenge.get("test_cases", [])
    total_count = len(test_cases)

    arch = platform.machine().lower()
    is_arm64 = arch in ("aarch64", "arm64")
    is_x86_64 = arch in ("x86_64", "amd64")

    if not (is_arm64 or is_x86_64):
        return {
            "status": "unsupported",
            "compiler_output": f"Unsupported host architecture for asm_x86_64: {arch}",
            "results": [],
            "passed_count": 0,
            "total_count": total_count,
        }

    driver_c = challenge.get("driver_c")
    if not driver_c:
        return _compile_error_response(
            "Challenge configuration error: missing driver_c.", total_count
        )

    with tempfile.TemporaryDirectory(prefix="leetcp_asm_") as tmpdir:
        tmp_path = Path(tmpdir)
        (tmp_path / "solution.asm").write_text(code, encoding="utf-8")
        (tmp_path / "driver.c").write_text(driver_c, encoding="utf-8")

        # Step A: Assemble with NASM
        try:
            nasm_proc = subprocess.run(
                ["nasm", "-f", "elf64", "solution.asm", "-o", "solution.o"],
                cwd=tmpdir,
                capture_output=True,
                text=True,
                timeout=COMPILE_TIMEOUT_SEC,
            )
        except FileNotFoundError:
            return _compile_error_response(
                "Required assembler 'nasm' is not installed on the server.",
                total_count,
            )
        except subprocess.TimeoutExpired:
            return _compile_error_response("Assembly timed out (5s).", total_count)

        nasm_stderr = nasm_proc.stderr or ""
        if nasm_proc.returncode != 0:
            error_output = nasm_stderr if nasm_stderr.strip() else (nasm_proc.stdout or "")
            return _compile_error_response(error_output, total_count)

        # Step B: Link statically with C driver
        linker = "x86_64-linux-gnu-gcc" if is_arm64 else "gcc"
        link_cmd = [
            linker,
            "-O0",
            "-Wall",
            "-Wextra",
            "-Werror",
            "-static",
            "-z",
            "noexecstack",
            "driver.c",
            "solution.o",
            "-o",
            "solution",
        ]
        try:
            link_proc = subprocess.run(
                link_cmd,
                cwd=tmpdir,
                capture_output=True,
                text=True,
                timeout=COMPILE_TIMEOUT_SEC,
            )
        except FileNotFoundError:
            return _compile_error_response(
                f"Required linker/compiler '{linker}' is not installed on the server.",
                total_count,
            )
        except subprocess.TimeoutExpired:
            return _compile_error_response("Linking timed out (5s).", total_count)

        link_stderr = link_proc.stderr or ""
        if link_proc.returncode != 0:
            error_output = link_stderr if link_stderr.strip() else (link_proc.stdout or "")
            return _compile_error_response(error_output, total_count)

        warnings_parts = [part.strip() for part in (nasm_stderr, link_stderr) if part.strip()]
        compiler_warnings = _truncate("\n".join(warnings_parts), MAX_COMPILER_OUTPUT_CHARS)

        # Step C: Execute test cases
        if is_arm64:
            qemu_bin = (
                shutil.which("qemu-x86_64-static")
                or shutil.which("qemu-x86_64")
                or "qemu-x86_64-static"
            )
            run_cmd = [qemu_bin, "./solution"]
            mem_limit = None  # QEMU reserves large virtual address space on startup
        else:
            run_cmd = ["./solution"]
            mem_limit = MEMORY_LIMIT_BYTES

        return _execute_test_cases(
            run_cmd=run_cmd,
            tmpdir=tmpdir,
            test_cases=test_cases,
            compiler_warnings=compiler_warnings,
            memory_limit_bytes=mem_limit,
        )


def _run_python(challenge: dict[str, Any], code: str) -> dict[str, Any]:
    test_cases = challenge.get("test_cases", [])
    total_count = len(test_cases)

    with tempfile.TemporaryDirectory(prefix="leetcp_py_") as tmpdir:
        tmp_path = Path(tmpdir)
        (tmp_path / "solution.py").write_text(code, encoding="utf-8")

        # Syntax check first so syntax errors show once cleanly
        try:
            syntax_proc = subprocess.run(
                ["python3", "-m", "py_compile", "solution.py"],
                cwd=tmpdir,
                capture_output=True,
                text=True,
                timeout=PYTHON_SYNTAX_TIMEOUT_SEC,
            )
        except FileNotFoundError:
            return _compile_error_response(
                "Required interpreter 'python3' is not installed on the server.",
                total_count,
            )
        except subprocess.TimeoutExpired:
            return _compile_error_response(
                "Python syntax check timed out (3s).", total_count
            )

        syntax_stderr = syntax_proc.stderr or ""
        if syntax_proc.returncode != 0:
            error_output = (
                syntax_stderr if syntax_stderr.strip() else (syntax_proc.stdout or "")
            )
            return _compile_error_response(error_output, total_count)

        compiler_warnings = _truncate(syntax_stderr, MAX_COMPILER_OUTPUT_CHARS)
        return _execute_test_cases(
            run_cmd=["python3", "-I", "solution.py"],
            tmpdir=tmpdir,
            test_cases=test_cases,
            compiler_warnings=compiler_warnings,
            memory_limit_bytes=PYTHON_MEMORY_LIMIT_BYTES,
        )


def run_challenge(challenge: dict[str, Any], code: str) -> dict[str, Any]:
    lang = str(challenge.get("language", "")).strip().lower()
    if lang == "c":
        return _run_c(challenge, code)
    if lang == "asm_x86_64":
        return _run_asm_x86_64(challenge, code)
    if lang == "python":
        return _run_python(challenge, code)

    test_cases = challenge.get("test_cases", [])
    return {
        "status": "unsupported",
        "compiler_output": "Runner for this language is not enabled yet.",
        "results": [],
        "passed_count": 0,
        "total_count": len(test_cases),
    }
