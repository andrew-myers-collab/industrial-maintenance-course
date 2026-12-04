#!/usr/bin/env python3
"""Lint a course folder: structure, safety content, tools list, objective coverage.

Usage: python tools/courselint.py <course_dir> [--json] [--strict] [--report coverage.md]
Exit codes: 0 no errors, 1 errors, 2 usage.
"""
import argparse
import csv
import datetime
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))

HEADER_KEYS = ["Title", "Doc-ID", "Revision", "Status", "Hazard-Class",
               "Reviewed-By", "Reviewed-Date"]
STATUSES = {"draft", "reviewed"}
HAZARDS = {"none", "hand-tools", "low-voltage-dc", "low-pressure-air"}
LESSON_SECTIONS = ["Learning objectives", "Safety", "Key ideas",
                   "Worked example", "Practice", "References"]
LAB_SECTIONS = ["Purpose", "Safety", "Tools and materials", "Steps",
                "Check your work", "If it does not work", "Clean-up"]
LAB_LESSONS = {2, 3, 4, 5, 6, 8, 9, 12}
TOP_FILES = ["00-course-outline.md", "01-instructor-guide.md",
             "02-glossary.md", "03-tools-and-materials.csv"]
CSV_HEADER = ["tool_id", "name", "spec", "qty_per_group", "safety_note",
              "lesson_ids"]
FORBIDDEN = [r"mains", r"120\s?V", r"230\s?V", r"240\s?V", r"wall outlet",
             r"breaker panel", r"backfeed", r"energized", r"live circuit"]
FORBIDDEN_RE = re.compile(r"\b(" + "|".join(FORBIDDEN) + r")(?![A-Za-z0-9])", re.I)
CLAIM_RE = re.compile(r"\b(certified|certification|compliant)\b", re.I)
NEGATION_RE = re.compile(r"\b(not|no|never|without|cannot|nor|neither)\b|n't", re.I)
OUTLINE_STATUS = "Status: not reviewed by an instructor"
MAX_GRADE = 9.0


# ---------- small helpers ----------

def read_lines(path):
    with open(path, encoding="utf-8") as fh:
        return fh.read().splitlines()


def load_verbs(path=None):
    path = path or os.path.join(HERE, "verbs.txt")
    verbs = set()
    for line in read_lines(path):
        line = line.strip().lower()
        if line and not line.startswith("#"):
            verbs.add(line)
    return verbs


def parse_header(lines):
    """Return (dict of header keys, index of first body line)."""
    hdr = {}
    for i, line in enumerate(lines):
        if line.strip() == "---":
            return hdr, i + 1
        m = re.match(r"^([A-Za-z-]+):\s*(.*)$", line)
        if not m:
            break
        hdr[m.group(1)] = m.group(2).strip()
    return hdr, 0


def get_sections(lines):
    """Return the level-2 sections: name, heading line number, body lines."""
    marks = [(i, m.group(1)) for i, l in enumerate(lines)
             for m in [re.match(r"^##\s+(.+?)\s*$", l)] if m]
    out = []
    for k, (i, name) in enumerate(marks):
        end = marks[k + 1][0] if k + 1 < len(marks) else len(lines)
        out.append({"name": name, "line": i + 1,
                    "body": [(j + 1, lines[j]) for j in range(i + 1, end)]})
    return out


def find_section(secs, name):
    for s in secs:
        if s["name"].lower() == name.lower():
            return s
    return None


def fk_grade(text):
    """Flesch-Kincaid grade. A line break ends a sentence."""
    sentences = [s for s in re.split(r"[.!?]+(?=\s|$)|\n", text)
                 if re.search(r"[A-Za-z]", s)]
    words = re.findall(r"[A-Za-z']+", text)
    if not words or not sentences:
        return 0.0
    syl = sum(max(1, len(re.findall(r"[aeiouy]+", w.lower()))) for w in words)
    return (0.39 * len(words) / len(sentences)
            + 11.8 * syl / len(words) - 15.59)


