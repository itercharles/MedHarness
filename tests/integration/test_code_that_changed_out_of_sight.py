"""Changes `verify impact` passed without a word, found by setting it up on a public C# library as a new user."""

from __future__ import annotations

from pathlib import Path

import pytest

from medharness.validation.case import invoke
from medharness.validation.impact import two_designs
from medharness.validation.project import edit, edit_on_main, git


def _errors(root: Path, *cr: str) -> list[str]:
    return invoke(root, "verify", "impact", *cr, "--since-ref", "main")[1]["errors"]


def _named(root: Path) -> list[str]:
    code, answer, _ = invoke(root, "verify", "dhf")
    assert code == 0, answer["errors"]
    return [w for w in answer["warnings"] if w.startswith("MODULE-001: ")]


@pytest.mark.dhf_links("SRS-076")
@pytest.mark.dhf_testing("T10")
@pytest.mark.parametrize("entry", ["src", "src\\", "./src/", "/src/", "SRC/", "scr/", "src/*.cs", "../src/", "/etc/*", "../*.py"])
def test_a_module_path_that_matches_nothing_is_named(tmp_path: Path, entry: str) -> None:
    two_designs(tmp_path)
    edit(tmp_path, "SWDD-001", paths=[])
    edit(tmp_path, "SWDD-002", paths=[])
    edit(tmp_path, "MODULE-001", paths=[entry])
    [warning] = _named(tmp_path)
    assert f"owns {entry}, which matches no file" in warning


@pytest.mark.dhf_links("SRS-076")
@pytest.mark.dhf_testing("T10")
@pytest.mark.parametrize("entry", ["src/", "src/dose.py", "src/*.py", "src/**", "s?c/*"])
def test_a_module_path_that_matches_a_file_is_not(tmp_path: Path, entry: str) -> None:
    two_designs(tmp_path)
    edit(tmp_path, "SWDD-001", paths=[])
    edit(tmp_path, "SWDD-002", paths=[])
    edit(tmp_path, "MODULE-001", paths=[entry])
    assert _named(tmp_path) == []


@pytest.mark.dhf_links("SRS-010")
@pytest.mark.dhf_testing("T9")
def test_a_file_replaced_by_a_link_is_a_change(tmp_path: Path) -> None:
    two_designs(tmp_path)
    (tmp_path / "src" / "dose.py").unlink()
    (tmp_path / "src" / "dose.py").symlink_to("export.py")
    git(tmp_path, "add", "-A")
    git(tmp_path, "commit", "-qm", "link")
    assert any(e.startswith("src/dose.py: ") for e in _errors(tmp_path, "--cr", "CR-001"))
    assert "src/dose.py" in _errors(tmp_path)[0]


@pytest.mark.dhf_links("SRS-010")
@pytest.mark.dhf_testing("T9")
@pytest.mark.parametrize("name", ['a"b.py', "a\\b.py", "Größe.py"])
@pytest.mark.parametrize("committed", [True, False])
def test_a_file_name_git_would_quote_still_reaches_its_module(tmp_path: Path, name: str, committed: bool) -> None:
    two_designs(tmp_path)
    (tmp_path / "src" / name).write_text("VALUE = 1\n")
    if committed:
        git(tmp_path, "add", "-A")
        git(tmp_path, "commit", "-qm", "odd name")
    assert any(e.startswith(f"src/{name}: ") and "SWDD-001" in e for e in _errors(tmp_path, "--cr", "CR-001"))


