#!/usr/bin/env python3
"""Compile DB-ready pool/q*.md question files into a human-friendly TIPE_SOAL Markdown module.

Keeps `<questions_dir>/pool/q*.md` untouched as the single source of truth for
structured auto-grading question banks, while rendering a clean,
non-spoiler study module at `<course_dir>/<unit.output_path>`.
"""

import argparse
import ast
import glob
import json
import math
import operator
import os
import re
import sys

TYPE_DISPLAY = {
    "multiple_choice": "Pilihan Ganda",
    "multiple_select": "Pilihan Ganda Kompleks (Pilih Lebih dari Satu)",
    "statement_reasoning": "Benar / Salah (Pernyataan & Alasan)",
}

DIFFICULTY_DISPLAY = {
    "easy": "Mudah",
    "medium": "Sedang",
    "hard": "HOTS / Sulit",
}

_BIN_OPS = {
    ast.Add: operator.add,
    ast.Sub: operator.sub,
    ast.Mult: operator.mul,
    ast.Div: operator.truediv,
    ast.FloorDiv: operator.floordiv,
    ast.Mod: operator.mod,
    ast.Pow: operator.pow,
}

_UNARY_OPS = {
    ast.UAdd: operator.pos,
    ast.USub: operator.neg,
}

_SAFE_FUNCS = {
    "sqrt": math.sqrt,
    "abs": abs,
    "log": math.log,
    "log10": math.log10,
    "exp": math.exp,
    "pow": pow,
    "min": min,
    "max": max,
    "gcd": math.gcd,
    "sin": math.sin,
    "cos": math.cos,
    "tan": math.tan,
    "round": round,
    "floor": math.floor,
    "ceil": math.ceil,
}

_SAFE_CONSTS = {
    "pi": math.pi,
    "e": math.e,
}


def safe_eval_math(expr: str, env: dict) -> float | int | str:
    """Safely evaluate basic MathJS arithmetic expressions without Python eval()."""
    cleaned = expr.strip().replace("^", "**")
    try:
        tree = ast.parse(cleaned, mode="eval")
    except SyntaxError:
        return expr

    def _eval(node: ast.AST):
        if isinstance(node, ast.Expression):
            return _eval(node.body)
        if isinstance(node, ast.Constant) and isinstance(node.value, (int, float)):
            return node.value
        if isinstance(node, ast.Name):
            if node.id in env and isinstance(env[node.id], (int, float)):
                return env[node.id]
            if node.id in _SAFE_CONSTS:
                return _SAFE_CONSTS[node.id]
            raise ValueError(f"Unknown symbol: {node.id}")
        if isinstance(node, ast.UnaryOp) and type(node.op) in _UNARY_OPS:
            return _UNARY_OPS[type(node.op)](_eval(node.operand))
        if isinstance(node, ast.BinOp) and type(node.op) in _BIN_OPS:
            return _BIN_OPS[type(node.op)](_eval(node.left), _eval(node.right))
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id in _SAFE_FUNCS:
            args = [_eval(a) for a in node.args]
            if node.func.id == "gcd":
                int_args: list[int] = []
                for a in args:
                    if abs(a - round(a)) > 1e-9:
                        raise ValueError("gcd requires integer arguments")
                    int_args.append(int(round(a)))
                return _SAFE_FUNCS["gcd"](*int_args)
            return _SAFE_FUNCS[node.func.id](*args)
        raise ValueError(f"Unsupported AST node: {type(node).__name__}")

    try:
        val = _eval(tree)
        if isinstance(val, float):
            if abs(val - round(val)) < 1e-9:
                return int(round(val))
            return round(val, 4)
        return val
    except Exception:
        return expr


def _parse_scalar(raw: str):
    val = raw.strip()
    if not val or val in ("null", "~"):
        return None
    if val == "true":
        return True
    if val == "false":
        return False
    if (val.startswith('"') and val.endswith('"')) or (val.startswith("'") and val.endswith("'")):
        return val[1:-1]
    if re.fullmatch(r"-?\d+", val):
        return int(val)
    if re.fullmatch(r"-?\d+\.\d+", val):
        return float(val)
    return val


def _parse_inline_obj(raw: str) -> dict:
    inner = raw.strip()[1:-1].strip()
    out: dict = {}
    if not inner:
        return out
    # Split commas outside quotes
    parts = re.findall(r'(?:[^,"]|"(?:\\.|[^"])*"|\'(?:\\.|[^\'])*\')+', inner)
    for part in parts:
        if ":" not in part:
            continue
        k, v = part.split(":", 1)
        out[k.strip().strip('"').strip("'")] = _parse_scalar(v)
    return out


