#!/usr/bin/env python3
import argparse
import json
import os
import sys


def load_json(path: str) -> dict:
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


def save_json(path: str, data: dict) -> None:
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)


def sync_plan_markdown(course_dir: str, plan: dict) -> None:
    """Update status badges in course_plan.md or regenerate summary if needed."""
    md_path = os.path.join(course_dir, "course_plan.md")
    if not os.path.exists(md_path):
        return

    status_by_id = {u["unit_id"]: u["status"] for u in plan.get("units", [])}
    with open(md_path, "r", encoding="utf-8") as f:
        lines = f.readlines()

    new_lines = []
    for line in lines:
        if line.startswith("| `"):
            parts = line.split("|")
            if len(parts) >= 8:
                uid = parts[1].strip().strip("`")
                if uid in status_by_id:
                    parts[-2] = f" `{status_by_id[uid]}` "
                    line = "|".join(parts)
        new_lines.append(line)

    with open(md_path, "w", encoding="utf-8") as f:
        f.writelines(new_lines)


def cmd_list(course_dir: str, unit_type: str | None, status_filter: str | None) -> int:
    plan = load_json(os.path.join(course_dir, "course_plan.json"))
    units = plan.get("units", [])
    matched = [
        u
        for u in units
        if (not unit_type or u.get("type") == unit_type)
        and (not status_filter or u.get("status") == status_filter)
    ]
    for u in matched:
        print(f"{u['unit_id']} | {u['type']} | {u['status']} | {u['title']} -> {u['output_path']}")
    print(f"Total: {len(matched)} unit(s)")
    return 0


def cmd_get(course_dir: str, unit_id: str) -> int:
    plan = load_json(os.path.join(course_dir, "course_plan.json"))
    target = next((u for u in plan.get("units", []) if u.get("unit_id") == unit_id), None)
    if not target:
        print(f"Error: unit_id '{unit_id}' not found", file=sys.stderr)
        return 1

    payload = {
        "course_title": plan.get("course_title"),
        "topic": plan.get("topic"),
        "target_level": plan.get("target_level"),
        "grade_profile": plan.get("grade_profile"),
        "illustration_pct": plan.get("illustration_pct"),
        "scope_boundaries": plan.get("scope_boundaries", {}),
        "fact_corrections": plan.get("fact_corrections", []),
        "unit": target,
    }
    print(json.dumps(payload, indent=2, ensure_ascii=False))
    return 0


def cmd_mark(
    course_dir: str,
    unit_id: str,
    new_status: str,
    local_pct: int | None = None,
    web_pct: int | None = None,
    ai_pct: int | None = None,
) -> int:
    provenance: dict[str, int] | None = None
    if local_pct is not None or web_pct is not None or ai_pct is not None:
        l_val = 0 if local_pct is None else local_pct
        w_val = 0 if web_pct is None else web_pct
        a_val = 0 if ai_pct is None else ai_pct
        for name, val in (("--local-pct", l_val), ("--web-pct", w_val), ("--ai-pct", a_val)):
            if not (0 <= val <= 100):
                print(f"Error: {name} must be between 0 and 100 (got {val})", file=sys.stderr)
                return 1
        if l_val + w_val + a_val != 100:
            print(
                f"Error: provenance percentages must sum to 100 (got {l_val}+{w_val}+{a_val}={l_val + w_val + a_val})",
                file=sys.stderr,
            )
            return 1
        provenance = {"local_pct": l_val, "web_ref_pct": w_val, "ai_pct": a_val}

    plan_path = os.path.join(course_dir, "course_plan.json")
    plan = load_json(plan_path)
    found = False
    for u in plan.get("units", []):
        if u.get("unit_id") == unit_id:
            u["status"] = new_status
            if provenance is not None:
                u["provenance"] = provenance
            found = True
            break
    if not found:
        print(f"Error: unit_id '{unit_id}' not found", file=sys.stderr)
        return 1

    save_json(plan_path, plan)
    sync_plan_markdown(course_dir, plan)
    prov_msg = f" provenance={provenance}" if provenance is not None else ""
    print(f"Updated {unit_id} -> status='{new_status}'{prov_msg}")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description="Read a single unit from course_plan.json or update its status.")
    sub = parser.add_subparsers(dest="cmd", required=True)

    p_list = sub.add_parser("list", help="List units filtered by type/status")
    p_list.add_argument("--course-dir", required=True)
    p_list.add_argument("--type", default=None)
    p_list.add_argument("--status", default=None)

    p_get = sub.add_parser("get", help="Print course context + single unit JSON (token-saving)")
    p_get.add_argument("--course-dir", required=True)
    p_get.add_argument("--unit-id", required=True)

    p_mark = sub.add_parser("mark", help="Update unit status in course_plan.json and course_plan.md")
    p_mark.add_argument("--course-dir", required=True)
    p_mark.add_argument("--unit-id", required=True)
    p_mark.add_argument("--status", required=True, choices=["planned", "in_progress", "done", "skipped"])
    p_mark.add_argument("--local-pct", type=int, default=None, help="Share (%) of material from local sources")
    p_mark.add_argument("--web-pct", type=int, default=None, help="Share (%) of material from external web references")
    p_mark.add_argument("--ai-pct", type=int, default=None, help="Share (%) of material enriched/written by AI")

    args = parser.parse_args()
    if args.cmd == "list":
        return cmd_list(args.course_dir, args.type, args.status)
    if args.cmd == "get":
        return cmd_get(args.course_dir, args.unit_id)
    if args.cmd == "mark":
        return cmd_mark(
            args.course_dir,
            args.unit_id,
            args.status,
            local_pct=args.local_pct,
            web_pct=args.web_pct,
            ai_pct=args.ai_pct,
        )
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
