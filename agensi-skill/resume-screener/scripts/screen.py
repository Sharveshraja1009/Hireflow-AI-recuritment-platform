#!/usr/bin/env python3
"""Screen and rank candidates against a job description - fully offline, explainable.

Usage:
    python screen.py --job job.txt --resumes ./resumes
    python screen.py --job job.txt --resumes r1.pdf r2.docx --top 5 --format md
    python screen.py --job job.txt --resumes ./resumes --required Python,SQL,AWS --min-years 3

Output is a ranked shortlist with, for every candidate:
    - an explainable 0-100 score and its sub-scores (skills / experience / education)
    - the evidence behind each matched skill
    - stated uncertainties where the resume was unclear
    - a recommendation label

The score is DECISION SUPPORT ONLY. It never auto-rejects a candidate, and it uses
only job-related signals (skills, experience, education) - never name, gender, age,
photo or any other protected characteristic.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

# Make the bundled engine importable whether run from here or elsewhere.
sys.path.insert(0, str(Path(__file__).resolve().parent))

from engine.extract import SUPPORTED, extract_text  # noqa: E402
from engine.job_analyzer import analyze_job  # noqa: E402
from engine.matcher import score_candidate  # noqa: E402
from engine.resume_parser import parse_resume  # noqa: E402


def _split(value: str | None) -> list[str]:
    return [v.strip() for v in (value or "").split(",") if v.strip()]


def _collect_resumes(paths: list[str]) -> list[Path]:
    files: list[Path] = []
    for raw in paths:
        p = Path(raw)
        if p.is_dir():
            files.extend(sorted(f for f in p.rglob("*") if f.suffix.lower() in SUPPORTED))
        elif p.is_file():
            files.append(p)
        else:
            print(f"  ! skipped (not found): {raw}", file=sys.stderr)
    # de-duplicate, preserve order
    seen: set[str] = set()
    unique: list[Path] = []
    for f in files:
        key = str(f.resolve())
        if key not in seen:
            seen.add(key)
            unique.append(f)
    return unique


def screen(job_text: str, resume_paths: list[Path], *, required=None, preferred=None,
           min_years=None, education=None, title="") -> dict:
    criteria = analyze_job(job_text, required=required, preferred=preferred,
                           min_years=min_years, education=education, title=title)
    results = []
    for path in resume_paths:
        try:
            raw = extract_text(path)
        except Exception as exc:  # noqa: BLE001 - report and continue
            print(f"  ! could not read {path.name}: {exc}", file=sys.stderr)
            continue
        profile = parse_resume(raw)
        score = score_candidate(profile, criteria, raw_text=raw)
        results.append({
            "file": path.name,
            "candidate": profile.get("full_name") or path.stem,
            "profile": profile,
            "score": score,
        })
    results.sort(key=lambda r: r["score"]["overall_score"], reverse=True)
    return {"criteria": criteria, "candidates": results}


def to_markdown(report: dict, top: int | None = None) -> str:
    c = report["criteria"]
    rows = report["candidates"][: top or None]
    out: list[str] = []
    out.append("# Candidate shortlist\n")
    out.append(f"**Required skills:** {', '.join(c['required_skills']) or '(none detected)'}  ")
    out.append(f"**Preferred skills:** {', '.join(c['preferred_skills']) or '(none)'}  ")
    out.append(f"**Minimum experience:** {c['min_experience_years']:g} years  ")
    out.append(f"**Education:** {c.get('education') or 'not specified'}\n")
    out.append("> Scores are decision support only. A recruiter makes every final call. "
               "Only job-related signals are used.\n")
    out.append("| # | Candidate | Score | Recommendation | Required coverage | Experience |")
    out.append("|---|-----------|------:|----------------|-------------------|------------|")
    for i, r in enumerate(rows, 1):
        s = r["score"]
        out.append(
            f"| {i} | {r['candidate']} | {s['overall_score']:.0f} | {s['recommendation_label']} | "
            f"{s['required_coverage']:.0%} | {r['profile'].get('total_experience_years', 0):g}y |"
        )
    out.append("")
    for i, r in enumerate(rows, 1):
        s = r["score"]
        out.append(f"\n## {i}. {r['candidate']}  ({s['overall_score']:.0f}/100 - {s['recommendation_label']})")
        out.append(f"*File: {r['file']}*\n")
        out.append(s["explanation"])
        if s["matched_required"]:
            out.append(f"\n- **Matched required:** {', '.join(s['matched_required'])}")
        if s["missing_required"]:
            out.append(f"- **Missing required:** {', '.join(s['missing_required'])}")
        if s["matched_preferred"]:
            out.append(f"- **Matched preferred:** {', '.join(s['matched_preferred'])}")
        if s["uncertainties"]:
            out.append("- **Uncertainties:**")
            out.extend(f"    - {u}" for u in s["uncertainties"])
    return "\n".join(out)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Offline, explainable resume screening.")
    ap.add_argument("--job", help="Path to a job-description text file.")
    ap.add_argument("--job-text", help="Job description as a literal string (overrides --job).")
    ap.add_argument("--resumes", nargs="+", required=True,
                    help="Resume files and/or folders (.txt .md .pdf .docx).")
    ap.add_argument("--required", help="Comma-separated required skills to enforce.")
    ap.add_argument("--preferred", help="Comma-separated preferred skills.")
    ap.add_argument("--min-years", type=float, help="Minimum years of experience.")
    ap.add_argument("--education", help="Required education, e.g. 'Bachelor'.")
    ap.add_argument("--title", default="", help="Job title (helps skill detection).")
    ap.add_argument("--top", type=int, help="Only show the top N candidates.")
    ap.add_argument("--format", choices=["md", "json"], default="md")
    ap.add_argument("--out", help="Write output to this file instead of stdout.")
    args = ap.parse_args(argv)

    if args.job_text:
        job_text = args.job_text
    elif args.job:
        job_text = Path(args.job).read_text(encoding="utf-8", errors="ignore")
    else:
        ap.error("Provide --job <file> or --job-text <string>.")

    resumes = _collect_resumes(args.resumes)
    if args.job:  # never score the job description itself as a candidate
        job_path = Path(args.job).resolve()
        resumes = [r for r in resumes if r.resolve() != job_path]
    if not resumes:
        ap.error("No readable resume files found.")

    report = screen(
        job_text, resumes,
        required=_split(args.required), preferred=_split(args.preferred),
        min_years=args.min_years, education=args.education, title=args.title,
    )

    if args.format == "json":
        rows = report["candidates"][: args.top or None]
        payload = {"criteria": report["criteria"],
                   "candidates": [{k: v for k, v in r.items() if k != "profile"} | {"profile": r["profile"]}
                                  for r in rows]}
        text = json.dumps(payload, indent=2, ensure_ascii=False)
    else:
        text = to_markdown(report, top=args.top)

    if args.out:
        Path(args.out).write_text(text, encoding="utf-8")
        print(f"Wrote {len(report['candidates'])} scored candidate(s) to {args.out}")
    else:
        print(text)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
