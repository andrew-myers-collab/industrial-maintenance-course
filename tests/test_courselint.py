import contextlib
import io
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools"))
import courselint  # noqa: E402

REAL = os.path.join(ROOT, "course")
BAD = os.path.join(ROOT, "samples", "bad")
L02 = "lessons/L02-hand-tools/lesson.md"
LAB02 = "lessons/L02-hand-tools/lab.md"
L01 = "lessons/L01-shop-safety/lesson.md"
L05 = "lessons/L05-bearings-shafts/lesson.md"
Q05 = "lessons/L05-bearings-shafts/quiz.md"
LAB08 = "lessons/L08-multimeter/lab.md"
CSV = "03-tools-and-materials.csv"


class CourseCase(unittest.TestCase):
    """Copy the real course to a temp folder so a test can break one thing."""

    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.dir = os.path.join(self.tmp, "course")
        shutil.copytree(REAL, self.dir)
        self.addCleanup(shutil.rmtree, self.tmp, True)

    def path(self, rel):
        return os.path.join(self.dir, *rel.split("/"))

    def read(self, rel):
        with open(self.path(rel), encoding="utf-8", newline="") as fh:
            return fh.read()

    def write(self, rel, text):
        with open(self.path(rel), "w", encoding="utf-8", newline="") as fh:
            fh.write(text)

    def edit(self, rel, old, new, count=1):
        text = self.read(rel)
        self.assertIn(old, text, "test setup: text not found")
        self.write(rel, text.replace(old, new, count))

    def drop(self, rel, prefix):
        lines = self.read(rel).split("\n")
        keep = [l for l in lines if not l.startswith(prefix)]
        self.assertNotEqual(len(lines), len(keep), "test setup: line not found")
        self.write(rel, "\n".join(keep))

    def lint(self):
        return courselint.lint_course(self.dir).findings

    def ids(self, severity=None):
        return {f["id"] for f in self.lint() if severity in (None, f["severity"])}

    def msgs(self, fid):
        return [f["message"] for f in self.lint() if f["id"] == fid]


class TestHeaderAndLayout(CourseCase):
    def test_missing_header_key(self):
        self.drop(L02, "Hazard-Class:")
        self.assertIn("CRS001", self.ids())

    def test_empty_header_value(self):
        self.edit(L02, "Revision: A", "Revision: ")
        self.assertIn("CRS001", self.ids())

    def test_reviewed_without_name(self):
        self.edit(L02, "Status: draft", "Status: reviewed")
        self.assertIn("CRS002", self.ids())

    def test_reviewed_with_name_and_date_is_ok(self):
        self.edit(L02, "Status: draft", "Status: reviewed")
        self.edit(L02, "Reviewed-By: none", "Reviewed-By: Pat Example")
        self.edit(L02, "Reviewed-Date: none", "Reviewed-Date: 2026-01-15")
        self.assertEqual(self.ids(), set())

    def test_reviewed_with_bad_date(self):
        self.edit(L02, "Status: draft", "Status: reviewed")
        self.edit(L02, "Reviewed-By: none", "Reviewed-By: Pat Example")
        self.edit(L02, "Reviewed-Date: none", "Reviewed-Date: 2026-13-40")
        self.assertIn("CRS002", self.ids())

    def test_missing_lab_file(self):
        os.remove(self.path(LAB02))
        self.assertIn("CRS003", self.ids())

    def test_missing_quiz_file(self):
        os.remove(self.path(Q05))
        self.assertIn("CRS003", self.ids())

    def test_missing_top_file(self):
        os.remove(self.path("02-glossary.md"))
        self.assertEqual(self.ids(), {"CRS003"})


