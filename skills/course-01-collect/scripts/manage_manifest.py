#!/usr/bin/env python3
"""Deterministic helper to manage <course_dir>/sources_manifest.json and sources_review.md.

Supports registering local sources, heuristic grade-level fit checking, generating
human-readable curation tables, approving/rejecting source IDs, and validating
manifest structure (including full-URL policy) without LLM tokens.
"""

import argparse
import json
import os
import re
import shutil
import sys
from urllib.parse import urlparse

VALID_TYPES = {"local", "web"}
VALID_STATUSES = {"pending_review", "approved", "rejected"}
VALID_SCOPE_CHECKS = {"pending", "in_scope", "partial", "out_of_scope_suspect"}
VALID_GRADE_FITS = {"pending", "exact_match", "too_basic", "too_advanced", "mixed_general"}
VALID_RECOMMENDATIONS = {"recommended", "optional", "skip"}
DEFAULT_ILLUSTRATION_PCT = {"SD": 75, "SMP": 50, "SMA": 35, "UNIV": 25, "UMUM": 25}
_GRADE_MAX_AVG_WORDS = {"SD": 24.0, "SMP": 28.0, "SMA": 34.0, "UNIV": 40.0}

_STOPWORDS_ID = {
    "yang", "dan", "atau", "dari", "pada", "untuk", "dengan", "adalah", "yaitu", "ialah",
    "sebagai", "dalam", "oleh", "jika", "bila", "maka", "agar", "karena", "sehingga",
    "dapat", "bisa", "akan", "telah", "sudah", "belum", "tidak", "bukan", "juga", "serta",
    "antara", "semua", "setiap", "beberapa", "suatu", "satu", "dua", "tiga", "empat",
    "lima", "ini", "itu", "tersebut", "berikut", "seperti", "misalnya", "contoh", "cara",
    "hasil", "nilai", "lebih", "kurang", "sama", "besar", "kecil", "lain", "lainnya",
    "kamu", "kalian", "kita", "mereka", "anda", "saya", "nya", "hal", "bagian", "tentang",
    "halaman", "bab", "sub", "source", "page", "div", "img", "src", "alt", "width",
    "table", "border", "http", "https", "www", "com", "html", "blog", "images", "jpg",
    "png", "gif", "webp", "article", "query", "tag", "url", "docs", "google",
}
_PROMO_BOILERPLATE_CUES = (
    "ruangbelajar",
    "download aplikasinya",
    "tunggu apalagi",
    "share dan juga menyukai",
    "baca juga",
    "tutorial lainnya",
    "cta ",
)
_REFRESHER_CUES = (
    "mengingat kembali",
    "kurikulum 2013",
    "kemendikbud",
    "2017",
    "sd/mi",
)

_BAND_RANK = {"SD": 1, "SMP": 2, "SMA": 3, "UNIV": 4}
_LOWER_ADVANCED_TERMS = (
    "\\int",
    "\\lim",
    "\\frac{d}{dx}",
    "integral",
    "turunan",
    "diferensial",
    "filogenetik molekuler",
    "epistemologi",
    "mekanika kuantum",
    "matriks invers",
    "polinomial derajat",
    "regresi linier",
)
_SD_ONLY_ADVANCED_TERMS = (
    "aljabar linear",
    "trigonometri",
    "logaritma",
    "stoikiometri",
)


def is_full_page_url(url: str) -> bool:
    """Return True iff url is an http(s) URL pointing to a specific page/resource (not domain-only)."""
    if not url or not isinstance(url, str):
        return False
    parsed = urlparse(url.strip())
    if parsed.scheme not in ("http", "https") or not parsed.netloc:
        return False
    return bool(parsed.path.strip("/")) or bool(parsed.query.strip())


def _detect_target_band(target_level: str) -> str | None:
    tl = (target_level or "").strip()
    if not tl:
        return None
    if re.search(r"\b(?:universitas|kuliah|mahasiswa|S1|S2|S3|sarjana|pascasarjana)\b", tl, re.I):
        return "UNIV"
    if re.search(r"\b(?:SMA|SMK|MA|UTBK|SNBT|kelas\s+1[0-2])\b", tl, re.I):
        return "SMA"
    if re.search(r"\b(?:SMP|MTs|kelas\s+[7-9])\b", tl, re.I):
        return "SMP"
    if re.search(r"\b(?:SD|MI|kelas\s+[1-6])\b", tl, re.I):
        return "SD"
    return None