def prose_for_grade(lines, start):
    """Keep prose only: drop headings, ids, list markers, table bars."""
    out = []
    for line in lines[start:]:
        s = line.strip()
        if not s or s.startswith("#") or re.match(r"^\|?[\s:|-]+\|?$", s):
            continue
        s = re.sub(r"\[T-\d+\]|\bLO-\d+-\d+\b", "", s)
        s = re.sub(r"^([-*]|\d+\.)\s+", "", s)
        s = re.sub(r"^Q\d+\s*(\([^)]*\))?:?\s*", "", s)
        s = re.sub(r"^[A-D]\)\s+", "", s)
        s = re.sub(r"[|*`#>]", " ", s)
        out.append(s)
    return "\n".join(out)


# ---------- quiz parsing (shared with quizkey.py) ----------

def parse_quiz(lines):
    """Return (items, key, problems). Each problem is (line, message)."""
    items, key, problems = [], {}, []
    in_key = False
    key_heading = None
    for i, line in enumerate(lines, 1):
        if re.match(r"^#+\s*Answer key\s*$", line, re.I):
            in_key, key_heading = True, i
            continue
        if in_key:
            m = re.match(r"^Q(\d+):\s*(\S+)\s*(?:-\s*(.*))?$", line)
            if m:
                n = int(m.group(1))
                if n in key:
                    problems.append((i, "duplicate answer key line for Q%d" % n))
                key[n] = {"letter": m.group(2), "line": i,
                          "reason": (m.group(3) or "").strip()}
            continue
        m = re.match(r"^Q(\d+)\b\s*(?:\(([^)]*)\))?\s*(.*)$", line)
        if m:
            items.append({"num": int(m.group(1)), "line": i,
                          "los": re.findall(r"LO-\d+-\d+", m.group(2) or ""),
                          "options": []})
            continue
        m = re.match(r"^\s*([A-Za-z])\)\s+\S", line)
        if m and items:
            items[-1]["options"].append(m.group(1))
    if len(items) != 6:
        problems.append((1, "quiz has %d items, needs exactly 6" % len(items)))
    if [it["num"] for it in items] != list(range(1, len(items) + 1)):
        problems.append((1, "quiz items are not numbered Q1..Qn in order"))
    for it in items:
        if it["options"] != ["A", "B", "C", "D"]:
            problems.append((it["line"], "Q%d needs options A) to D), found %s"
                            % (it["num"], "".join(it["options"]) or "none")))
    if key_heading is None:
        problems.append((1, "quiz has no Answer key section"))
    for it in items:
        k = key.get(it["num"])
        if k is None:
            problems.append((it["line"], "Q%d has no answer key line" % it["num"]))
        elif k["letter"] not in ("A", "B", "C", "D"):
            problems.append((k["line"], "Q%d key letter %r is not A to D"
                             % (it["num"], k["letter"])))
        elif not k["reason"]:
            problems.append((k["line"], "Q%d key line has no reason" % it["num"]))
    nums = {it["num"] for it in items}
    for n, k in key.items():
        if n not in nums:
            problems.append((k["line"], "answer key line Q%d has no item" % n))
    return items, key, problems


# ---------- the linter ----------

