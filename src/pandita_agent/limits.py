"""Sizes an installation may outgrow, in one place.

An operator changes one with AGENT_LIMIT_<NAME> in the environment of the API, the worker and the
code broker; each reads it when it starts, and they must agree. Code keeps only the bounds:

- the floor is the size that shipped before a limit could be set, so nothing already saved stops
  validating;
- the ceiling protects one run record (2 MB), which holds a conversation's files, its retained
  requests and a team's intermediate results.

Sandbox output, tool results and model context have their own bounds and are not set here.
"""

import os

BOUNDS = {
    # name: (floor, default, ceiling)
    "CODE_PROJECT_BYTES": (32768, 65536, 131072),  # the source files of one code project
    "RUN_FILE_BYTES": (32768, 65536, 131072),  # one text file kept with a conversation
    "TURN_CHARS": (32768, 65536, 131072),  # one user turn, and what a coded agent returns or asks a model
    "HANDOFF_BYTES": (32768, 131072, 262144),  # request, earlier results and task passed to a team member
}


def read(environ=os.environ):
    values = {}
    for name, (floor, default, ceiling) in BOUNDS.items():
        raw = environ.get("AGENT_LIMIT_" + name, "").strip()
        if not raw:
            values[name] = default
            continue
        if not raw.isascii() or not raw.isdigit() or not floor <= int(raw) <= ceiling:
            raise ValueError(f"AGENT_LIMIT_{name} must be a whole number from {floor} to {ceiling}.")
        values[name] = int(raw)
    return values


LIMITS = read()
CODE_PROJECT_BYTES = LIMITS["CODE_PROJECT_BYTES"]
RUN_FILE_BYTES = LIMITS["RUN_FILE_BYTES"]
TURN_CHARS = LIMITS["TURN_CHARS"]
HANDOFF_BYTES = LIMITS["HANDOFF_BYTES"]
# A request carries the turn or file as JSON, with its command and escaping.
REQUEST_BYTES = 2 * max(TURN_CHARS, RUN_FILE_BYTES)


def kb(size):
    return f"{size // 1024} KB"
