import argparse
import json
import os
import re
import sys


def load_json(path: str) -> dict:
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


def validate_content(course_dir: str, strict_planned: bool = False) -> tuple[list[str], list[str]]:
    plan_path = os.path.join(course_dir, "course_plan.json")
    if not os.path.exists(plan_path):
        raise FileNotFoundError(f"course_plan.json not found in {course_dir}")

    plan = load_json(plan_path)
    errors: list[str] = []
    warnings: list[str] = []
    checked = 0

    for u in plan.get("units", []):
        uid = u["unit_id"]
        status = u.get("status")
        utype = u.get("type")
        params = u.get("params", {})

        if status in ("planned", "in_progress"):
            msg = f"{uid} ({utype}): still status='{status}'"
            if strict_planned:
                errors.append(msg)
            else:
                warnings.append(msg)
            continue
        if status == "skipped":
            continue

        fpath = os.path.join(course_dir, u["output_path"])
        if not os.path.exists(fpath):
            errors.append(f"{uid}: output file missing -> {fpath}")
            continue

        with open(fpath, "r", encoding="utf-8") as f:
            txt = f.read()

        if len(txt.strip()) < 100:
            errors.append(f"{uid}: output file unexpectedly short ({len(txt.strip())} chars)")
            continue

        checked += 1
        file_dir = os.path.dirname(fpath)

        # 1. Check local image links resolve on disk + attribution check
        img_matches = re.findall(r"!\[[^\]]*\]\(([^)]+)\)", txt)
        for img_ref in img_matches:
            if img_ref.startswith(("http://", "https://", "data:")):
                continue
            img_abs = os.path.normpath(os.path.join(file_dir, img_ref))
            if not os.path.exists(img_abs):
                errors.append(f"{uid}: broken local image link '{img_ref}' -> expected at {img_abs}")
        if img_matches and not re.search(r"sumber\s*gambar|ilustrasi\s+internal|https?://", txt, re.IGNORECASE):
            warnings.append(f"{uid}: contains image(s) without source link or 'Ilustrasi internal' caption")

        # 2. Check Referensi & citation URLs
        if params.get("include_references", True):
            if "## Referensi" not in txt:
                errors.append(f"{uid}: missing '## Referensi' section")
            else:
                for sc in u.get("source_citations", []):
                    url = sc.get("url", "")
                    if url and url not in txt:
                        errors.append(f"{uid}: missing citation URL '{url}' in Referensi")

        # 3. Check mixed simple inline LaTeX like $CO_2$ that breaks plain Markdown viewers
        if re.search(r"\$(?:CO_2|H_2O|O_2|N_2)\$", txt):
            warnings.append(
                f"{uid}: found LaTeX chemical formula ($CO_2$/$H_2O$); consider standardizing to Unicode (CO₂/H₂O)"
            )

        # 4. Type-specific checks
        if utype == "TIPE_TEXT":
            if params.get("include_table") and ("| :---" not in txt and "| ---" not in txt):
                errors.append(f"{uid}: params.include_table=true but no Markdown table found")
            if params.get("include_summary") and "## Rangkuman" not in txt:
                errors.append(f"{uid}: params.include_summary=true but missing '## Rangkuman'")

        elif utype == "TIPE_SOAL":
            ex_cnt = len(re.findall(r"^### Contoh Soal \d+", txt, re.M))
            q_cnt = len(re.findall(r"^### \d+\.", txt, re.M))
            ans_cnt = len(re.findall(r"^\d+\.\s+\*\*(?:Jawaban|Contoh Jawaban)", txt, re.M))

            want_ex = params.get("example_count")
            want_q = params.get("exercise_count")
            if want_ex is not None and ex_cnt != want_ex:
                errors.append(f"{uid}: example_count={ex_cnt}, expected {want_ex}")
            if want_q is not None and q_cnt != want_q:
                errors.append(f"{uid}: exercise_count={q_cnt}, expected {want_q}")
            if params.get("include_solutions", True):
                if "## Bagian C:" not in txt:
                    errors.append(f"{uid}: missing '## Bagian C:' solutions section")
                elif want_q is not None and ans_cnt != want_q:
                    errors.append(f"{uid}: solution items={ans_cnt}, expected {want_q}")

        elif utype == "TIPE_VIDEO":
            beats = len(re.findall(r"^\|\s*\*\*\d+\.", txt, re.M))
            if beats < 2:
                errors.append(f"{uid}: storyboard table has only {beats} beat(s)")

    print(f"Checked {checked} done unit(s) in {course_dir}.")
    for w in warnings:
        print(f"WARNING: {w}")
    for e in errors:
        print(f"ERROR: {e}", file=sys.stderr)
    return errors, warnings


def main() -> int:
    parser = argparse.ArgumentParser(description="Validate generated course content against course_plan.json.")
    parser.add_argument("--course-dir", required=True, help="Course directory containing course_plan.json")
    parser.add_argument("--strict", action="store_true", help="Fail if any unit is still planned/in_progress")
    args = parser.parse_args()

    try:
        errors, _ = validate_content(args.course_dir, strict_planned=args.strict)
        if errors:
            print(f"Content validation FAILED with {len(errors)} error(s).", file=sys.stderr)
            return 1
        print("Content validation OK.")
        return 0
    except Exception as e:
        print(f"Validation FAILED: {e}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