def _parse_inline_list(raw: str) -> list:
    inner = raw.strip()[1:-1].strip()
    if not inner:
        return []
    parts = re.findall(r'(?:[^,"]|"(?:\\.|[^"])*"|\'(?:\\.|[^\'])*\')+', inner)
    return [_parse_scalar(p) for p in parts if p.strip()]


def _parse_variable_formulas_block(block: list[str]) -> dict:
    """Parse variableFormulas YAML block supporting both inline and multi-line dicts."""
    vf: dict = {"variables": [], "solutions": {}}
    section = None
    current_var: dict | None = None

    for raw_line in block:
        stripped = raw_line.strip()
        if not stripped or stripped.startswith("#"):
            continue
        if stripped.startswith("variables:"):
            section = "variables"
            current_var = None
            continue
        if stripped.startswith("solutions:"):
            if current_var is not None:
                vf["variables"].append(current_var)
                current_var = None
            section = "solutions"
            continue

        if section == "variables":
            if stripped.startswith("- {") and stripped.endswith("}"):
                if current_var is not None:
                    vf["variables"].append(current_var)
                    current_var = None
                vf["variables"].append(_parse_inline_obj(stripped[2:]))
            elif stripped.startswith("- "):
                if current_var is not None:
                    vf["variables"].append(current_var)
                current_var = {}
                rest = stripped[2:].strip()
                if ":" in rest:
                    sk, sv = rest.split(":", 1)
                    current_var[sk.strip().strip('"').strip("'")] = _parse_scalar(sv)
            elif stripped == "-":
                if current_var is not None:
                    vf["variables"].append(current_var)
                current_var = {}
            elif ":" in stripped and current_var is not None:
                sk, sv = stripped.split(":", 1)
                current_var[sk.strip().strip('"').strip("'")] = _parse_scalar(sv)
        elif section == "solutions" and ":" in stripped:
            sk, sv = stripped.split(":", 1)
            vf["solutions"][sk.strip().strip('"').strip("'")] = _parse_scalar(sv)

    if current_var is not None:
        vf["variables"].append(current_var)
    return vf


def parse_frontmatter(raw_md: str) -> tuple[dict, str]:
    """Parse YAML frontmatter + Markdown body (uses PyYAML if available, else stdlib fallback)."""
    m = re.match(r"^---\s*\n(.*?)\n---\s*\n(.*)$", raw_md, re.S)
    if not m:
        return {}, raw_md

    yaml_text, body = m.group(1), m.group(2)
    try:
        import yaml  # type: ignore

        meta = yaml.safe_load(yaml_text) or {}
        if isinstance(meta, dict):
            return meta, body
    except Exception:
        pass

    meta: dict = {}
    lines = yaml_text.splitlines()
    i = 0
    while i < len(lines):
        line = lines[i]
        stripped = line.strip()
        if not stripped or stripped.startswith("#"):
            i += 1
            continue
        if ":" in line and not line.startswith(" "):
            k, rest = line.split(":", 1)
            key = k.strip()
            val = rest.strip()
            if val:
                if val.startswith("[") and val.endswith("]"):
                    meta[key] = _parse_inline_list(val)
                else:
                    meta[key] = _parse_scalar(val)
                i += 1
            else:
                block: list[str] = []
                i += 1
                while i < len(lines) and (lines[i].startswith(" ") or not lines[i].strip()):
                    if lines[i].strip():
                        block.append(lines[i])
                    i += 1
                if key == "tags":
                    meta[key] = [_parse_scalar(b.strip()[2:]) for b in block if b.strip().startswith("- ")]
                elif key == "variableFormulas":
                    meta[key] = _parse_variable_formulas_block(block)
                else:
                    meta[key] = "\n".join(block)
        else:
            i += 1
    return meta, body


def split_sections(body: str) -> dict[str, str]:
    sections: dict[str, str] = {}
    current = None
    buf: list[str] = []
    for line in body.splitlines():
        hm = re.match(r"^##\s+(.+?)\s*$", line)
        if hm:
            if current is not None:
                sections[current] = "\n".join(buf).strip()
            current = hm.group(1).strip()
            buf = []
        else:
            if current is not None:
                buf.append(line)
    if current is not None:
        sections[current] = "\n".join(buf).strip()
    return sections