class Linter:
    def __init__(self, course_dir, verbs=None):
        self.dir = course_dir
        self.verbs = verbs if verbs is not None else load_verbs()
        self.findings = []
        self.files = []
        self.coverage = []
        self.grades = {}
        self.lessons = {}      # n -> {"folder", "objectives": [(id, line)]}
        self.quiz_cites = {}   # n -> {lo_id: [Qn]}
        self.lab_cites = {}    # tool id -> [(rel, line)]

    def add(self, fid, sev, rel, line, msg):
        self.findings.append({"id": fid, "severity": sev, "file": rel,
                              "line": line, "message": msg})

    def err(self, fid, rel, line, msg):
        self.add(fid, "error", rel, line, msg)

    def warn(self, fid, rel, line, msg):
        self.add(fid, "warning", rel, line, msg)

    def path(self, rel):
        return os.path.join(self.dir, *rel.split("/"))

    def exists(self, rel):
        return os.path.isfile(self.path(rel))

    # --- run ---
    def run(self):
        self.files = self.collect_files()
        self.check_layout()
        for rel in self.files:
            if rel.endswith(".md"):
                self.check_markdown(rel)
        for n in sorted(self.lessons):
            self.check_lesson_files(n)
        self.check_csv()
        self.check_outline()
        self.build_coverage()
        self.findings.sort(key=lambda f: (f["file"], f["line"], f["id"]))
        return self.findings

    def collect_files(self):
        out = []
        for root, _dirs, names in os.walk(self.dir):
            for name in names:
                if name.endswith((".md", ".csv")):
                    full = os.path.join(root, name)
                    out.append(os.path.relpath(full, self.dir).replace(os.sep, "/"))
        return sorted(out)

    # --- layout (CRS003) ---
    def check_layout(self):
        for rel in TOP_FILES:
            if not self.exists(rel):
                self.err("CRS003", rel, 1, "file is missing from the course layout")
        ldir = os.path.join(self.dir, "lessons")
        names = sorted(os.listdir(ldir)) if os.path.isdir(ldir) else []
        if not names:
            self.err("CRS003", "lessons", 1, "no lesson folders found")
        for name in names:
            m = re.match(r"^L(\d\d)-[a-z0-9-]+$", name)
            if m and os.path.isdir(os.path.join(ldir, name)):
                n = int(m.group(1))
                self.lessons[n] = {"folder": "lessons/" + name, "objectives": []}
                need = ["lesson.md", "quiz.md"] + (["lab.md"] if n in LAB_LESSONS else [])
                for fn in need:
                    if not self.exists("lessons/%s/%s" % (name, fn)):
                        self.err("CRS003", "lessons/%s/%s" % (name, fn), 1,
                                 "file is missing from the course layout")

    # --- checks for every Markdown file ---
    def check_markdown(self, rel):
        lines = read_lines(self.path(rel))
        hdr, body = self.check_header(rel, lines)
        for i, line in enumerate(lines, 1):
            s = re.sub(r"^[-*]\s+", "", line.strip())
            if not (s.startswith("WARNING:") or s.startswith("Out of scope:")):
                m = FORBIDDEN_RE.search(line)
                if m:
                    self.err("CRS014", rel, i, "forbidden term %r" % m.group(1))
            m = CLAIM_RE.search(line)
            if m and not NEGATION_RE.search(line):
                self.err("CRS018", rel, i, "claim word %r outside a negation" % m.group(1))
        grade = round(fk_grade(prose_for_grade(lines, body)), 1)
        self.grades[rel] = grade
        if grade > MAX_GRADE:
            self.warn("CRS019", rel, 1, "reading grade %.1f is above %g" % (grade, MAX_GRADE))
        m = re.match(r"^lessons/L(\d\d)-[^/]+/(lesson|lab|quiz)\.md$", rel)
        if m:
            n, kind = int(m.group(1)), m.group(2)
            self.lessons.setdefault(n, {"folder": rel.rsplit("/", 1)[0], "objectives": []})
            getattr(self, "check_" + kind)(rel, n, lines, hdr)

    def check_header(self, rel, lines):
        hdr, body = parse_header(lines)
        for key in HEADER_KEYS:
            if not hdr.get(key):
                self.err("CRS001", rel, 1, "header key %s is missing or empty" % key)
        if hdr.get("Doc-ID") and not re.match(r"^IMC-\d\d$", hdr["Doc-ID"]):
            self.err("CRS001", rel, 1, "Doc-ID %r is not IMC-nn" % hdr["Doc-ID"])
        if hdr.get("Status") and hdr["Status"] not in STATUSES:
            self.err("CRS001", rel, 1, "Status %r is not draft or reviewed" % hdr["Status"])
        if hdr.get("Hazard-Class") and hdr["Hazard-Class"] not in HAZARDS:
            self.err("CRS001", rel, 1, "Hazard-Class %r is not allowed" % hdr["Hazard-Class"])
        if hdr.get("Status") == "reviewed":
            who = hdr.get("Reviewed-By", "")
            date = hdr.get("Reviewed-Date", "")
            ok_date = True
            try:
                datetime.date.fromisoformat(date)
            except ValueError:
                ok_date = False
            if who.lower() in ("", "none", "n/a") or not ok_date:
                self.err("CRS002", rel, 1, "Status reviewed needs a reviewer name and a YYYY-MM-DD date")
        return hdr, body

    def check_sections(self, rel, secs, required):
        names = [s["name"].lower() for s in secs]
        missing = [r for r in required if r.lower() not in names]
        for r in missing:
            self.err("CRS004", rel, 1, "section %r is missing" % r)
        if not missing:
            seen = [s for s in secs if s["name"].lower() in [r.lower() for r in required]]
            for s, r in zip(seen, required):
                if s["name"].lower() != r.lower():
                    self.err("CRS004", rel, s["line"],
                             "section %r is out of order, expected %r" % (s["name"], r))
                    break
            else:
                if len(seen) != len(required):
                    self.err("CRS004", rel, seen[len(required)]["line"], "duplicate section")
        safety = find_section(secs, "Safety")
        if safety:
            first = next(((n, t) for n, t in safety["body"] if t.strip()), None)
            if first is None:
                self.err("CRS005", rel, safety["line"], "Safety section is empty")
            elif not first[1].strip().startswith(("WARNING:", "CAUTION:")):
                self.err("CRS005", rel, first[0], "first line under Safety must start with WARNING: or CAUTION:")

    # --- lesson.md ---
    def check_lesson(self, rel, n, lines, hdr):
        secs = get_sections(lines)
        self.check_sections(rel, secs, LESSON_SECTIONS)
        sec = find_section(secs, "Learning objectives")
        objs, seen = [], set()
        if sec:
            for ln, text in sec["body"]:
                m = re.match(r"^\s*(?:[-*]\s*)?(LO-(\d+)-(\d+)):\s*(\S+)", text)
                if not m:
                    continue
                oid, nn, k, verb = m.group(1), int(m.group(2)), int(m.group(3)), m.group(4)
                if oid in seen:
                    self.err("CRS010", rel, ln, "objective %s is duplicated" % oid)
                seen.add(oid)
                expect = "LO-%02d-%d" % (n, len(objs) + 1)
                if oid != expect:
                    self.err("CRS010", rel, ln, "objective %s is mis-numbered, expected %s" % (oid, expect))
                if verb.strip(".,;:").lower() not in self.verbs:
                    self.err("CRS010", rel, ln, "objective %s starts with %r, not in verbs.txt" % (oid, verb))
                objs.append((oid, ln))
            if not 3 <= len(objs) <= 5:
                self.err("CRS010", rel, sec["line"], "lesson has %d objectives, needs 3 to 5" % len(objs))
        self.lessons[n]["objectives"] = objs
        self.lessons[n]["has_lesson"] = True
        hours = [(i, int(m.group(1))) for i, l in enumerate(lines, 1)
                 for m in [re.match(r"^Hours:\s*(\d+)\s*$", l)] if m]
        self.lessons[n]["hours"] = hours[0] if hours else None
        if n == 1:
            self.check_lesson_one(rel, lines, secs)

    def check_lesson_one(self, rel, lines, secs):
        text = "\n".join(lines).lower()
        for term in ("lockout", "tagout", "energy isolation"):
            if term not in text:
                self.err("CRS016", rel, 1, "lesson 01 lacks the term %r" % term)
        refs = find_section(secs, "References")
        if not refs or not any(re.search(r"29\s*CFR\s*1910\.147", t) for _, t in refs["body"]):
            self.err("CRS016", rel, 1, "lesson 01 lacks the reference line to the public OSHA rule (29 CFR 1910.147)")
        if not re.search(r"never\s+do\s+lockout\s+tagout\s+on\s+real\s+equipment", text):
            self.err("CRS016", rel, 1, "lesson 01 must say learners never do lockout tagout on real equipment")

    # --- lab.md ---
    def check_lab(self, rel, n, lines, hdr):
        secs = get_sections(lines)
        self.check_sections(rel, secs, LAB_SECTIONS)
        for i, line in enumerate(lines, 1):
            for m in re.finditer(r"\[T-(\d+)\]", line):
                self.lab_cites.setdefault("T-" + m.group(1), []).append((rel, i))
        steps = find_section(secs, "Steps")
        if not steps:
            return
        nums = []
        hazard = hdr.get("Hazard-Class", "")
        for ln, text in steps["body"]:
            m = re.match(r"^\s*(\d+)\.\s+(.*)$", text)
            if not m:
                continue
            nums.append(int(m.group(1)))
            if len(nums) == 1 and not m.group(2).startswith("Safety:"):
                self.err("CRS006", rel, ln, "first step must start with 'Safety:'")
            self.check_limits(rel, ln, text, hazard)
        if not nums:
            self.err("CRS006", rel, steps["line"], "Steps has no numbered steps")
        elif nums != list(range(1, len(nums) + 1)):
            self.err("CRS006", rel, steps["line"], "steps are not consecutive from 1: %s" % nums)

    def check_limits(self, rel, ln, text, hazard):
        if hazard == "low-voltage-dc":
            for m in re.finditer(r"(\d+(?:\.\d+)?)\s*(?:V|volts?|VDC)(?![A-Za-z])", text, re.I):
                if float(m.group(1)) > 24:
                    self.err("CRS015", rel, ln, "step uses %s V, above the 24 V limit" % m.group(1))
        if hazard == "low-pressure-air":
            for m in re.finditer(r"(\d+(?:\.\d+)?)\s*(bar|psi)(?![A-Za-z])", text, re.I):
                limit = 2 if m.group(2).lower() == "bar" else 30
                if float(m.group(1)) > limit:
                    self.err("CRS015", rel, ln, "step uses %s %s, above the 2 bar (30 psi) limit"
                             % (m.group(1), m.group(2)))

    # --- quiz.md ---
    def check_quiz(self, rel, n, lines, hdr):
        items, key, problems = parse_quiz(lines)
        for ln, msg in problems:
            self.err("CRS012", rel, ln, msg)
        cites = {}
        for it in items:
            for lo in it["los"]:
                cites.setdefault(lo, []).append("Q%d" % it["num"])
        self.quiz_cites[n] = cites
        self.lessons[n]["quiz_items"] = items
        letters = [key[it["num"]]["letter"] for it in items
                   if it["num"] in key and key[it["num"]]["letter"] in "ABCD"]
        if len(letters) == 6 and (len(set(letters)) == 1 or set(letters) != set("ABCD")):
            self.warn("CRS013", rel, 1, "answer letters are badly spread: %s" % "".join(letters))

    def check_lesson_files(self, n):
        info = self.lessons[n]
        if not info.get("has_lesson"):
            return
        qrel = info["folder"] + "/quiz.md"
        if not self.exists(qrel):
            return
        ids = {oid for oid, _ in info["objectives"]}
        cites = self.quiz_cites.get(n, {})
        lrel = info["folder"] + "/lesson.md"
        for oid, ln in info["objectives"]:
            if oid not in cites:
                self.err("CRS011", lrel, ln, "objective %s has no quiz item that cites it" % oid)
        for it in info.get("quiz_items", []):
            if not any(lo in ids for lo in it["los"]):
                self.warn("CRS011", qrel, it["line"], "Q%d cites no objective of this lesson" % it["num"])

    # --- CSV (CRS007, CRS008, CRS009) ---
    def check_csv(self):
        rel = "03-tools-and-materials.csv"
        if not self.exists(rel):
            return
        with open(self.path(rel), encoding="utf-8", newline="") as fh:
            reader = csv.reader(fh)
            rows = [(reader.line_num, r) for r in reader]
        if not rows or rows[0][1] != CSV_HEADER:
            self.err("CRS009", rel, 1, "CSV header must be %s" % ",".join(CSV_HEADER))
            return
        ids, nums = {}, []
        for ln, r in rows[1:]:
            if len(r) != 6:
                self.err("CRS009", rel, ln, "row has %d columns, needs 6" % len(r))
                continue
            tid, _name, _spec, qty, note, lessons = [c.strip() for c in r]
            if tid in ids:
                self.err("CRS009", rel, ln, "duplicate tool id %s" % tid)
            ids.setdefault(tid, ln)
            m = re.match(r"^T-(\d{3})$", tid)
            if m:
                nums.append(int(m.group(1)))
            else:
                self.err("CRS009", rel, ln, "tool id %r is not T-nnn" % tid)
            if not note:
                self.err("CRS009", rel, ln, "%s has an empty safety_note" % tid)
            if not (qty.isdigit() and int(qty) > 0):
                self.err("CRS009", rel, ln, "%s has a bad quantity %r" % (tid, qty))
            parts = [p.strip() for p in lessons.split(";")] if lessons else []
            if not parts:
                self.err("CRS009", rel, ln, "%s has no lesson_ids" % tid)
            for p in parts:
                if not p.isdigit() or not self.exists(
                        "%s/lab.md" % self.lessons.get(int(p), {"folder": "none"})["folder"]):
                    self.err("CRS009", rel, ln, "%s lesson_ids names %r, which has no lab" % (tid, p))
        if nums and sorted(set(nums)) != list(range(1, max(nums) + 1)):
            self.err("CRS009", rel, 1, "tool ids have a gap")
        for tid, cites in sorted(self.lab_cites.items()):
            if tid not in ids:
                for lab_rel, ln in cites:
                    self.err("CRS007", lab_rel, ln, "tool %s is not in the CSV" % tid)
        for tid, ln in ids.items():
            if tid not in self.lab_cites:
                self.err("CRS008", rel, ln, "tool %s is not cited in any lab" % tid)

    # --- outline (CRS017, CRS020) ---
    def check_outline(self):
        rel = "00-course-outline.md"
        if not self.exists(rel):
            return
        lines = read_lines(self.path(rel))
        if OUTLINE_STATUS not in [l.strip() for l in lines]:
            self.err("CRS017", rel, 1, "outline lacks the line %r" % OUTLINE_STATUS)
        total = next(((i, int(m.group(1))) for i, l in enumerate(lines, 1)
                      for m in [re.match(r"^Total hours:\s*(\d+)\s*$", l)] if m), None)
        if total is None:
            self.err("CRS020", rel, 1, "outline lacks a 'Total hours:' line")
            return
        s = 0
        for n in sorted(self.lessons):
            h = self.lessons[n].get("hours")
            if h is None:
                if self.lessons[n].get("has_lesson"):
                    self.err("CRS020", self.lessons[n]["folder"] + "/lesson.md", 1,
                             "lesson has no 'Hours:' line")
            else:
                s += h[1]
        if s != total[1]:
            self.err("CRS020", rel, total[0], "lesson hours add up to %d, outline says %d" % (s, total[1]))

    # --- coverage ---
    def build_coverage(self):
        for n in sorted(self.lessons):
            info = self.lessons[n]
            lab = info["folder"] + "/lab.md"
            lab = lab if self.exists(lab) else "none"
            cites = self.quiz_cites.get(n, {})
            for oid, _ln in info["objectives"]:
                self.coverage.append({"objective": oid, "lesson": info["folder"].split("/")[-1],
                                      "lab": lab, "quiz": ", ".join(cites.get(oid, [])) or "none"})

    def report(self):
        out = ["# Coverage report", "", "| Objective | Lesson | Lab | Quiz item |",
               "|---|---|---|---|"]
        for r in self.coverage:
            out.append("| %(objective)s | %(lesson)s | %(lab)s | %(quiz)s |" % r)
        out += ["", "## Readability (Flesch-Kincaid grade, limit %g)" % MAX_GRADE, "",
                "| File | Grade |", "|---|---|"]
        for rel, g in sorted(self.grades.items()):
            out.append("| %s | %.1f |" % (rel, g))
        return "\n".join(out) + "\n"