def _detect_text_bands(text: str) -> set[str]:
    bands: set[str] = set()
    if re.search(r"\b(?:SD|MI|kelas\s+[1-6])\b", text, re.I):
        bands.add("SD")
    if re.search(r"\b(?:SMP|MTs|kelas\s+[7-9])\b", text, re.I):
        bands.add("SMP")
    if re.search(r"\b(?:SMA|SMK|MA|UTBK|SNBT|kelas\s+1[0-2])\b", text, re.I):
        bands.add("SMA")
    if re.search(r"\b(?:universitas|kuliah|mahasiswa|skripsi|jurnal\s+ilmiah|S1|S2|S3)\b", text, re.I):
        bands.add("UNIV")
    return bands


def _avg_sentence_words(text: str) -> float:
    cleaned = re.sub(r"```.*?```", " ", text, flags=re.S)
    cleaned = re.sub(r"!\[[^\]]*\]\([^)]+\)", " ", cleaned)
    cleaned = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", cleaned)
    cleaned = re.sub(r"^#{1,6}\s+.*$", " ", cleaned, flags=re.M)
    sentences = [s.strip() for s in re.split(r"[.!?]+", cleaned) if len(s.strip().split()) >= 3]
    if not sentences:
        return 0.0
    total_words = sum(len(re.findall(r"\b\w+\b", s)) for s in sentences)
    return total_words / len(sentences)


def analyze_grade_fit(text: str, target_level: str, url: str = "") -> tuple[str, dict]:
    """Heuristically classify how well a source matches target_level."""
    target_band = _detect_target_band(target_level)
    detected = _detect_text_bands(text)
    avg_words = round(_avg_sentence_words(text), 1)

    text_lower = text.lower()
    adv_candidates = list(_LOWER_ADVANCED_TERMS)
    if target_band == "SD":
        adv_candidates.extend(_SD_ONLY_ADVANCED_TERMS)
    found_adv: list[str] = []
    if target_band in ("SD", "SMP"):
        for term in adv_candidates:
            if term in text_lower:
                found_adv.append(term)

    signals = {
        "detected_levels": sorted(detected),
        "avg_sentence_words": avg_words,
        "advanced_terms": sorted(found_adv),
    }

    if not target_band:
        return "pending", signals

    target_rank = _BAND_RANK[target_band]
    is_encyclopedia = "wikipedia.org" in (url or "").lower()
    higher_bands = [b for b in detected if _BAND_RANK[b] > target_rank]

    if higher_bands or (target_band in ("SD", "SMP") and len(found_adv) >= 2):
        if target_band in detected or is_encyclopedia:
            return "mixed_general", signals
        return "too_advanced", signals

    if detected and all(_BAND_RANK[b] < target_rank for b in detected):
        return "too_basic", signals

    if target_band in detected:
        return "exact_match", signals

    return "mixed_general", signals


def _extract_content_tokens(text: str) -> set[str]:
    cleaned = re.sub(r"```.*?```", " ", text, flags=re.S)
    cleaned = re.sub(r"https?://\S+", " ", cleaned)
    cleaned = re.sub(r"<[^>]+>", " ", cleaned)
    tokens = set()
    for tok in re.findall(r"[a-zA-ZÀ-ÿ]{3,}", cleaned.lower()):
        if tok not in _STOPWORDS_ID:
            tokens.add(tok)
    return tokens


def _clamp_pct(val: float) -> int:
    return max(0, min(100, int(round(val))))


