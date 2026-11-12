# INFO 2950 Phase 5 Oral Exam Generator

Creates a printable grading sheet (PDF) for one group's Phase 5 oral exam. Each sheet has:

- the questions for that group, picked at random from the question bank;
- the full 0–5 rubric under each question;
- blank **Interviewer**, **Group**, **Student**, **Score** and **Notes** lines to fill in.

## Setup (one time)

You need Python 3. From this folder, run:

```bash
python3 -m venv .venv
.venv/bin/pip install reportlab
```

## Example

For a group of 3 students:

```bash
.venv/bin/python make_exam_pdfs.py 3 group12_exam --seed 7
```

- `3` is the number of students, so the sheet gets 6 questions.
- `group12_exam` is the file name.
- `--seed 7` (optional) gives the same questions every time you run it.

Output:

```
Saved /path/to/info2950-phase5/output/group12_exam.pdf
  Q1  P1  T1-Q4
  Q2  P2  T2-Q2
  Q3  P3  T2-Q4
  Q4  P1  T3-Q2
  Q5  P2  T3-Q4
  Q6  P3  T4-Q4
```

Each line lists a question number, the student who answers it, and the question-bank id. For example, `T2-Q4` is Theme 2, Question 4.

The same call from Python:

```python
from make_exam_pdfs import make_exam
make_exam(3, "group12_exam", seed=7)
```

## Making an exam

Give the number of students in the group, and optionally a filename.

**From the terminal:**

```bash
.venv/bin/python make_exam_pdfs.py 3 "file_name"
```

This saves `output/file_name.pdf` and lists the questions it drew:

```
Saved .../output/group12_exam.pdf
  Q1  P1  T1-Q2
  Q2  P2  T2-Q4
  ...
```

More examples:

```bash
.venv/bin/python make_exam_pdfs.py 2                            # no name → output/exam_2_students.pdf
.venv/bin/python make_exam_pdfs.py 4 ~/Desktop/makeup.pdf       # save somewhere specific
.venv/bin/python make_exam_pdfs.py 3 "file_name" --seed 7      # same questions every time and specifying file name
```

**From Python** (with this folder as the working directory):

```python
from make_exam_pdfs import make_exam

path, rows = make_exam(3, "group12_exam")
path, rows = make_exam(4, "~/Desktop/makeup.pdf", seed=7)
```

| Argument   | Required | What it does |
|------------|----------|--------------|
| `size`     | yes      | Number of students in the group (1–4). Sets how many questions are drawn. |
| `filename` | no       | Name of the PDF. A bare name is saved in `output/`, and `.pdf` is added if missing. A path with a folder is saved exactly there. Default: `exam_<size>_students.pdf`. |
| `seed`     | no       | Any whole number. The same seed always gives the same questions; without one, each run is a new random draw. |

An existing file with the same name is overwritten.

## How questions are chosen

Each student answers 2 questions, except a student in a 1-person group, who answers 4 (one per theme).

| Students | Questions | Themes, in order          | Who answers (rotation)   |
|----------|-----------|---------------------------|--------------------------|
| 1        | 4         | 1, 2, 3, 4                | P1 answers all four      |
| 2        | 4         | 1, 2, 3, 4                | P1, P2, P1, P2           |
| 3        | 6         | 1, 2, 2, 3, 3, 4          | P1, P2, P3, P1, P2, P3   |
| 4        | 8         | 1, 1, 2, 2, 3, 3, 4, 4    | P1, P2, P3, P4, P1, …    |

- Questions always appear in theme order, Theme 1 through Theme 4.
- Groups of 3 get extra questions from Themes 2 and 3.
- The rotation means no student gets two questions from the same theme.
- Within a theme, questions are drawn at random, and a group never gets the same question twice.

**The PDF does not show which student answers which question.** Use the terminal output, or the `rows` value from `make_exam`, if the interviewer needs the P1–Pn rotation.

## Editing questions or rubric text

All question and rubric wording is in [`data/question_bank.json`](data/question_bank.json):

- Each theme has four questions, numbered `"1"` to `"4"`.
- Each question has its `text` and a `rubric` list of six descriptions, in order from score 5 down to score 0.
- The score labels ("Exceptional", "Above average", …) are in `levels` at the top.

Edit the JSON, then run the script again. The script itself doesn't need any changes.

## Files

| Path                        | Purpose |
|-----------------------------|---------|
| `make_exam_pdfs.py`         | The generator: the `make_exam()` function and the terminal command. |
| `data/question_bank.json`   | Question text and rubrics. |
| `output/`                   | Default folder for generated PDFs. |
| `data/groups.tsv`           | Fall 2026 group roster from an earlier batch run. The script no longer uses it. |
