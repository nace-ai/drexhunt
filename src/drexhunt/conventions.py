"""What the engine shares with its host's conventions, as Intern's own tools have them: the folder a project keeps its
own files in (`intern.names.PROJECT_DIR`), the folders no search reads (`intern.tools.search.SKIP_DIRS`) and the files
that are images (`intern.tools.images.IMAGE_SUFFIXES`). Intern's tests check these stay equal to its own."""

from __future__ import annotations

PROJECT_DIR = ".intern"
SKIP_DIRS = frozenset(
    {".git", "node_modules", ".venv", "venv", "__pycache__", ".mypy_cache", ".pytest_cache", "dist", PROJECT_DIR}
    | {".decision_workspace", ".drex_workspace"}  # the workspace index (and its earlier name): a copy of every text
)
IMAGE_SUFFIXES = frozenset({".png", ".jpg", ".jpeg", ".gif", ".webp", ".bmp", ".tif", ".tiff"})