def score_source_relevance_and_value(
    src: dict,
    text: str,
    topic: str,
    target_level: str,
    local_anchor_tokens: set[str],
    grade_fit: str,
    signals: dict,
    course_dir: str = "",
) -> dict:
    """Compute deterministic topic relevance, value-add vs local anchor, and curation confidence."""
    stype = src.get("type", "web")
    target_band = _detect_target_band(target_level) or "SMP"
    avg_words = float(signals.get("avg_sentence_words") or 0.0)
    max_words = _GRADE_MAX_AVG_WORDS.get(target_band, 28.0)

    topic_tokens = _extract_content_tokens(f"{topic} {src.get('tag', '')}")
    src_tokens = _extract_content_tokens(f"{src.get('title', '')} {text}")
    has_local = bool(local_anchor_tokens)

    if stype == "local":
        t_hit = len(topic_tokens & src_tokens) / max(1, len(topic_tokens)) if topic_tokens else 1.0
        rel_pct = _clamp_pct(max(90.0, 80.0 + 20.0 * t_hit))
        grade_score = 95 if grade_fit == "exact_match" else (88 if grade_fit == "mixed_general" else 75)
        conf_pct = _clamp_pct(0.55 * rel_pct + 0.45 * grade_score)
        return {
            "topic_relevance_pct": rel_pct,
            "value_add_pct": 100,
            "confidence_pct": conf_pct,
            "recommendation": "recommended",
            "score_signals": {
                "topic_overlap_pct": round(t_hit * 100.0, 1),
                "novel_concept_pct": 100.0,
                "has_local_anchor": True,
                "promo_or_broken_flags": 0,
            },
        }

    # Web source scoring
    anchor_vocab = topic_tokens | local_anchor_tokens
    topic_hit = len(topic_tokens & src_tokens) / max(1, len(topic_tokens)) if topic_tokens else 0.5
    anchor_hit = len(anchor_vocab & src_tokens) / max(1, min(len(anchor_vocab), 40)) if anchor_vocab else topic_hit
    base_overlap = 0.65 * topic_hit + 0.35 * min(1.0, anchor_hit)

    rel_score = 45.0 + 55.0 * min(1.0, base_overlap * 1.35)
    if grade_fit == "mixed_general":
        rel_score -= 10.0
    elif grade_fit in ("too_basic", "too_advanced"):
        rel_score -= 25.0

    if avg_words > max_words:
        rel_score -= min(15.0, (avg_words - max_words) * 0.8)

    text_low = text.lower()
    flags = sum(1 for cue in _PROMO_BOILERPLATE_CUES if cue in text_low)
    # Detect unresolved external docs/drawing links or missing downloaded web images
    flags += len(re.findall(r"https://docs\.google\.com/\S+", text_low))
    if course_dir:
        web_dir = os.path.join(course_dir, "sources", "web")
        for iref in src.get("images", []):
            rel_img = iref.get("file", "")
            if rel_img and not os.path.exists(os.path.join(web_dir, rel_img)):
                flags += 1
    rel_score -= min(15.0, flags * 3.5)
    rel_pct = _clamp_pct(rel_score)

    if has_local:
        novel_tokens = src_tokens - local_anchor_tokens
        novel_ratio = len(novel_tokens) / max(1, len(src_tokens))
        val_raw = novel_ratio * 100.0 * (rel_pct / 100.0)
        if any(cue in text_low for cue in _REFRESHER_CUES):
            val_raw -= 18.0
        if grade_fit == "too_basic":
            val_raw *= 0.5
        val_pct = _clamp_pct(val_raw)
    else:
        val_pct = _clamp_pct(rel_pct * 0.9 + min(10.0, len(src_tokens) / 50.0))

    grade_score = 95.0 if grade_fit == "exact_match" else (70.0 if grade_fit == "mixed_general" else 40.0)
    if avg_words > max_words:
        grade_score -= min(15.0, (avg_words - max_words) * 0.8)
    grade_score -= min(15.0, flags * 4.0)

    if has_local:
        conf_raw = 0.45 * rel_pct + 0.35 * val_pct + 0.20 * grade_score
    else:
        conf_raw = 0.65 * rel_pct + 0.35 * grade_score
    conf_pct = _clamp_pct(conf_raw)

    if conf_pct >= 70 and rel_pct >= 65 and (not has_local or val_pct >= 25):
        rec = "recommended"
    elif conf_pct >= 45 and rel_pct >= 50:
        rec = "optional"
    else:
        rec = "skip"

    novel_pct_raw = (len(src_tokens - local_anchor_tokens) / max(1, len(src_tokens)) * 100.0) if has_local else 100.0
    return {
        "topic_relevance_pct": rel_pct,
        "value_add_pct": val_pct,
        "confidence_pct": conf_pct,
        "recommendation": rec,
        "score_signals": {
            "topic_overlap_pct": round(topic_hit * 100.0, 1),
            "novel_concept_pct": round(novel_pct_raw, 1),
            "has_local_anchor": has_local,
            "promo_or_broken_flags": flags,
        },
    }