class TestSectionsAndSafety(CourseCase):
    def test_missing_lesson_section(self):
        self.edit(L02, "## Practice", "## Exercises")
        self.assertIn("CRS004", self.ids())

    def test_lab_sections_out_of_order(self):
        self.edit(LAB02, "## Purpose", "@@")
        self.edit(LAB02, "## Steps", "## Purpose")
        self.edit(LAB02, "@@", "## Steps")
        self.assertIn("CRS004", self.ids())

    def test_safety_must_start_with_warning(self):
        self.edit(L02, "WARNING: Wear safety glasses. Use a tool", "Wear safety glasses. Use a tool")
        self.assertIn("CRS005", self.ids())

    def test_caution_is_accepted(self):
        self.edit(L02, "WARNING: Wear safety glasses. Use a tool", "CAUTION: Wear safety glasses. Use a tool")
        self.assertEqual(self.ids(), set())

    def test_first_lab_step_must_be_safety(self):
        self.edit(LAB02, "1. Safety: Put on", "1. Put on")
        self.assertIn("CRS006", self.ids())

    def test_steps_must_be_consecutive(self):
        self.edit(LAB02, "\n3. ", "\n4. ")
        self.assertIn("CRS006", self.ids())


class TestToolsBothWays(CourseCase):
    def test_lab_cites_unknown_tool(self):
        self.edit(LAB02, "Check that the dial reads zero.", "Check that the dial reads zero. Use [T-099].")
        self.assertIn("CRS007", self.ids())

    def test_csv_tool_not_cited(self):
        text = self.read(CSV).rstrip("\n")
        self.write(CSV, text + "\nT-035,Spare item,test,1,Be careful.,02\n")
        self.assertEqual(self.ids(), {"CRS008"})

    def test_duplicate_tool_id(self):
        self.edit(CSV, "T-002,", "T-001,")
        self.assertTrue(any("duplicate" in m for m in self.msgs("CRS009")))

    def test_gap_in_tool_ids(self):
        self.edit(CSV, "T-034,", "T-036,")
        self.assertTrue(any("gap" in m for m in self.msgs("CRS009")))

    def test_empty_safety_note(self):
        self.edit(CSV, "Edges are sharp. Hold the rule flat on the work.", "")
        self.assertTrue(any("safety_note" in m for m in self.msgs("CRS009")))

    def test_bad_quantity(self):
        self.edit(CSV, ",2,Edges are sharp. Hold the rule", ",zero,Edges are sharp. Hold the rule")
        self.assertTrue(any("quantity" in m for m in self.msgs("CRS009")))

    def test_lesson_id_without_lab(self):
        self.edit(CSV, "Hold the rule flat on the work.,02;06", "Hold the rule flat on the work.,02;07")
        self.assertTrue(any("no lab" in m for m in self.msgs("CRS009")))

    def test_bad_csv_header(self):
        self.edit(CSV, "tool_id,name", "id,name")
        self.assertIn("CRS009", self.ids())

    def test_tools_match_both_ways_in_real_course(self):
        csv_ids = set(re.findall(r"^(T-\d{3}),", self.read(CSV), re.M))
        cited = set()
        for n in (2, 3, 4, 5, 6, 8, 9, 12):
            folder = [d for d in os.listdir(os.path.join(self.dir, "lessons")) if d.startswith("L%02d-" % n)][0]
            cited |= set(re.findall(r"\[(T-\d{3})\]", self.read("lessons/%s/lab.md" % folder)))
        self.assertEqual(csv_ids, cited)


