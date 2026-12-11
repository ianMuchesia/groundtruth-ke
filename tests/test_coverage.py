"""11 Dec: the coverage check's addition is kept only when code accepts it."""
from gtke.coverage import accept

ROW = {"Question": "How many trees, and what share are Tilia?", "Context": ""}
EX = [("SRC_aaaaaaaaaaaa | t.csv, rows", "Tilia 1,200 of 4,800 records, 25%.")]


def test_keeps_an_addition_with_source_numbers():
    assert accept("Tilia is 25% of the 4,800 records.", ["share"], EX, ROW, "There are 4800 trees.")[0]


def test_rejects_invented_numbers_yes_no_nothing_and_repeats():
    assert accept("Tilia is 50% of them.", ["share"], EX, ROW, "x")[0] == ""
    assert accept("No, Tilia is 25%.", ["share"], EX, ROW, "x")[0] == ""
    assert accept("The excerpt does not explicitly state the share.", ["share"], EX, ROW, "x")[0] == ""
    assert accept("There are 4,800 trees recorded.", ["share"], EX, ROW, "There are 4,800 trees recorded in total.")[0] == ""
    assert accept("Tilia is 25%.", [], EX, ROW, "x")[0] == ""