def _manifest_path(course_dir: str) -> str:
    return os.path.join(course_dir, "sources_manifest.json")


def load_manifest(course_dir: str) -> dict:
    path = _manifest_path(course_dir)
    if not os.path.exists(path):
        return {"sources": [], "rejected_urls": []}
    with open(path, "r", encoding="utf-8") as f:
        data = json.load(f)
    data.setdefault("sources", [])
    data.setdefault("rejected_urls", [])
    return data


def save_manifest(course_dir: str, data: dict) -> str:
    os.makedirs(course_dir, exist_ok=True)
    path = _manifest_path(course_dir)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)
    return path


def cmd_init(
    course_dir: str,
    topic: str | None = None,
    normalized_topic: str | None = None,
    target_level: str | None = None,
    illustration_pct: int | None = None,
) -> int:
    course_abs = os.path.abspath(course_dir)
    os.makedirs(os.path.join(course_abs, "sources", "local"), exist_ok=True)
    os.makedirs(os.path.join(course_abs, "sources", "web"), exist_ok=True)
    manifest = load_manifest(course_abs)

    if topic is not None:
        manifest["topic"] = topic
    if normalized_topic is not None:
        manifest["normalized_topic"] = normalized_topic
    if target_level is not None:
        manifest["target_level"] = target_level

    if illustration_pct is not None:
        if (
            isinstance(illustration_pct, bool)
            or not isinstance(illustration_pct, int)
            or not (0 <= illustration_pct <= 100)
        ):
            raise ValueError(f"Invalid illustration_pct '{illustration_pct}' (expected integer 0..100)")
        manifest["illustration_pct"] = illustration_pct
    elif manifest.get("illustration_pct") is None:
        eff_level = manifest.get("target_level") or ""
        if eff_level:
            band = _detect_target_band(eff_level) or "UMUM"
            manifest["illustration_pct"] = DEFAULT_ILLUSTRATION_PCT.get(band, 25)

    out_path = save_manifest(course_abs, manifest)
    print(
        f"Initialized manifest -> {out_path} "
        f"(target_level={manifest.get('target_level')!r}, illustration_pct={manifest.get('illustration_pct')})"
    )
    return 0


def _next_local_index(sources: list[dict]) -> int:
    max_idx = 0
    for s in sources:
        m = re.match(r"^local_(\d+)$", s.get("id", ""))
        if m:
            max_idx = max(max_idx, int(m.group(1)))
    return max_idx + 1


def _infer_title(file_path: str) -> str:
    try:
        with open(file_path, "r", encoding="utf-8", errors="ignore") as f:
            for line in f:
                s = line.strip()
                if s.startswith("# "):
                    return s[2:].strip()
                if s:
                    break
    except OSError:
        pass
    stem = os.path.splitext(os.path.basename(file_path))[0]
    return stem.replace("_", " ").replace("-", " ").strip() or os.path.basename(file_path)


