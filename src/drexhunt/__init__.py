"""drexhunt: code search by a decision model. A repository is indexed as a tree of cards (folders, groups of files that
import each other, files, and their functions and classes), searched by asking a decision model (System 1) about the
cards one level at a time.

- `drexhunt.locate`: the index and the search.
- `drexhunt.decisions`: the questions, the answers and who answers them (`Decider`).
- `drexhunt.systemone`: a Decider for any `/systemone` endpoint.
- `drexhunt.checks`: what a search is given, checked before any ask.
"""

from importlib.metadata import version

NAME = "drexhunt"
__version__ = version(NAME)
"""The installed distribution's version, from the package manifest (`pyproject.toml`)."""