class TestObjectivesAndQuizMap(CourseCase):
    def test_verbs_file_has_20_verbs(self):
        self.assertEqual(len(courselint.load_verbs()), 20)

    def test_duplicate_objective(self):
        self.edit(L05, "LO-05-2: Identify", "LO-05-1: Identify")
        self.assertTrue(any("duplicated" in m for m in self.msgs("CRS010")))

    def test_mis_numbered_objective(self):
        self.edit(L05, "LO-05-3:", "LO-05-7:")
        self.assertTrue(any("mis-numbered" in m for m in self.msgs("CRS010")))

    def test_objective_with_bad_verb(self):
        self.edit(L05, "LO-05-3: Inspect", "LO-05-3: Understand")
        self.assertTrue(any("verbs.txt" in m for m in self.msgs("CRS010")))

    def test_too_few_objectives(self):
        self.drop(L05, "- LO-05-3:")
        self.drop(L05, "- LO-05-4:")
        self.assertTrue(any("needs 3 to 5" in m for m in self.msgs("CRS010")))

    def test_objective_without_quiz_item(self):
        self.edit(Q05, "(LO-05-4)", "(LO-05-1)")
        self.assertEqual(self.ids("error"), {"CRS011"})

    def test_quiz_item_without_objective_is_warning(self):
        self.edit(Q05, "(LO-05-4)", "(LO-99-1)")
        warns = [f for f in self.lint() if f["id"] == "CRS011" and f["severity"] == "warning"]
        self.assertEqual(len(warns), 1)

    def test_coverage_has_40_or_more_rows(self):
        linter = courselint.lint_course(REAL)
        self.assertGreaterEqual(len(linter.coverage), 40)

    def test_every_real_objective_has_a_quiz_item(self):
        linter = courselint.lint_course(REAL)
        self.assertTrue(all(r["quiz"] != "none" for r in linter.coverage))


class TestAnswerKey(CourseCase):
    def test_parse_real_quiz(self):
        items, key, problems = courselint.parse_quiz(self.read(Q05).split("\n"))
        self.assertEqual((len(items), len(key), problems), (6, 6, []))

    def test_key_letter_out_of_range(self):
        self.edit(Q05, "Q1: B -", "Q1: E -")
        self.assertIn("CRS012", self.ids())

    def test_missing_key_line(self):
        self.drop(Q05, "Q6:")
        self.assertIn("CRS012", self.ids())

    def test_missing_option(self):
        self.drop(Q05, "D) ")
        self.assertIn("CRS012", self.ids())

    def test_all_letters_equal_warns(self):
        text = re.sub(r"^(Q\d): [A-D] -", r"\1: A -", self.read(Q05), flags=re.M)
        self.write(Q05, text)
        self.assertEqual(self.ids(), {"CRS013"})

    def test_missing_letter_warns(self):
        letters = iter("AABBCC")
        text = re.sub(r"^(Q\d): [A-D] -", lambda m: "%s: %s -" % (m.group(1), next(letters)),
                      self.read(Q05), flags=re.M)
        self.write(Q05, text)
        self.assertEqual(self.ids(), {"CRS013"})

    def test_quizkey_prints_key(self):
        quiz = os.path.join(REAL, "lessons", "L05-bearings-shafts", "quiz.md")
        r = subprocess.run([sys.executable, os.path.join(ROOT, "tools", "quizkey.py"), quiz],
                           capture_output=True, text=True)
        self.assertEqual((r.returncode, r.stdout.strip()), (0, "1:B 2:C 3:A 4:D 5:A 6:D"))

    def test_quizkey_exit_1_on_bad_quiz(self):
        self.drop(Q05, "Q6:")
        r = subprocess.run([sys.executable, os.path.join(ROOT, "tools", "quizkey.py"), self.path(Q05)],
                           capture_output=True, text=True)
        self.assertEqual(r.returncode, 1)

    def test_quizkey_exit_2_on_usage(self):
        r = subprocess.run([sys.executable, os.path.join(ROOT, "tools", "quizkey.py")],
                           capture_output=True, text=True)
        self.assertEqual(r.returncode, 2)

    def test_quizkey_exit_2_on_missing_file(self):
        r = subprocess.run([sys.executable, os.path.join(ROOT, "tools", "quizkey.py"), self.path("nope.md")],
                           capture_output=True, text=True)
        self.assertEqual(r.returncode, 2)