def cmd_add_local(
    course_dir: str,
    files: list[str],
    tag: str = "",
    summary: str = "",
    status: str = "approved",
) -> int:
    course_abs = os.path.abspath(course_dir)
    local_dir = os.path.join(course_abs, "sources", "local")
    os.makedirs(local_dir, exist_ok=True)

    manifest = load_manifest(course_abs)
    sources = manifest["sources"]
    existing_paths = {s.get("file_path") for s in sources if s.get("file_path")}
    next_idx = _next_local_index(sources)
    added = 0

    for raw_f in files:
        src_abs = os.path.abspath(raw_f)
        if not os.path.isfile(src_abs):
            raise FileNotFoundError(f"Local source file not found: {raw_f}")

        try:
            is_inside = os.path.commonpath([course_abs, src_abs]) == course_abs
        except ValueError:
            is_inside = False

        if is_inside:
            target_abs = src_abs
        else:
            dest_name = os.path.basename(src_abs)
            target_abs = os.path.join(local_dir, dest_name)
            if os.path.abspath(target_abs) != src_abs:
                shutil.copy2(src_abs, target_abs)

        rel_path = os.path.relpath(target_abs, course_abs).replace(os.sep, "/")
        if rel_path in existing_paths:
            print(f"Skipping duplicate local file: {rel_path}")
            continue

        entry = {
            "id": f"local_{next_idx:02d}",
            "type": "local",
            "title": _infer_title(target_abs),
            "file_path": rel_path,
            "tag": tag,
            "summary": summary,
            "scope_check": "in_scope" if status == "approved" else "pending",
            "grade_fit": "exact_match" if status == "approved" else "pending",
            "status": status,
        }
        sources.append(entry)
        existing_paths.add(rel_path)
        next_idx += 1
        added += 1
        print(f"Added {entry['id']} -> {rel_path}")

    save_manifest(course_abs, manifest)
    print(f"Done. Added {added} local source(s) to {_manifest_path(course_abs)}")
    return 0


def cmd_check_grade(
    course_dir: str,
    target_level: str | None = None,
    include_rejected: bool = False,
) -> int:
    course_abs = os.path.abspath(course_dir)
    if not os.path.exists(_manifest_path(course_abs)):
        raise FileNotFoundError(f"sources_manifest.json not found in {course_abs}")

    manifest = load_manifest(course_abs)
    if target_level:
        manifest["target_level"] = target_level
    effective_target = target_level or manifest.get("target_level", "")
    if not effective_target:
        raise ValueError("Provide --target-level or set 'target_level' in sources_manifest.json")

    topic_str = f"{manifest.get('topic', '')} {manifest.get('normalized_topic', '')}".strip()

    # Build combined local anchor vocabulary first
    local_anchor_tokens: set[str] = set()
    loaded_texts: dict[str, str] = {}
    for src in manifest.get("sources", []):
        fpath = src.get("file_path", "")
        full_path = os.path.join(course_abs, fpath)
        if fpath and os.path.isfile(full_path):
            with open(full_path, "r", encoding="utf-8", errors="ignore") as f:
                txt = f.read()
            loaded_texts[src.get("id", fpath)] = txt
            if src.get("type") == "local" and src.get("status") != "rejected":
                local_anchor_tokens |= _extract_content_tokens(f"{src.get('title', '')} {txt}")

    checked = 0
    for src in manifest.get("sources", []):
        if src.get("status") == "rejected" and not include_rejected:
            continue
        sid = src.get("id", src.get("file_path", ""))
        txt = loaded_texts.get(sid)
        if txt is None:
            continue
        fit, signals = analyze_grade_fit(txt, effective_target, url=src.get("url", ""))
        src["grade_fit"] = fit
        src["grade_signals"] = signals

        scores = score_source_relevance_and_value(
            src=src,
            text=txt,
            topic=topic_str,
            target_level=effective_target,
            local_anchor_tokens=local_anchor_tokens,
            grade_fit=fit,
            signals=signals,
            course_dir=course_abs,
        )
        src.update(scores)

        checked += 1
        note = " (set allowed_depth!)" if fit in ("mixed_general", "too_advanced") and not src.get("allowed_depth") else ""
        print(
            f"{src.get('id')}: grade_fit={fit} rel={scores['topic_relevance_pct']}% "
            f"val={scores['value_add_pct']}% conf={scores['confidence_pct']}% ({scores['recommendation']}){note}"
        )

    save_manifest(course_abs, manifest)
    print(f"Checked grade fit & curation scores for {checked} source(s) against '{effective_target}'.")
    return cmd_review(course_abs)


