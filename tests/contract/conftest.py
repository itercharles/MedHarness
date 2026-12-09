"""Contract test fixtures: scaffold a DHF from templates for integration tests."""

from pathlib import Path

import pytest

from medharness.scaffold import scaffold_dhf, replace_placeholders


@pytest.fixture
def scaffolded_dhf(tmp_path: Path) -> Path:
    """A fresh scaffolded project per test: several tests edit or break its items."""
    dhf_dir = tmp_path / "starter-dhf"
    scaffold_dhf(dhf_dir)
    replace_placeholders(dhf_dir, "Test Project")
    return dhf_dir