class TestForbiddenAndLimits(CourseCase):
    def add_key_idea(self, line):
        self.edit(L02, "\n## Worked example", "\n- %s\n\n## Worked example" % line)

    def test_each_forbidden_term_is_an_error(self):
        for word in ["mains", "120 V", "230 V", "240 V", "wall outlet", "breaker panel",
                     "backfeed", "energized", "live circuit"]:
            with self.subTest(word=word):
                self.add_key_idea("Never use the %s." % word)
                self.assertIn("CRS014", self.ids())
                self.drop(L02, "- Never use the")

    def test_forbidden_term_allowed_in_warning_line(self):
        self.edit(L02, "Pull a wrench toward you.", "Pull a wrench toward you.\nWARNING: Never touch the mains.")
        self.assertNotIn("CRS014", self.ids())

    def test_forbidden_term_allowed_after_out_of_scope(self):
        self.add_key_idea("Out of scope: work on mains power.")
        self.assertNotIn("CRS014", self.ids())

    def test_word_boundary_for_mains(self):
        self.add_key_idea("It remains true that a tool must fit.")
        self.assertNotIn("CRS014", self.ids())

    def test_voltage_above_24_in_dc_lab(self):
        self.edit(LAB08, "to 12 V DC.", "to 48 V DC.")
        self.assertEqual(self.ids(), {"CRS015"})

    def test_pressure_above_limit_in_air_lab(self):
        for step, hit in (("Set the regulator to 3 bar.", True), ("Set the regulator to 35 psi.", True),
                          ("Set the regulator to 2 bar (30 psi).", False)):
            with self.subTest(step=step):
                shutil.rmtree(self.dir)
                shutil.copytree(REAL, self.dir)
                self.edit(LAB02, "Hazard-Class: hand-tools", "Hazard-Class: low-pressure-air")
                self.edit(LAB02, "10. Put each tool back in its place.",
                          "10. Put each tool back in its place.\n11. " + step)
                self.assertEqual("CRS015" in self.ids(), hit)

    def test_lesson_one_needs_osha_line(self):
        self.drop(L01, "- 29 CFR 1910.147")
        self.assertIn("CRS016", self.ids())

    def test_lesson_one_needs_never_statement(self):
        self.drop(L01, "- Learners never do lockout tagout")
        self.assertTrue(any("never" in m for m in self.msgs("CRS016")))

    def test_lesson_one_needs_energy_isolation_term(self):
        self.write(L01, self.read(L01).replace("energy isolation", "isolation step").replace("Energy isolation", "Isolation step"))
        self.assertTrue(any("energy isolation" in m for m in self.msgs("CRS016")))


class TestOutlineAndClaims(CourseCase):
    def test_outline_needs_status_line(self):
        self.drop("00-course-outline.md", "Status: not reviewed")
        self.assertIn("CRS017", self.ids())

    def test_claim_word_is_an_error(self):
        self.edit("01-instructor-guide.md", "# Instructor guide", "# Instructor guide\n\nThis course is certified.")
        self.assertIn("CRS018", self.ids())

    def test_negated_claim_word_is_ok(self):
        self.edit("01-instructor-guide.md", "# Instructor guide", "# Instructor guide\n\nThis course is not certified.")
        self.assertNotIn("CRS018", self.ids())

    def test_hours_must_add_up(self):
        self.edit("00-course-outline.md", "Total hours: 24", "Total hours: 22")
        self.assertEqual(self.ids(), {"CRS020"})


class TestReadability(CourseCase):
    def test_short_sentence_score(self):
        self.assertAlmostEqual(courselint.fk_grade("The cat sat on the mat."), -1.45, places=2)

    def test_hard_sentence_score(self):
        # 4 words, 14 syllables, 1 sentence: 0.39*4 + 11.8*14/4 - 15.59
        self.assertAlmostEqual(courselint.fk_grade("Maintenance technicians understand lubrication."), 27.27, places=2)

    def test_hard_file_gets_a_warning(self):
        hard = "\n".join(["Characterization of interdependent organizational responsibilities necessitates comprehensive documentation."] * 8)
        text = self.read("02-glossary.md").split("\n---\n")[0] + "\n---\n\n" + hard + "\n"
        self.write("02-glossary.md", text)
        warns = [f for f in self.lint() if f["id"] == "CRS019"]
        self.assertEqual([f["file"] for f in warns], ["02-glossary.md"])
        self.assertEqual(warns[0]["severity"], "warning")