def cmd_review(course_dir: str) -> int:
    course_abs = os.path.abspath(course_dir)
    manifest = load_manifest(course_abs)
    sources = manifest.get("sources", [])
    rejected_urls = manifest.get("rejected_urls", [])

    status_counts: dict[str, int] = {}
    type_counts: dict[str, int] = {}
    for s in sources:
        st = s.get("status", "unknown")
        tp = s.get("type", "unknown")
        status_counts[st] = status_counts.get(st, 0) + 1
        type_counts[tp] = type_counts.get(tp, 0) + 1

    lines: list[str] = [
        "# Review & Kurasi Sumber Course",
        "",
    ]
    if manifest.get("topic"):
        lines.append(f"- **Topik:** {manifest['topic']}")
    if manifest.get("normalized_topic"):
        lines.append(f"- **Topik Kurikulum:** {manifest['normalized_topic']}")
    if manifest.get("target_level"):
        lines.append(f"- **Jenjang Target:** {manifest['target_level']}")
    lines.append(
        "- **Ringkasan Sumber:** "
        + f"total={len(sources)} "
        + "("
        + ", ".join(f"{k}={v}" for k, v in sorted(type_counts.items()))
        + ")"
    )
    if status_counts:
        lines.append(
            "- **Status Kurasi:** "
            + ", ".join(f"{k}={v}" for k, v in sorted(status_counts.items()))
        )
    lines.append(f"- **URL Ditolak (`rejected_urls`):** {len(rejected_urls)}")
    lines.extend(["", "## Daftar Sumber", ""])

    if sources:
        lines.extend([
            "| ID | Tipe | Judul | Tag | Scope Check | Grade Fit | Relevansi | Nilai Tambah | Keyakinan | Status | File / URL |",
            "| :--- | :--- | :--- | :--- | :--- | :--- | :---: | :---: | :---: | :--- | :--- |",
        ])
        for s in sources:
            sid = s.get("id", "-")
            stype = s.get("type", "-")
            title = (s.get("title") or "-").replace("|", "\\|")
            tag = (s.get("tag") or "-").replace("|", "\\|")
            sc = s.get("scope_check") or "pending"
            if s.get("scope_note"):
                sc = f"{sc} ({s['scope_note'].replace('|', '\\|')})"
            gf = s.get("grade_fit") or "pending"
            if s.get("allowed_depth"):
                gf = f"{gf} (batas: {s['allowed_depth'].replace('|', '\\|')})"
            rel = f"{s['topic_relevance_pct']}%" if isinstance(s.get("topic_relevance_pct"), int) else "-"
            val = f"{s['value_add_pct']}%" if isinstance(s.get("value_add_pct"), int) else "-"
            conf_pct = s.get("confidence_pct")
            rec = s.get("recommendation")
            if isinstance(conf_pct, int) and rec:
                conf = f"{rec} ({conf_pct}%)"
            elif isinstance(conf_pct, int):
                conf = f"{conf_pct}%"
            else:
                conf = "-"
            st = s.get("status", "-")
            fpath = s.get("file_path", "-")
            url = s.get("url", "")
            loc = f"`{fpath}`" + (f" ([link]({url}))" if url else "")
            lines.append(
                f"| `{sid}` | `{stype}` | {title} | {tag} | {sc} | {gf} | {rel} | {val} | {conf} | `{st}` | {loc} |"
            )
    else:
        lines.append("*Belum ada sumber terdaftar di `sources_manifest.json`.*")

    lines.extend([
        "",
        "## Checklist Keputusan Kurasi",
        "",
        "1. Sumber `approved`: siap dipakai pada tahap `course-02-outline`.",
        "2. Sumber `pending_review`: tunggu konfirmasi user sebelum lanjut ke outline.",
        "3. Sumber `rejected`: URL tercatat di `rejected_urls` agar tidak terunduh ulang.",
    ])

    out_path = os.path.join(course_abs, "sources_review.md")
    with open(out_path, "w", encoding="utf-8") as f:
        f.write("\n".join(lines).rstrip() + "\n")
    print(f"Generated {out_path}")
    return 0


def cmd_curate(
    course_dir: str,
    approve_ids: list[str],
    reject_ids: list[str],
) -> int:
    course_abs = os.path.abspath(course_dir)
    if not os.path.exists(_manifest_path(course_abs)):
        raise FileNotFoundError(f"sources_manifest.json not found in {course_abs}")

    manifest = load_manifest(course_abs)
    by_id = {s.get("id"): s for s in manifest.get("sources", []) if s.get("id")}
    rejected_urls = list(manifest.get("rejected_urls", []))
    seen_rej = set(rejected_urls)

    for sid in approve_ids:
        if sid not in by_id:
            raise ValueError(f"Unknown source id in --approve: {sid}")
        by_id[sid]["status"] = "approved"
        if by_id[sid].get("scope_check") == "pending":
            by_id[sid]["scope_check"] = "in_scope"

    for sid in reject_ids:
        if sid not in by_id:
            raise ValueError(f"Unknown source id in --reject: {sid}")
        by_id[sid]["status"] = "rejected"
        url = by_id[sid].get("url")
        if url and url not in seen_rej:
            rejected_urls.append(url)
            seen_rej.add(url)

    manifest["rejected_urls"] = rejected_urls
    save_manifest(course_abs, manifest)
    print(f"Curated: approved={len(approve_ids)}, rejected={len(reject_ids)}")
    return cmd_review(course_abs)


