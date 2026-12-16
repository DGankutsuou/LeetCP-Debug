import resource
import signal
import subprocess
import tempfile
from pathlib import Path
from typing import Any

COMPILE_TIMEOUT_SEC = 5.0
RUN_TIMEOUT_SEC = 2.0

CPU_SOFT_LIMIT_SEC = 2
CPU_HARD_LIMIT_SEC = 3
MEMORY_LIMIT_BYTES = 256 * 1024 * 1024  # 256 MB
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


def _apply_resource_limits() -> None:
    resource.setrlimit(
        resource.RLIMIT_CPU, (CPU_SOFT_LIMIT_SEC, CPU_HARD_LIMIT_SEC)
    )
    resource.setrlimit(resource.RLIMIT_AS, (MEMORY_LIMIT_BYTES, MEMORY_LIMIT_BYTES))
    resource.setrlimit(
        resource.RLIMIT_FSIZE, (FILE_SIZE_LIMIT_BYTES, FILE_SIZE_LIMIT_BYTES)
    )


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


def run_challenge(challenge: dict[str, Any], code: str) -> dict[str, Any]:
    test_cases = challenge.get("test_cases", [])
    total_count = len(test_cases)

    if str(challenge.get("language", "")).strip().lower() != "c":
        return {
            "status": "unsupported",
            "compiler_output": "Runner for this language is not enabled yet.",
            "results": [],
            "passed_count": 0,
            "total_count": total_count,
        }

    with tempfile.TemporaryDirectory(prefix="leetcp_c_") as tmpdir:
        tmp_path = Path(tmpdir)
        source_path = tmp_path / "solution.c"
        source_path.write_text(code, encoding="utf-8")

        # Compile C source
        try:
            compile_proc = subprocess.run(
                ["gcc", "-O0", "-Wall", "solution.c", "-o", "solution"],
                cwd=tmpdir,
                capture_output=True,
                text=True,
                timeout=COMPILE_TIMEOUT_SEC,
            )
        except subprocess.TimeoutExpired:
            return {
                "status": "compile_error",
                "compiler_output": "Compilation timed out (5s).",
                "results": [],
                "passed_count": 0,
                "total_count": total_count,
            }

        compiler_stderr = compile_proc.stderr or ""
        if compile_proc.returncode != 0:
            error_output = compiler_stderr if compiler_stderr.strip() else (compile_proc.stdout or "")
            return {
                "status": "compile_error",
                "compiler_output": _truncate(error_output, MAX_COMPILER_OUTPUT_CHARS),
                "results": [],
                "passed_count": 0,
                "total_count": total_count,
            }

        compiler_warnings = _truncate(compiler_stderr, MAX_COMPILER_OUTPUT_CHARS)

        # Execute once per test case
        results: list[dict[str, Any]] = []
        passed_count = 0

        for idx, tc in enumerate(test_cases, start=1):
            tc_input = str(tc.get("input", ""))
            tc_expected = str(tc.get("expected", ""))

            stdout_path = tmp_path / f"case_{idx}.out"
            stderr_path = tmp_path / f"case_{idx}.err"

            try:
                with stdout_path.open("wb") as out_f, stderr_path.open("wb") as err_f:
                    proc = subprocess.run(
                        ["./solution"],
                        cwd=tmpdir,
                        input=tc_input.encode("utf-8"),
                        stdout=out_f,
                        stderr=err_f,
                        timeout=RUN_TIMEOUT_SEC,
                        preexec_fn=_apply_resource_limits,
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
