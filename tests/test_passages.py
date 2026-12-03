import json

from gtke import passages

CARD = {"documents": ["SRC_000000000001__Guide.md", "SRC_000000000002__meta.json"]}


def make(tmp_path):
    (tmp_path / "SRC_000000000001__Guide.md").write_text(
        "# Rules\n\nThe files are historic. They are not a census; count records.\n", encoding="utf-8")
    (tmp_path / "SRC_000000000002__meta.json").write_text(json.dumps({"result": {
        "notes": "Only a partial representation.", "id": "abc", "owner_org": "6f614fbd-3e03-4494-a3d8-e7cf27ee5662",
        "license_url": "http://x", "issued": "2024-04-30", "num_tags": 13}}), encoding="utf-8")
    return passages.passages(CARD, tmp_path)


def test_sentences_get_numbers_and_lines(tmp_path):
    ps = make(tmp_path)
    # headings ('Rules') are dropped; a break needs a capital letter after it, so 'census; count' stays one passage
    assert [p["text"] for p in ps[:2]] == ["The files are historic.", "They are not a census; count records."]
    assert ps[0]["where"] == "line 3" and ps[0]["source"] == "SRC_000000000001__Guide.md"
    assert [p["n"] for p in ps] == list(range(1, len(ps) + 1))


def test_metadata_keeps_text_fields_not_machine_ones(tmp_path):
    meta = [p for p in make(tmp_path) if p["source"].endswith(".json")]
    assert [p["text"] for p in meta] == ["notes: Only a partial representation.", "issued: 2024-04-30"]
    assert meta[0]["where"] == "field notes"


def test_numbered_view(tmp_path):
    assert passages.numbered(make(tmp_path)[:2]) == "[1] The files are historic.\n[2] They are not a census; count records."