def validate_manifest(course_dir: str, schema_path: str | None = None) -> list[str]:
    course_abs = os.path.abspath(course_dir)
    mpath = _manifest_path(course_abs)
    if not os.path.exists(mpath):
        raise FileNotFoundError(f"sources_manifest.json not found in {course_abs}")

    with open(mpath, "r", encoding="utf-8") as f:
        manifest = json.load(f)

    if schema_path is None:
        schema_path = os.path.abspath(
            os.path.join(os.path.dirname(__file__), "..", "references", "manifest_schema.json")
        )
    if os.path.exists(schema_path):
        with open(schema_path, "r", encoding="utf-8") as f:
            schema = json.load(f)
        try:
            import jsonschema  # type: ignore

            jsonschema.validate(instance=manifest, schema=schema)
        except ImportError:
            pass

    if not isinstance(manifest.get("sources"), list):
        raise ValueError("Missing or invalid 'sources' list")
    if not isinstance(manifest.get("rejected_urls"), list):
        raise ValueError("Missing or invalid 'rejected_urls' list")
    raw_ill = manifest.get("illustration_pct")
    if raw_ill is not None and (isinstance(raw_ill, bool) or not isinstance(raw_ill, int) or not (0 <= raw_ill <= 100)):
        raise ValueError(f"Invalid illustration_pct '{raw_ill}' (expected integer 0..100)")

    rejected_url_set = set(manifest["rejected_urls"])
    seen_ids: set[str] = set()
    warnings: list[str] = []

    for idx, src in enumerate(manifest["sources"]):
        sid = src.get("id", "")
        if not sid:
            raise ValueError(f"sources[{idx}] missing 'id'")
        if sid in seen_ids:
            raise ValueError(f"Duplicate source id: {sid}")
        seen_ids.add(sid)

        stype = src.get("type")
        if stype not in VALID_TYPES:
            raise ValueError(f"{sid}: invalid type '{stype}' (expected {sorted(VALID_TYPES)})")

        status = src.get("status")
        if status not in VALID_STATUSES:
            raise ValueError(f"{sid}: invalid status '{status}' (expected {sorted(VALID_STATUSES)})")

        sc = src.get("scope_check")
        if sc is not None and sc not in VALID_SCOPE_CHECKS:
            raise ValueError(f"{sid}: invalid scope_check '{sc}' (expected {sorted(VALID_SCOPE_CHECKS)})")

        gf = src.get("grade_fit")
        if gf is not None and gf not in VALID_GRADE_FITS:
            raise ValueError(f"{sid}: invalid grade_fit '{gf}' (expected {sorted(VALID_GRADE_FITS)})")

        for pct_field in ("topic_relevance_pct", "value_add_pct", "confidence_pct"):
            pval = src.get(pct_field)
            if pval is not None and (isinstance(pval, bool) or not isinstance(pval, int) or not (0 <= pval <= 100)):
                raise ValueError(f"{sid}: invalid {pct_field} '{pval}' (expected integer 0..100)")

        rec = src.get("recommendation")
        if rec is not None and rec not in VALID_RECOMMENDATIONS:
            raise ValueError(f"{sid}: invalid recommendation '{rec}' (expected {sorted(VALID_RECOMMENDATIONS)})")

        if not src.get("title"):
            raise ValueError(f"{sid}: missing 'title'")
        fpath = src.get("file_path", "")
        if not fpath:
            raise ValueError(f"{sid}: missing 'file_path'")

        url = src.get("url", "")
        if stype == "web" and status != "rejected":
            if not is_full_page_url(url):
                raise ValueError(f"{sid}: web source must have a full page URL (not domain-only): '{url}'")

        for iref in src.get("images", []):
            iurl = iref.get("source_url", "")
            if iurl and not is_full_page_url(iurl):
                raise ValueError(f"{sid}: image source_url must be a full page/file URL: '{iurl}'")

        if status != "rejected":
            full_path = os.path.join(course_abs, fpath)
            if not os.path.exists(full_path):
                raise FileNotFoundError(f"{sid}: file_path not found on disk -> {full_path}")
            if stype == "web" and status == "approved" and gf in ("too_advanced", "mixed_general"):
                if not src.get("allowed_depth") and not src.get("scope_note"):
                    warnings.append(
                        f"{sid}: approved web source has grade_fit='{gf}' without 'allowed_depth' or 'scope_note'"
                    )
        else:
            if stype == "web" and url and url not in rejected_url_set:
                warnings.append(f"{sid}: rejected web source URL missing from rejected_urls ({url})")

    print(f"Manifest OK: {len(manifest['sources'])} source(s), {len(rejected_url_set)} rejected URL(s).")
    for w in warnings:
        print(f"WARNING: {w}")
    return warnings


