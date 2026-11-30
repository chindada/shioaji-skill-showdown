"""Shared pytest fixtures: repository paths and official-fixture loading (no test logic here)."""

import json
from pathlib import Path

import pytest


@pytest.fixture
def repo_root():
    """The repository root, the working directory for the real ``python -m`` run."""
    return Path(__file__).resolve().parent.parent


@pytest.fixture
def testdata(repo_root):
    """The ``testdata/`` directory holding the official fixtures and the shared session."""
    return repo_root / "testdata"


@pytest.fixture
def session_path(testdata):
    """The shared 12-line JSONL session fixture (SPEC: Testing Decisions → Fixtures)."""
    return testdata / "session.jsonl"


@pytest.fixture
def load_json(testdata):
    """Return a loader for a JSON fixture in ``testdata/`` by file name."""

    def load(name):
        return json.loads((testdata / name).read_text(encoding="utf-8"))

    return load
