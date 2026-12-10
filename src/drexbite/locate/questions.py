"""What System 1 is asked at each level of a walk, by what is searched: code (`decision_code`: where a question's
subject lives) and documents (`decision_files`: what a question needs)."""

from __future__ import annotations

from drexbite.locate.search import Questions

#: The questions ask for the place where the subject lives (defined, done, or would be changed), not for files
#: that would help: with "would someone need to open this file?", the tests that exercise a feature scored 0.8-0.9
#: and crowded the implementation out. No folder is excluded and nothing ranks last.
CODE = Questions(
    node=(
        "Is the place the question asks about (where its subject is defined, done, or would be changed) inside "
        "the folder or group of files shown as [{id}]?"
    ),
    file=(
        "Is the file shown as [{id}] where the question's subject lives (defined, done, or would be changed), "
        "rather than a file that merely uses, references or tests it?"
    ),
    chunk="Is the part shown as [{id}] where the question's subject lives (defined, done, or would be changed)?",
    leaf="Is this text the place the question asks about (where its subject is defined, done, or would be changed)?",
    compare=(
        "Which one of these files is where the question's subject lives (defined, done, or would be changed), "
        "rather than one that merely uses, references or tests it?"
    ),
)


OFFICE = Questions(
    node=(
        "Does the folder or group of files shown as [{id}] hold something the question needs: a file it is "
        "about, works on, or would change?"
    ),
    file=(
        "Is the file shown as [{id}] one the question needs: a file it is about, works on, or would change (not "
        "one that merely mentions, calls or tests that)?"
    ),
    chunk="Is the part shown as [{id}] something the question needs: what it is about, works on, or would change?",
    leaf="Is this text something the question needs: what it is about, works on, or would change?",
    compare=(
        "Which one of these files does the question need most: the one it is about, works on, or would change (not "
        "one that merely mentions, calls or tests that)?"
    ),
)
