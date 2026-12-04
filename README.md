DRAFT. Not reviewed by an instructor. Not a credential. Hands-on labs use hand tools and 24 V DC trainers only.

# industrial-maintenance-course

[![ci](https://github.com/andrew-myers-collab/industrial-maintenance-course/actions/workflows/ci.yml/badge.svg)](https://github.com/andrew-myers-collab/industrial-maintenance-course/actions/workflows/ci.yml)

Community programs need a free, plain-language course that introduces industrial maintenance. This repository holds a 12-lesson course with 8 labs, 12 quizzes with answer keys, a glossary, an instructor guide, and a master tools list. A Python linter checks the structure, the safety content, the tools and parts list, and the link from each learning objective to a lesson and a quiz question. The repository is PRIVATE until an instructor reviews the lessons and the safety content.

## Quick start

Python 3.12 or newer. No packages to install.

```
python tools/courselint.py course --report coverage.md
python -m unittest discover -s tests
python tools/quizkey.py course/lessons/L05-bearings-shafts/quiz.md
```

Options: `--json` prints findings as a JSON list. `--strict` treats warnings as errors. Exit codes: 0 no errors, 1 errors, 2 usage.

## Lessons

| Lesson | Title | Hours | Hazard class | Lab |
|---|---|---|---|---|
| 01 | Shop safety mindset and hazard recognition | 2 | none | no |
| 02 | Hand tools and measuring | 2 | hand-tools | yes |
| 03 | Fasteners and torque | 2 | hand-tools | yes |
| 04 | Lubrication | 2 | hand-tools | yes |
| 05 | Bearings and shafts | 2 | hand-tools | yes |
| 06 | Belts, chains, and couplings | 2 | hand-tools | yes |
| 07 | Reading a basic electrical schematic (24 V DC level) | 2 | low-voltage-dc | no |
| 08 | Using a multimeter on a 12 V to 24 V DC trainer | 2 | low-voltage-dc | yes |
| 09 | Sensors and switches | 2 | low-voltage-dc | yes |
| 10 | Pneumatic basics (theory and a 2 bar trainer) | 2 | low-pressure-air | no |
| 11 | Preventive maintenance and inspection routes | 2 | none | no |
| 12 | Troubleshooting method and work records | 2 | low-voltage-dc | yes |

Total: 24 hours. Each lesson folder holds `lesson.md`, `quiz.md`, and `lab.md` where there is a lab.

## What the linter checks

| ID | Level | Check |
|---|---|---|
| CRS001 | error | A header key is missing or empty |
| CRS002 | error | `Status: reviewed` without a name and a valid date |
| CRS003 | error | A file is missing from the layout |
| CRS004 | error | Sections missing or out of order |
| CRS005 | error | The first line under Safety is not `WARNING:` or `CAUTION:` |
| CRS006 | error | First lab step is not `Safety:`, or steps are not consecutive |
| CRS007 | error | A lab cites a `[T-nnn]` tool that is not in the CSV |
| CRS008 | error | A CSV tool is not cited in any lab |
| CRS009 | error | CSV defect: header, duplicate id, gap, empty safety note, bad quantity, lesson without a lab |
| CRS010 | error | Objective id duplicated or mis-numbered, verb not in `tools/verbs.txt`, or not 3 to 5 objectives |
| CRS011 | error / warning | Error: an objective has no quiz item. Warning: a quiz item cites no objective |
| CRS012 | error | A quiz lacks 6 items, 4 options each, or a key line with a letter from A to D |
| CRS013 | warning | The key letters are all equal, or a letter from A to D never appears |
| CRS014 | error | Forbidden words outside a `WARNING:` line or an `Out of scope:` line |
| CRS015 | error | A low-voltage-dc lab step above 24 V, or a low-pressure-air lab step above 2 bar (30 psi) |
| CRS016 | error | Lesson 01 lacks the lockout, tagout, and energy isolation terms, the OSHA 29 CFR 1910.147 reference line, or the never-do-it statement |
| CRS017 | error | The outline lacks `Status: not reviewed by an instructor` |
| CRS018 | error | A claim word (certified, certification, compliant) outside a negation |
| CRS019 | warning | Reading level above grade 9 (Flesch-Kincaid) |
| CRS020 | error | Lesson hours do not add up to the outline `Total hours:` |

Readability scores print to stderr for each file and fill a table in the `--report` file. A line break ends a sentence in the score. The syllable count uses vowel groups.

## Sample output

```
$ python tools/courselint.py course --report coverage.md
files=36 findings=0 errors=0 warnings=0

$ python tools/courselint.py samples/bad/CRS015
lessons/L02-hand-tools/lab.md:47 CRS015 step uses 48 V, above the 24 V limit
files=9 findings=1 errors=1 warnings=0

$ python tools/quizkey.py course/lessons/L05-bearings-shafts/quiz.md
1:B 2:C 3:A 4:D 5:A 6:D
```

`coverage.md` holds one row for each objective (48 rows):

```
| Objective | Lesson | Lab | Quiz item |
| LO-05-2 | L05-bearings-shafts | lessons/L05-bearings-shafts/lab.md | Q2, Q5 |
```

`samples/bad/` holds ten small courses (two lessons each). Each has one planted defect: CRS003, 005, 006, 007, 011, 012, 014, 015, 016, 020. The tests check that each one gives only its own id.

## How to teach a lesson

1. Read `01-instructor-guide.md`.
2. Open `lesson.md`. Cover the objectives, the safety brief, the key ideas, and the worked example.
3. Run `lab.md` if the lesson has one. Check the tools list first. Step 1 of every lab is a safety step.
4. Give `quiz.md`. Print the key with `tools/quizkey.py`.
5. Run the linter before each change to the course.

## Design notes

- Plain Markdown files with a small header block. No build step and no dependencies.
- One rule for each ID, so a finding points to one fix.
- The linter reads only the course folder. It makes no network calls.
- The count in the demo line (`files=36`) is the real count: 3 Markdown files, 1 CSV, 12 lessons, 12 quizzes, and 8 labs.

## Limits

- All files are `Status: draft`. No file is reviewed. Do not teach from it until a qualified instructor and a safety professional review it.
- The linter checks structure and listed rules. It does not check that the technical content is correct.
- The forbidden-word and limit checks use simple text matching. They can miss a spelling that is not on the list.
- The worked-example numbers and the torque table are examples only. Use the maker's values.
- The course does not teach lockout tagout practice, mains or panel wiring, hot work, confined space, or pressure above 2 bar. It names OSHA 29 CFR 1910.147 and NFPA 70E (2024 edition) for awareness only. It claims no match to either.
- The course gives no certification and makes no claim of job readiness.
- Lesson 09 mentions PLC inputs in general terms only.

Before this repository goes public, a person must do the review steps in the checklist at the end of `course/01-instructor-guide.md`.

All data is synthetic.
