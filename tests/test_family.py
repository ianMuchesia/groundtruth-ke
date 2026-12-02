from gtke import family

TREES = {"family": "trees", "files": {"trees.json": {}}, "documents": ["SRC_000000000002__Guide.md"]}
BUSES = {"family": "buses", "files": {"stops.csv": {}}, "documents": ["SRC_000000000004__Notes.md"]}


def make(tmp_path):
    for name in ("SRC_000000000001__trees.json", "SRC_000000000002__Guide.md",
                 "SRC_000000000003__stops.csv", "SRC_000000000004__Notes.md"):
        (tmp_path / name).write_text("x", encoding="utf-8")
    return tmp_path


def test_ids_of_a_card(tmp_path):
    assert family.ids_of(TREES, make(tmp_path)) == {"SRC_000000000001", "SRC_000000000002"}


def test_the_card_sharing_most_ids_wins(tmp_path):
    src = make(tmp_path)
    got = family.card_for('["SRC_000000000001", "SRC_000000000002"]', [BUSES, TREES], src)
    assert got["family"] == "trees"


def test_no_shared_id_means_no_card(tmp_path):
    assert family.card_for(["SRC_999999999999"], [BUSES, TREES], make(tmp_path)) is None