"""Generate a single oral-exam grading sheet (PDF) for one group.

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

Usage (group size sets the number of questions: 1 or 2 -> 4, 3 -> 6, 4 -> 8):
  Terminal:     .venv/bin/python make_exam_pdfs.py SIZE [FILENAME] [--seed N]
                .venv/bin/python make_exam_pdfs.py 3 group12_exam
  From Python:  from make_exam_pdfs import make_exam
                make_exam(3, "group12_exam")

A bare filename is saved in output/; ".pdf" is added if missing. A path with a
folder (e.g. ~/Desktop/makeup.pdf) is saved exactly there.
"""

import argparse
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


def write_pdf(path, size, rows):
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
                            title="Phase 5 Oral Exam")
    full_w = letter[0] - 1.4 * inch
    label = "Individual" if size == 1 else f"{size} students"
    story = [
        Paragraph("Phase 5 Oral Exam", h1),
        Paragraph(f"{label} · {len(rows)} questions · 2 minutes per question", sub),
        Spacer(1, 10),
        Paragraph("<b>Interviewer:</b>", body),
        Spacer(1, 4),
    ]
    story.append(Paragraph("<b>Group:</b>", body))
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


def resolve_path(filename, size):
    if not filename:
        filename = f"exam_{size}_students"
    path = Path(filename).expanduser()
    if path.suffix.lower() != ".pdf":
        path = path.with_name(path.name + ".pdf")
    if path.parent == Path("."):
        path = HERE / "output" / path
    return path


def make_exam(size, filename=None, seed=None):
    """Create ONE exam PDF for a group of `size` students (1-4).

    size:     number of students; sets the number of questions
              (1 or 2 students -> 4 questions, 3 -> 6, 4 -> 8).
    filename: name of the PDF, e.g. "group12_exam" or "~/Desktop/makeup.pdf".
              A bare name is saved in output/; ".pdf" is added if missing.
              Default: "exam_<size>_students.pdf".
    seed:     optional; the same seed always gives the same questions.
              Leave as None for a fresh random draw each call.

    Returns (path, rows), where rows lists each question with its assigned
    student (P1..Pn) and question-bank id.
    """
    if size not in THEME_PLAN:
        raise ValueError(f"group size must be one of {sorted(THEME_PLAN)}, got {size}")
    path = resolve_path(filename, size)
    path.parent.mkdir(parents=True, exist_ok=True)
    rows = build_assignments(size, random.Random(seed))
    check(size, rows)
    write_pdf(path, size, rows)
    return path, rows


def main():
    ap = argparse.ArgumentParser(description="Generate one Phase 5 oral exam sheet.")
    ap.add_argument("size", type=int, help="number of students in the group (1-4)")
    ap.add_argument("filename", nargs="?", help="PDF name, e.g. group12_exam (default: exam_<size>_students.pdf)")
    ap.add_argument("--seed", type=int, help="random seed for a reproducible draw")
    args = ap.parse_args()

    if args.size not in THEME_PLAN:
        ap.error(f"size must be one of {sorted(THEME_PLAN)}")
    path, rows = make_exam(args.size, args.filename, args.seed)
    print(f"Saved {path}")
    for r in rows:
        print(f"  Q{r['order']}  {r['student']}  {r['qid']}")


if __name__ == "__main__":
    main()