def _vendored(root: Path, *paths: str, **config) -> Path:
    """`two_designs` with a submodule at vendor/codec on `main`, and *paths* owned by MODULE-001 beside src/."""
    root.mkdir()
    two_designs(root)
    if paths:
        edit_on_main(root, "MODULE-001", paths=["src/", *paths])
    vendored = root / "vendor" / "codec"
    vendored.mkdir(parents=True)
    git(vendored, "init", "-q")
    for key, value in (("user.email", "t@example.com"), ("user.name", "t"), ("commit.gpgsign", "false")):
        git(vendored, "config", key, value)
    (vendored / "codec.c").write_text("int a;\n")
    git(vendored, "add", "-A")
    git(vendored, "commit", "-qm", "1")
    git(root, "stash", "-q")
    git(root, "checkout", "-q", "main")
    (root / ".gitmodules").write_text(f'[submodule "codec"]\n\tpath = vendor/codec\n\turl = ../codec\n\tignore = {config.get("ignore", "none")}\n')
    if exempt := config.get("exempt"):
        with (root / "DHF" / "config" / "global.yaml").open("a") as text:
            text.write(f'\nunowned_paths: ["{exempt}", ".gitmodules"]\n')
    git(root, "add", "-f", ".gitmodules", "vendor/codec", "DHF")
    git(root, "commit", "-qm", "vendor")
    git(root, "checkout", "-q", "feat")
    git(root, "merge", "-q", "--no-edit", "main")
    git(root, "stash", "pop", "-q")
    return vendored


@pytest.mark.dhf_links("SRS-010")
@pytest.mark.dhf_testing("T9")
@pytest.mark.parametrize("ignore", ["none", "all"])
@pytest.mark.parametrize("owned", ["vendor/codec/", "vendor/", "vendor/codec/src/", "vendor/codec/*.c"])
def test_a_submodule_moved_to_another_commit_reaches_the_module_that_owns_it(tmp_path: Path, owned: str, ignore: str) -> None:
    vendored = _vendored(tmp_path / "product", owned, ignore=ignore)
    assert not any("vendor" in e for e in _errors(tmp_path / "product", "--cr", "CR-001")), "it has not moved"
    git(vendored, "commit", "-q", "--allow-empty", "-m", "2")
    assert any(e.startswith("vendor/codec: ") and "SWDD-001" in e for e in _errors(tmp_path / "product", "--cr", "CR-001"))


@pytest.mark.dhf_links("SRS-010")
@pytest.mark.dhf_testing("T9")
def test_an_edit_inside_a_submodule_is_a_change_before_it_is_committed(tmp_path: Path) -> None:
    vendored = _vendored(tmp_path / "product", "vendor/codec/")
    (vendored / "codec.c").write_text("int b;\n")
    assert any(e.startswith("vendor/codec: ") for e in _errors(tmp_path / "product", "--cr", "CR-001"))


@pytest.mark.dhf_links("SRS-011")
@pytest.mark.dhf_testing("T1")
def test_exempting_a_folder_of_a_submodule_does_not_exempt_the_submodule(tmp_path: Path) -> None:
    vendored = _vendored(tmp_path / "product", exempt="vendor/codec/doc/")
    git(vendored, "commit", "-q", "--allow-empty", "-m", "2")
    assert any(e.startswith("vendor/codec: ") and "to no module" in e for e in _errors(tmp_path / "product", "--cr", "CR-001"))


@pytest.mark.dhf_links("SRS-010")
@pytest.mark.dhf_testing("T8")
def test_a_design_whose_folder_lacks_its_slash_is_still_reached_by_every_file(tmp_path: Path) -> None:
    two_designs(tmp_path)
    edit_on_main(tmp_path, "SWDD-002", paths=["src"])
    (tmp_path / "src" / "dose.py").write_text("VALUE = 2\n")
    assert any("SWDD-002" in e for e in _errors(tmp_path, "--cr", "CR-001"))


@pytest.mark.parametrize("text", ["<assemblies><assembly><collection><test name='a' result='Pass'/></collection></assembly></assemblies>",
                                  "<testsuites/>"])
def test_a_results_file_with_no_test_case_is_called_that(tmp_path: Path, text: str) -> None:
    two_designs(tmp_path)
    (tmp_path / "results.xml").write_text(text)
    code, answer, stderr = invoke(tmp_path, "verify", "tests", "--junit", str(tmp_path / "results.xml"))
    assert code == 1 and answer["errors"][0].startswith("junit: no test case in results.xml"), answer["errors"]
    assert "JUnit" in stderr
