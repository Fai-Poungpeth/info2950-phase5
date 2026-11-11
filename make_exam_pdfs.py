"""Generate one oral-exam grading sheet (PDF) per group.

Rules
-----
* Every student answers exactly 2 questions; an individual (size-1 group)
  answers 4, one from each theme, in order Theme 1 -> Theme 4.
* Theme mix by group size (questions are always listed in theme order):
    size 1: T1 T2 T3 T4                 (all P1)
    size 2: T1 T2 T3 T4                 (P1 P2 P1 P2 - alternating)
    size 3: T1 T2 T2 T3 T3 T4           (extra weight on Themes 2 and 3)
    size 4: T1 T1 T2 T2 T3 T3 T4 T4
* Students are assigned by a fixed rotation P1 -> P2 -> ... -> Pn -> P1 ...,
  which also guarantees no student gets two questions from the same theme.
* Within a theme, questions are drawn at random without replacement, so a
  group never sees the same question twice. A fixed seed makes it reproducible.

Sheets are plain text (no form fields) so they convert cleanly to Google Docs;
interviewers fill in Interviewer, P1..Pn names, Score and Notes after converting.

Usage:  .venv/bin/python make_exam_pdfs.py [--seed N] [--out DIR]
"""

import argparse
import csv
import json
import random
from collections import Counter
from pathlib import Path

from reportlab.lib import colors
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import inch
from reportlab.platypus import (KeepTogether, Paragraph,
                                SimpleDocTemplate, Spacer, Table, TableStyle)

HERE = Path(__file__).parent
BANK = json.loads((HERE / "data/question_bank.json").read_text())
LEVELS = BANK["levels"]
THEMES = {int(t): v["name"] for t, v in BANK["themes"].items()}


def question(theme, num):
    return BANK["themes"][str(theme)]["questions"][str(num)]


THEME_PLAN = {
    1: [1, 2, 3, 4],
    2: [1, 2, 3, 4],
    3: [1, 2, 2, 3, 3, 4],
    4: [1, 1, 2, 2, 3, 3, 4, 4],
}

def build_assignments(size, rng):
    pools = {t: rng.sample(range(1, 5), 4) for t in THEMES}  # shuffled, no repeats
    rows = []
    for i, t in enumerate(THEME_PLAN[size]):
        qnum = pools[t].pop()
        rows.append({"order": i + 1, "student": f"P{i % size + 1}", "theme": t,
                     "qnum": qnum, "qid": f"T{t}-Q{qnum}", "text": question(t, qnum)["text"]})
    return rows


def check(size, rows):
    per_student = Counter(r["student"] for r in rows)
    expected = 4 if size == 1 else 2
    assert len(per_student) == size and all(v == expected for v in per_student.values()), (size, per_student)
    assert {r["theme"] for r in rows} == {1, 2, 3, 4}
    assert [r["theme"] for r in rows] == sorted(r["theme"] for r in rows)
    assert len({r["qid"] for r in rows}) == len(rows)
    for s in per_student:
        ts = [r["theme"] for r in rows if r["student"] == s]
        assert len(ts) == len(set(ts)), (s, ts)


def write_pdf(path, gid, size, rows):
    ss = getSampleStyleSheet()
    body = ParagraphStyle("body", parent=ss["BodyText"], fontSize=10, leading=13)
    cell = ParagraphStyle("cell", parent=body, fontSize=9, leading=11.5)
    cell_b = ParagraphStyle("cellb", parent=cell, fontName="Helvetica-Bold")
    h1 = ParagraphStyle("h1", parent=ss["Title"], fontSize=18, spaceAfter=2)
    sub = ParagraphStyle("sub", parent=body, textColor=colors.HexColor("#555555"), alignment=1)
    theme_h = ParagraphStyle("theme", parent=ss["Heading2"], fontSize=13, spaceBefore=4, spaceAfter=4)
    q_style = ParagraphStyle("q", parent=body, spaceAfter=4)

    doc = SimpleDocTemplate(str(path), pagesize=letter, leftMargin=0.7 * inch, rightMargin=0.7 * inch,
                            topMargin=0.6 * inch, bottomMargin=0.6 * inch,
                            title=f"Phase 5 Oral Exam — Group {gid}")
    full_w = letter[0] - 1.4 * inch
    label = "Individual" if size == 1 else f"{size} students"
    story = [
        Paragraph("Phase 5 Oral Exam", h1),
        Paragraph(f"Group {gid} · {label} · {len(rows)} questions · 2 minutes per question", sub),
        Spacer(1, 10),
        Paragraph("<b>Interviewer:</b>", body),
        Spacer(1, 4),
    ]
    for p in range(1, size + 1):
        story.append(Paragraph(f"<b>P{p}:</b>", body))
    story.append(Spacer(1, 10))

    for r in rows:
        rubric = question(r["theme"], r["qnum"])["rubric"]
        data = [[Paragraph("Score", cell_b), Paragraph("Evidence in the answer", cell_b)]]
        for i, desc in enumerate(rubric):
            score = 5 - i
            data.append([Paragraph(f"<b>{score}</b><br/>{LEVELS[i]}", cell), Paragraph(desc, cell)])
        tbl = Table(data, colWidths=[1.25 * inch, full_w - 1.25 * inch])
        tbl.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#E3E8EF")),
            ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#B8C0CC")),
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ("TOPPADDING", (0, 0), (-1, -1), 3), ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
        ]))
        n = r["order"]
        block = [
            Paragraph(f"Theme {r['theme']}: {THEMES[r['theme']]}", theme_h),
            Paragraph(f"<b>Q{n}</b> <font color='#777777'>({r['qid']})</font>: {r['text']}", q_style),
            Paragraph("<b>Student:</b>", body),
            Spacer(1, 6),
            tbl,
            Spacer(1, 8),
            Paragraph("<b>Score:</b>", body),
            Spacer(1, 4),
            Paragraph("<b>Notes:</b>", body),
            Spacer(1, 24),
        ]
        story.append(KeepTogether(block))
    doc.build(story)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, default=2950)
    ap.add_argument("--groups", default=str(HERE / "data/groups.tsv"))
    ap.add_argument("--out", default=str(HERE / "output"))
    args = ap.parse_args()

    rng = random.Random(args.seed)
    out = Path(args.out)
    out.mkdir(exist_ok=True)
    with open(args.groups) as f:
        groups = [(int(r["id"]), int(r["Group Size"])) for r in csv.DictReader(f, delimiter="\t")]

    all_rows = []
    for gid, size in groups:
        rows = build_assignments(size, rng)
        check(size, rows)
        write_pdf(out / f"group_{gid:02d}.pdf", gid, size, rows)
        all_rows += [{"group": gid, "size": size, **{k: r[k] for k in ("order", "student", "theme", "qid", "text")}}
                     for r in rows]

    with open(out / "all_assignments.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["group", "size", "order", "student", "theme", "qid", "text"])
        w.writeheader()
        w.writerows(all_rows)
    print(f"{len(groups)} PDFs, {len(all_rows)} questions, "
          f"{sum(s for _, s in groups)} students -> {out}/")


if __name__ == "__main__":
    main()
