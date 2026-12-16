import json
import sys
from collections import Counter
from pathlib import Path

from runner import run_challenge

BASE_DIR = Path(__file__).resolve().parent
CHALLENGES_DIR = BASE_DIR / "challenges"
DIFFICULTY_ORDER = {"easy": 0, "medium": 1, "hard": 2}
EXPECTED_COUNTS = {"c": 5, "python": 5, "asm_x86_64": 3}


def main() -> int:
    json_files = sorted(CHALLENGES_DIR.glob("*.json"))
    challenges = []
    for path in json_files:
        with path.open("r", encoding="utf-8") as f:
            challenges.append(json.load(f))

    challenges.sort(
        key=lambda c: (
            str(c.get("language", "")).lower(),
            DIFFICULTY_ORDER.get(str(c.get("difficulty", "")).lower(), 99),
            str(c.get("id", "")),
        )
    )

    # Assert exact challenge counts
    lang_counts = Counter(str(c.get("language", "")).lower() for c in challenges)
    assert len(challenges) == 13, (
        f"Expected 13 challenge files, found {len(challenges)}"
    )
    for lang, expected_n in EXPECTED_COUNTS.items():
        actual_n = lang_counts.get(lang, 0)
        assert actual_n == expected_n, (
            f"Expected {expected_n} '{lang}' challenges, found {actual_n}"
        )

    header = (
        f"{'ID':<14} {'LANG':<12} {'DIFF':<8} "
        f"{'BROKEN':<22} {'SOLUTION':<22} {'CHECK'}"
    )
    sep = "-" * len(header)
    print(header)
    print(sep)

    all_ok = True
    failures: list[str] = []

    for ch in challenges:
        cid = ch["id"]
        lang = ch["language"]
        diff = ch["difficulty"]

        broken_res = run_challenge(ch, ch["broken_code"])
        solution_res = run_challenge(ch, ch["solution_code"])

        broken_ok = broken_res["status"] != "passed"
        solution_ok = (
            solution_res["status"] == "passed"
            and solution_res["passed_count"] == solution_res["total_count"]
        )
        row_ok = broken_ok and solution_ok

        broken_str = (
            f"{broken_res['status']} "
            f"({broken_res['passed_count']}/{broken_res['total_count']})"
        )
        solution_str = (
            f"{solution_res['status']} "
            f"({solution_res['passed_count']}/{solution_res['total_count']})"
        )
        verdict = "PASS" if row_ok else "FAIL"

        print(
            f"{cid:<14} {lang:<12} {diff:<8} "
            f"{broken_str:<22} {solution_str:<22} {verdict}"
        )

        if not row_ok:
            all_ok = False
            if not broken_ok:
                failures.append(f"[{cid}] broken_code unexpectedly passed!")
            if not solution_ok:
                failures.append(
                    f"[{cid}] solution_code failed: status={solution_res['status']}, "
                    f"passed={solution_res['passed_count']}/{solution_res['total_count']}, "
                    f"compiler_output={solution_res.get('compiler_output')!r}, "
                    f"results={solution_res.get('results')!r}"
                )

    print(sep)
    summary_counts = ", ".join(f"{k}={lang_counts[k]}" for k in sorted(EXPECTED_COUNTS))
    if all_ok:
        print(f"ALL 13/13 CHALLENGES VERIFIED ({summary_counts})")
        return 0

    print("VERIFICATION FAILED:")
    for msg in failures:
        print(f"  - {msg}")
    return 1


if __name__ == "__main__":
    sys.exit(main())
