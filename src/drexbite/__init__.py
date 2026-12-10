"""drexbite: code search by a decision model. A repository is indexed as a tree of cards (folders, groups of files that
import each other, files, and their functions and classes), searched by asking a decision model (System 1) about the
cards one level at a time.

- `drexbite.locate`: the index and the search.
- `drexbite.decisions`: the questions, the answers and who answers them (`Decider`).
- `drexbite.systemone`: a Decider for any `/systemone` endpoint.
- `drexbite.checks`: what a search is given, checked before any ask.
"""

from importlib.metadata import version

NAME = "drexbite"
__version__ = version(NAME)
"""The installed distribution's version, from the package manifest (`pyproject.toml`)."""
