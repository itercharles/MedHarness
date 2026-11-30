"""A key the engine no longer reads is ignored, not rejected.

`allowed_parents` was replaced by `required_traceability` and is no longer a
field; a doc type file written before that still loads,
and `unknown_config_keys` names the key.
"""

from dhfkit.models.config import DocTypeConfig, unknown_config_keys


def test_allowed_parents_is_ignored() -> None:
    doc_type = DocTypeConfig(code="SRS", name="SRS", prefix="SRS-", allowed_parents=["SYS"])
    assert doc_type.code == "SRS"
    assert not hasattr(doc_type, "allowed_parents")


def test_a_retired_key_is_listed_as_unknown(tmp_path) -> None:
    (tmp_path / "doc_types").mkdir()
    (tmp_path / "doc_types" / "srs.yaml").write_text(
        "code: SRS\nname: SRS\nprefix: SRS-\nallowed_parents: [SYS]\n")
    assert unknown_config_keys(tmp_path) == [("doc_types/srs.yaml", "allowed_parents")]
