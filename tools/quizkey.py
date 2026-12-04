#!/usr/bin/env python3
"""Print the answer key of one quiz file as `1:B 2:D ...`.

Usage: python tools/quizkey.py course/lessons/L05-bearings/quiz.md
Exit codes: 0 ok, 1 quiz has defects, 2 usage.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import courselint  # noqa: E402


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    if len(argv) != 1 or not os.path.isfile(argv[0]):
        print("usage: python tools/quizkey.py <quiz.md>", file=sys.stderr)
        return 2
    items, key, problems = courselint.parse_quiz(courselint.read_lines(argv[0]))
    if problems:
        for line, msg in problems:
            print("%s:%d %s" % (argv[0], line, msg), file=sys.stderr)
        return 1
    print(" ".join("%d:%s" % (it["num"], key[it["num"]]["letter"]) for it in items))
    return 0


if __name__ == "__main__":
    sys.exit(main())
