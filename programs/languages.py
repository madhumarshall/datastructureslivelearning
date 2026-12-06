from __future__ import annotations

from programs.catalog import PROGRAMS
from programs.java_catalog import JAVA_PROGRAMS
from programs.python_catalog import PYTHON_PROGRAMS


LANGUAGE_LABELS = {
    "cpp": "C++",
    "java": "Java",
    "python": "Python",
}

LANGUAGE_PROGRAMS = {
    "cpp": PROGRAMS,
    "java": JAVA_PROGRAMS,
    "python": PYTHON_PROGRAMS,
}

LANGUAGE_EXTENSIONS = {
    "cpp": "cpp",
    "java": "java",
    "python": "py",
}


def language_program(language: str, structure_id: str) -> str:
    if language not in LANGUAGE_PROGRAMS:
        raise ValueError(f"Unsupported language: {language!r}")
    try:
        return LANGUAGE_PROGRAMS[language][structure_id]
    except KeyError as exc:
        raise ValueError(
            f"No {LANGUAGE_LABELS[language]} program is available for {structure_id!r}"
        ) from exc
