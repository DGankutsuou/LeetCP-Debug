import json
import sys
from collections import Counter
from pathlib import Path

from runner import run_challenge

BASE_DIR = Path(__file__).resolve().parent
CHALLENGES_DIR = BASE_DIR / "challenges"
DIFFICULTY_ORDER = {"easy": 0, "medium": 1, "hard": 2}
EXPECTED_LANGUAGES = ("asm_x86_64", "c", "python")
EXPECTED_DIFFICULTIES = ("easy", "medium", "hard")
EXPECTED_PER_BUCKET = 3
EXPECTED_TOTAL = len(EXPECTED_LANGUAGES) * len(EXPECTED_DIFFICULTIES) * EXPECTED_PER_BUCKET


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

    # Assert exact challenge matrix: 27 total (9 per language: 3 easy, 3 medium, 3 hard)
    assert len(challenges) == EXPECTED_TOTAL, (
        f"Expected {EXPECTED_TOTAL} challenge files, found {len(challenges)}"
    )
    bucket_counts = Counter(
        (str(c.get("language", "")).lower(), str(c.get("difficulty", "")).lower())
        for c in challenges
    )
    lang_counts = Counter(str(c.get("language", "")).lower() for c in challenges)

    for lang in EXPECTED_LANGUAGES:
        expected_lang_total = len(EXPECTED_DIFFICULTIES) * EXPECTED_PER_BUCKET
        assert lang_counts.get(lang, 0) == expected_lang_total, (
            f"Expected {expected_lang_total} '{lang}' challenges, found {lang_counts.get(lang, 0)}"
        )
        for diff in EXPECTED_DIFFICULTIES:
            actual_n = bucket_counts.get((lang, diff), 0)
            assert actual_n == EXPECTED_PER_BUCKET, (
                f"Expected {EXPECTED_PER_BUCKET} '{lang}/{diff}' challenges, found {actual_n}"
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
    summary_counts = ", ".join(
        f"{lang}={lang_counts[lang]} (3E/3M/3H)" for lang in EXPECTED_LANGUAGES
    )
    if all_ok:
        print(f"ALL {EXPECTED_TOTAL}/{EXPECTED_TOTAL} CHALLENGES VERIFIED ({summary_counts})")
        return 0

    print("VERIFICATION FAILED:")
    for msg in failures:
        print(f"  - {msg}")
    return 1


if __name__ == "__main__":
    sys.exit(main())