class TestCli(CourseCase):
    def run_main(self, *args):
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            try:
                code = courselint.main(list(args))
            except SystemExit as e:
                code = e.code
        return code, out.getvalue(), err.getvalue()

    def test_real_course_has_zero_findings(self):
        code, out, _ = self.run_main(REAL)
        self.assertEqual(code, 0)
        self.assertEqual(out.strip(), "files=36 findings=0 errors=0 warnings=0")

    def test_real_course_layout_counts(self):
        linter = courselint.lint_course(REAL)
        names = [os.path.basename(f) for f in linter.files]
        self.assertEqual((names.count("lesson.md"), names.count("quiz.md"), names.count("lab.md")), (12, 12, 8))
        self.assertEqual(len(linter.files), 36)

    def test_exit_1_on_errors_and_output_format(self):
        self.edit(L02, "## Practice", "## Exercises")
        code, out, _ = self.run_main(self.dir)
        self.assertEqual(code, 1)
        self.assertRegex(out, r"lessons/L02-hand-tools/lesson\.md:1 CRS004 .*\nfiles=\d+ findings=1 errors=1 warnings=0")

    def test_exit_2_on_usage(self):
        self.assertEqual(self.run_main()[0], 2)
        self.assertEqual(self.run_main(os.path.join(self.tmp, "nope"))[0], 2)

    def test_json_output(self):
        self.edit(L02, "## Practice", "## Exercises")
        code, out, _ = self.run_main(self.dir, "--json")
        data = json.loads(out)
        self.assertEqual(code, 1)
        self.assertEqual(sorted(data[0]), ["file", "id", "line", "message", "severity"])
        self.assertEqual(data[0]["id"], "CRS004")

    def test_strict_turns_warnings_into_errors(self):
        text = re.sub(r"^(Q\d): [A-D] -", r"\1: A -", self.read(Q05), flags=re.M)
        self.write(Q05, text)
        code, out, _ = self.run_main(self.dir)
        self.assertEqual(code, 0)
        self.assertIn("warnings=1", out)
        code, out, _ = self.run_main(self.dir, "--strict")
        self.assertEqual(code, 1)
        self.assertIn("errors=1 warnings=0", out)

    def test_report_file(self):
        report = os.path.join(self.tmp, "coverage.md")
        code, _, _ = self.run_main(REAL, "--report", report)
        with open(report, encoding="utf-8") as fh:
            text = fh.read()
        self.assertEqual(code, 0)
        self.assertIn("| Objective | Lesson | Lab | Quiz item |", text)
        self.assertGreaterEqual(len(re.findall(r"^\| LO-", text, re.M)), 40)
        self.assertIn("| LO-05-2 | L05-bearings-shafts | lessons/L05-bearings-shafts/lab.md | Q2, Q5 |", text)

    def test_script_runs_as_a_command(self):
        r = subprocess.run([sys.executable, os.path.join(ROOT, "tools", "courselint.py"), REAL],
                           capture_output=True, text=True)
        self.assertEqual(r.returncode, 0)
        self.assertTrue(r.stdout.startswith("files=36"))


class TestBadSamples(unittest.TestCase):
    def test_each_bad_sample_shows_only_its_planted_id(self):
        names = sorted(os.listdir(BAD))
        self.assertEqual(names, ["CRS003", "CRS005", "CRS006", "CRS007", "CRS011",
                                 "CRS012", "CRS014", "CRS015", "CRS016", "CRS020"])
        for name in names:
            with self.subTest(sample=name):
                ids = {f["id"] for f in courselint.lint_course(os.path.join(BAD, name)).findings}
                self.assertEqual(ids, {name})


if __name__ == "__main__":
    unittest.main()