def lint_course(course_dir, verbs=None):
    linter = Linter(course_dir, verbs)
    linter.run()
    return linter


def main(argv=None):
    ap = argparse.ArgumentParser(prog="courselint.py", description=__doc__.splitlines()[0])
    ap.add_argument("course_dir")
    ap.add_argument("--json", action="store_true", help="print findings as a JSON list")
    ap.add_argument("--strict", action="store_true", help="treat warnings as errors")
    ap.add_argument("--report", metavar="FILE", help="write the coverage table to FILE")
    args = ap.parse_args(argv)  # argparse exits with 2 on usage errors
    if not os.path.isdir(args.course_dir):
        print("error: not a folder: %s" % args.course_dir, file=sys.stderr)
        return 2
    linter = lint_course(args.course_dir)
    findings = linter.findings
    if args.strict:
        for f in findings:
            f["severity"] = "error"
    for rel, grade in sorted(linter.grades.items()):
        print("readability %s grade=%.1f" % (rel, grade), file=sys.stderr)
    errors = sum(f["severity"] == "error" for f in findings)
    warnings = len(findings) - errors
    if args.report:
        with open(args.report, "w", encoding="utf-8", newline="\n") as fh:
            fh.write(linter.report())
    if args.json:
        print(json.dumps(findings, indent=2))
    else:
        for f in findings:
            print("%s:%d %s %s" % (f["file"], f["line"], f["id"], f["message"]))
        print("files=%d findings=%d errors=%d warnings=%d"
              % (len(linter.files), len(findings), errors, warnings))
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