def build_sample_env(meta: dict) -> tuple[dict, int]:
    vf = meta.get("variableFormulas")
    if not isinstance(vf, dict):
        return {}, 0
    var_sets = vf.get("variables") or []
    if not var_sets or not isinstance(var_sets[0], dict):
        return {}, 0
    env = dict(var_sets[0])
    sols = vf.get("solutions") or {}
    if isinstance(sols, dict):
        for sk, expr in sols.items():
            if isinstance(expr, str):
                env[sk] = safe_eval_math(expr, env)
            else:
                env[sk] = expr
    return env, len(var_sets)


def _format_thousands_dot(num_str: str) -> str:
    """Format an unsigned integer string with Indonesian dot thousands separators."""
    return f"{int(num_str):,}".replace(",", ".")


def format_currency_rp(text: str) -> str:
    """Format Rp / \\text{Rp} followed by >=4 bare digits with dot thousands separators."""
    def _rep(m: re.Match) -> str:
        prefix, sign, digits = m.group(1), m.group(2), m.group(3)
        formatted = _format_thousands_dot(digits)
        return f"{sign}{prefix}{formatted}" if sign else f"{prefix}{formatted}"

    return re.sub(
        r"(\\text\{Rp\}|\bRp)\s*(-?)(?<!\.)(\d{4,})(?!\.\d)\b",
        _rep,
        text,
    )


def render_placeholders(text: str, env: dict) -> str:
    if not env:
        return format_currency_rp(text)

    def _sub(m: re.Match) -> str:
        name = m.group(1).strip()
        if name in env:
            return str(env[name])
        return m.group(0)

    # Collapse LaTeX extra braces _{{{x}}} -> _{3} cleanly when replaced
    rendered = re.sub(r"\{\{\{([a-zA-Z0-9_]+)\}\}\}", lambda m: "{" + _sub(m) + "}", text)
    rendered = re.sub(r"\{\{([a-zA-Z0-9_]+)\}\}", _sub, rendered)
    return format_currency_rp(rendered)


def rewrite_image_paths(text: str, pool_dir: str, out_dir: str) -> str:
    """Adjust relative Markdown image links from pool_dir perspective to out_dir perspective."""
    def _rep(m: re.Match) -> str:
        alt, ref = m.group(1), m.group(2).strip()
        if ref.startswith(("http://", "https://", "data:", "/")):
            return m.group(0)
        abs_img = os.path.normpath(os.path.join(pool_dir, ref))
        rel_img = os.path.relpath(abs_img, out_dir).replace(os.sep, "/")
        return f"![{alt}]({rel_img})"

    out = re.sub(r"!\[([^\]]*)\]\(([^)]+)\)", _rep, text)
    # Ensure a blank line follows standalone image lines before caption/prose so Markdown doesn't render caption beside the image
    return re.sub(r"^(!\[[^\]]*\]\([^)]+\))\n(?=[^\n])", r"\1\n\n", out, flags=re.M)


def parse_options(opt_text: str) -> list[tuple[bool, str]]:
    opts: list[tuple[bool, str]] = []
    for line in opt_text.splitlines():
        m = re.match(r"^\s*-\s+\[([xX ])\]\s+(.+)$", line)
        if m:
            is_correct = m.group(1).lower() == "x"
            opts.append((is_correct, m.group(2).strip()))
    return opts


