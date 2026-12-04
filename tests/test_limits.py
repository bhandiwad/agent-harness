"""Sizes an installation may raise: bounds, and the contracts that read them."""

import json
from uuid import uuid4

import pytest

from pandita_agent import limits
from pandita_agent.agent.code_contracts import CodeProject
from pandita_agent.agent.contracts import Turn, Upload
from pandita_agent.agent.native_tools import write_file


def test_defaults_sit_between_the_shipped_size_and_the_ceiling():
    assert limits.read({}) == {name: default for name, (_, default, _) in limits.BOUNDS.items()}
    assert all(floor <= default <= ceiling for floor, default, ceiling in limits.BOUNDS.values())
    # One request must be able to carry the largest turn or file.
    assert limits.REQUEST_BYTES >= 2 * max(limits.TURN_CHARS, limits.RUN_FILE_BYTES)


def test_an_operator_value_is_used_and_an_empty_one_keeps_the_default():
    values = limits.read({"AGENT_LIMIT_CODE_PROJECT_BYTES": "98304", "AGENT_LIMIT_TURN_CHARS": ""})
    assert values["CODE_PROJECT_BYTES"] == 98304 and values["TURN_CHARS"] == limits.BOUNDS["TURN_CHARS"][1]


@pytest.mark.parametrize("value", ["32767", "131073", "large", "65536.0", "-65536"])
def test_a_value_outside_the_bounds_stops_the_process_from_starting(value):
    with pytest.raises(ValueError, match="AGENT_LIMIT_CODE_PROJECT_BYTES must be a whole number from 32768 to 131072"):
        limits.read({"AGENT_LIMIT_CODE_PROJECT_BYTES": value})


def project(size):
    return json.dumps({"language": "python", "entrypoint": "main.py", "files": {"main.py": "#" * size}})


def test_a_project_a_turn_and_a_file_at_the_limit_are_accepted_and_one_more_is_refused():
    assert limits.CODE_PROJECT_BYTES > 32768  # past the size that shipped
    CodeProject.model_validate_json(project(limits.CODE_PROJECT_BYTES))
    with pytest.raises(ValueError, match="within " + limits.kb(limits.CODE_PROJECT_BYTES)):
        CodeProject.model_validate_json(project(limits.CODE_PROJECT_BYTES + 1))
    command = {"command_id": str(uuid4()), "expected_revision": 1}
    Turn.model_validate_json(json.dumps({**command, "text": "x" * limits.TURN_CHARS}))
    with pytest.raises(ValueError):
        Turn.model_validate_json(json.dumps({**command, "text": "x" * (limits.TURN_CHARS + 1)}))
    Upload.model_validate_json(json.dumps({**command, "path": "notes.txt", "content": "x" * limits.RUN_FILE_BYTES}))
    with pytest.raises(ValueError):
        Upload.model_validate_json(json.dumps({**command, "path": "notes.txt", "content": "x" * (limits.RUN_FILE_BYTES + 1)}))
    state = {}
    assert write_file(state, "notes.txt", "x" * limits.RUN_FILE_BYTES, None)["bytes"] == limits.RUN_FILE_BYTES
    with pytest.raises(ValueError, match="bounded UTF-8 text"):
        write_file(state, "more.txt", "x" * (limits.RUN_FILE_BYTES + 1), None)