def main() -> int:
    parser = argparse.ArgumentParser(description="Manage <course_dir>/sources_manifest.json and sources_review.md.")
    sub = parser.add_subparsers(dest="cmd", required=True)

    p_init = sub.add_parser("init", help="Initialize sources_manifest.json with topic, target_level, and default/override illustration_pct")
    p_init.add_argument("--course-dir", required=True)
    p_init.add_argument("--topic", default=None)
    p_init.add_argument("--normalized-topic", default=None)
    p_init.add_argument("--target-level", default=None)
    p_init.add_argument("--illustration-pct", type=int, default=None)

    p_add = sub.add_parser("add-local", help="Register local files into sources_manifest.json")
    p_add.add_argument("--course-dir", required=True)
    p_add.add_argument("--files", nargs="+", required=True)
    p_add.add_argument("--tag", default="")
    p_add.add_argument("--summary", default="")
    p_add.add_argument("--status", choices=["approved", "pending_review"], default="approved")

    p_grade = sub.add_parser("check-grade", help="Heuristically analyze grade-level fit, relevance, value-add, and confidence")
    p_grade.add_argument("--course-dir", required=True)
    p_grade.add_argument("--target-level", default=None, help="Target grade/level (e.g. 'SMP Kelas 7')")
    p_grade.add_argument("--include-rejected", action="store_true", help="Also score sources marked rejected")

    p_rev = sub.add_parser("review", help="Generate <course_dir>/sources_review.md from manifest")
    p_rev.add_argument("--course-dir", required=True)

    p_cur = sub.add_parser("curate", help="Approve/reject source IDs and regenerate sources_review.md")
    p_cur.add_argument("--course-dir", required=True)
    p_cur.add_argument("--approve", nargs="*", default=[])
    p_cur.add_argument("--reject", nargs="*", default=[])

    p_val = sub.add_parser("validate", help="Validate sources_manifest.json against schema and disk files")
    p_val.add_argument("--course-dir", required=True)
    p_val.add_argument("--schema", default=None)

    args = parser.parse_args()
    try:
        if args.cmd == "init":
            return cmd_init(
                args.course_dir,
                topic=args.topic,
                normalized_topic=args.normalized_topic,
                target_level=args.target_level,
                illustration_pct=args.illustration_pct,
            )
        if args.cmd == "add-local":
            return cmd_add_local(args.course_dir, args.files, tag=args.tag, summary=args.summary, status=args.status)
        if args.cmd == "check-grade":
            return cmd_check_grade(
                args.course_dir,
                target_level=args.target_level,
                include_rejected=args.include_rejected,
            )
        if args.cmd == "review":
            return cmd_review(args.course_dir)
        if args.cmd == "curate":
            return cmd_curate(args.course_dir, approve_ids=args.approve, reject_ids=args.reject)
        if args.cmd == "validate":
            validate_manifest(args.course_dir, schema_path=args.schema)
            return 0
    except Exception as e:
        print(f"Error: {e}", file=sys.stderr)
        return 1
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