def compile_unit(
    course_dir: str,
    unit_id: str,
    examples_override: str | None = None,
    split_solutions: bool = False,
) -> str:
    plan_path = os.path.join(course_dir, "course_plan.json")
    if not os.path.exists(plan_path):
        raise FileNotFoundError(f"course_plan.json not found in {course_dir}")

    with open(plan_path, "r", encoding="utf-8") as f:
        plan = json.load(f)

    unit = next((u for u in plan.get("units", []) if u.get("unit_id") == unit_id), None)
    if not unit:
        raise ValueError(f"unit_id '{unit_id}' not found in course_plan.json")
    if unit.get("type") != "TIPE_SOAL":
        raise ValueError(f"unit_id '{unit_id}' is '{unit.get('type')}', expected TIPE_SOAL")

    qdir_rel = unit.get("questions_dir")
    if not qdir_rel:
        raise ValueError(f"unit_id '{unit_id}' missing 'questions_dir'")

    qdir_abs = os.path.join(course_dir, qdir_rel)
    pool_dir = os.path.join(qdir_abs, "pool")
    q_files = sorted(glob.glob(os.path.join(pool_dir, "q*.md")))
    if not q_files:
        raise FileNotFoundError(f"No pool/q*.md files found in {pool_dir}")

    out_abs = os.path.join(course_dir, unit["output_path"])
    out_dir = os.path.dirname(out_abs)
    os.makedirs(out_dir, exist_ok=True)

    params = unit.get("params", {})
    display_count = params.get("display_count", 5)

    examples_path = examples_override or os.path.join(qdir_abs, "examples.md")
    examples_body = ""
    if os.path.exists(examples_path):
        with open(examples_path, "r", encoding="utf-8") as f:
            examples_body = f.read().strip()

    lines: list[str] = [
        f"# {unit['title']}",
        "",
        f"- **Jenjang Target:** {plan.get('target_level', '-')}",
        f"- **Bank Soal:** {len(q_files)} soal unik dalam pool (sistem menampilkan **{min(display_count, len(q_files))} soal** per sesi secara acak)",
        (
            "- **Petunjuk:** Pelajari contoh soal (bila tersedia) pada Bagian A, kerjakan latihan pada Bagian B, lalu periksa kunci jawaban serta pembahasan langkah demi langkah pada Bagian C."
            if split_solutions
            else "- **Petunjuk:** Pelajari contoh soal (bila tersedia) pada Bagian A, lalu kerjakan setiap latihan pada Bagian B yang langsung diikuti kunci jawaban serta pembahasannya secara berurutan."
        ),
        "",
        "---",
        "",
    ]

    if examples_body:
        if not examples_body.lstrip().startswith("## Bagian A"):
            lines.append("## Bagian A: Contoh Soal dan Pembahasan")
            lines.append("")
        lines.append(rewrite_image_paths(examples_body, qdir_abs, out_dir))
        lines.extend(["", "---", ""])

    lines.extend([
        (
            f"## Bagian B: Latihan Soal Mandiri (Pool {len(q_files)} Soal)"
            if split_solutions
            else f"## Bagian B: Latihan Soal dan Pembahasan Berurutan (Pool {len(q_files)} Soal)"
        ),
        "",
    ])

    solutions_block: list[str] = []
    extra_img_refs: list[str] = []
    if examples_body:
        for m in re.finditer(r"(?:\*Sumber gambar:\s*([^\n*]+)\*|Sumber:\s*(\[[^\]]+\]\([^)]+\)|https?://[^\s)*]+))", examples_body):
            ref = (m.group(1) or m.group(2) or "").strip()
            if ref and ref not in extra_img_refs:
                extra_img_refs.append(ref)

    for idx, qpath in enumerate(q_files, 1):
        with open(qpath, "r", encoding="utf-8") as f:
            raw = f.read()
        meta, body = parse_frontmatter(raw)
        sections = split_sections(body)
        env, var_count = build_sample_env(meta)

        qtype = meta.get("type", "multiple_choice")
        diff = meta.get("difficulty", "medium")
        type_lbl = TYPE_DISPLAY.get(qtype, qtype)
        diff_lbl = DIFFICULTY_DISPLAY.get(diff, diff)

        soal_txt = rewrite_image_paths(render_placeholders(sections.get("Soal", ""), env), pool_dir, out_dir)
        alasan_txt = rewrite_image_paths(render_placeholders(sections.get("Alasan", ""), env), pool_dir, out_dir)
        opsi_raw = rewrite_image_paths(render_placeholders(sections.get("Opsi", ""), env), pool_dir, out_dir)
        options = parse_options(opsi_raw)

        if split_solutions:
            meta_note = f" *(Tingkat: {diff_lbl}" + (f", {var_count} variasi angka" if var_count else "") + ")*"
            lines.append(f"### {idx}. {type_lbl}{meta_note}")
        else:
            meta_parts = [f"Tipe: {type_lbl}", f"Tingkat: {diff_lbl}"]
            if var_count:
                meta_parts.append(f"{var_count} variasi angka")
            lines.append(f"### Soal {idx}")
            lines.append(f"*({' | '.join(meta_parts)})*")
        lines.append("")
        if qtype == "statement_reasoning":
            lines.append("**Pernyataan:**")
            lines.append(soal_txt)
            if alasan_txt:
                lines.append("")
                lines.append("**SEBAB**")
                lines.append("")
                lines.append(alasan_txt)
        else:
            lines.append(soal_txt)

        if options:
            lines.append("")
            letters = "ABCDEFGHIJKLMNOPQRSTUVWXYZ"
            for o_idx, (_, opt_txt) in enumerate(options):
                if qtype == "statement_reasoning":
                    lines.append(f"- {opt_txt}")
                else:
                    lines.append(f"- {letters[o_idx]}. {opt_txt}")
        lines.append("")

        # Build Solution entry (keeping original DB rules: no option letters in prose)
        correct_texts = [t for ok, t in options if ok]
        correct_str = "; ".join(correct_texts) if correct_texts else "(Lihat pembahasan)"

        sol_conceptual = rewrite_image_paths(
            render_placeholders(sections.get("Pembahasan: Cara Konseptual", ""), env), pool_dir, out_dir
        )
        sol_fast = rewrite_image_paths(
            render_placeholders(sections.get("Pembahasan: Trik Cepat", ""), env), pool_dir, out_dir
        )

        for label_sec, txt_sec in (
            ("Soal", soal_txt),
            ("Alasan", alasan_txt),
            ("Opsi", opsi_raw),
            ("Pembahasan: Cara Konseptual", sol_conceptual),
            ("Pembahasan: Trik Cepat", sol_fast),
        ):
            leftover = re.findall(r"\{\{[a-zA-Z0-9_]+\}\}", txt_sec)
            if leftover:
                print(
                    f"WARNING: {os.path.basename(qpath)} [{label_sec}] has unresolved placeholder(s): {leftover}",
                    file=sys.stderr,
                )

        if split_solutions:
            solutions_block.append(f"### Pembahasan Soal {idx}")
            solutions_block.append(f"- **Kunci Jawaban:** {correct_str}")
            if sol_conceptual:
                solutions_block.extend(["", "#### Cara Konseptual", "", sol_conceptual])
            if sol_fast:
                solutions_block.extend(["", "#### Trik Cepat", "", sol_fast])
            solutions_block.append("")
        else:
            if params.get("include_solutions", True):
                lines.extend(["#### Kunci Jawaban", "", f"- {correct_str}"])
                if sol_conceptual:
                    lines.extend(["", "#### Pembahasan: Cara Konseptual", "", sol_conceptual])
                if sol_fast:
                    lines.extend(["", "#### Pembahasan: Trik Cepat", "", sol_fast])
                lines.append("")
            if idx < len(q_files):
                lines.extend(["---", ""])

        for m in re.finditer(r"(?:\*Sumber gambar:\s*([^\n*]+)\*|Sumber:\s*(\[[^\]]+\]\([^)]+\)|https?://[^\s)*]+))", raw):
            ref = (m.group(1) or m.group(2) or "").strip()
            if ref and ref not in extra_img_refs:
                extra_img_refs.append(ref)

    if split_solutions:
        lines.extend(["---", "", "## Bagian C: Kunci Jawaban dan Pembahasan", ""])
        lines.extend(solutions_block)

    lines.extend(["---", "", "## Referensi", ""])
    seen_urls: set[str] = set()
    for sc in unit.get("source_citations", []):
        title = sc.get("title", "Sumber")
        url = sc.get("url", "")
        if url and url not in seen_urls:
            lines.append(f"- [{title}]({url})")
            seen_urls.add(url)
        elif not url:
            lines.append(f"- {title} (`{sc.get('file_path', '')}`)")
    for ref in extra_img_refs:
        if ref not in seen_urls:
            lines.append(f"- Sumber gambar: {ref}")

    with open(out_abs, "w", encoding="utf-8") as f:
        f.write("\n".join(lines).rstrip() + "\n")

    print(f"Compiled {len(q_files)} pool question(s) -> {out_abs}")
    return out_abs


def main() -> int:
    parser = argparse.ArgumentParser(description="Compile DB-ready pool/q*.md files into TIPE_SOAL Markdown.")
    parser.add_argument("--course-dir", required=True, help="Course directory containing course_plan.json")
    parser.add_argument("--unit-id", required=True, help="TIPE_SOAL unit_id to compile")
    parser.add_argument("--examples", default=None, help="Optional path to examples.md override")
    parser.add_argument(
        "--split-solutions",
        action="store_true",
        help="Use legacy layout separating all questions (Bagian B) from all solutions (Bagian C)",
    )
    args = parser.parse_args()

    try:
        compile_unit(
            args.course_dir,
            args.unit_id,
            examples_override=args.examples,
            split_solutions=args.split_solutions,
        )
        return 0
    except Exception as e:
        print(f"Compile FAILED: {e}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
