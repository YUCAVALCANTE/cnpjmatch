import pytest

from cnpjmatch import Record, match, normalize_cnpj


@pytest.mark.parametrize(
    "value,expected",
    [
        ("04.252.011/0001-10", ("04252011000110", "valid")),
        ("12.ABC.345/01DE-35", ("12ABC34501DE35", "valid")),
        ("00000000000000", (None, "invalid")),
        ("4252011000110", (None, "invalid")),
        ("04.252.011/0001-11", (None, "invalid")),
        ("\uff11\uff12ABC34501DE35", (None, "invalid")),
        ("", (None, "missing")),
        (None, (None, "missing")),
    ],
)
def test_cnpj(value, expected):
    assert normalize_cnpj(value) == expected


def test_unique_valid_key_and_fuzzy_queue():
    left = [
        Record("a", "04.252.011/0001-10", "Loja A", "3550308"),
        Record("b", None, "Café Azul Ltda", "3550308"),
        Record("c", None, "Café Azul", "3304557"),
    ]
    right = [
        Record("x", "04252011000110", "Loja A", "3550308"),
        Record("y", None, "Nome Legal", "3550308", "Cafe Azul"),
    ]
    result = match(left, right)
    assert result["summary"] == {
        "left_records": 3,
        "right_records": 2,
        "exact_key": 1,
        "review": 1,
        "unmatched": 1,
    }
    assert result["results"][1]["candidates"][0]["name_pair"] == "name:trade_name"
    assert result == match(reversed(left), reversed(right))


def test_duplicate_cnpj_and_truncation():
    key = "04252011000110"
    result = match(
        [Record("a", key, None, None)],
        [Record("b", key, None, None), Record("c", key, None, None)],
        top_k=1,
    )["results"][0]
    assert result["status"] == "review"
    assert result["candidate_count"] == 2
    assert result["truncated"]
    assert result["candidates"][0]["right_id"] == "b"


def test_left_duplicates():
    key = "04252011000110"
    result = match(
        [Record("a", key, None, None), Record("b", key, None, None)],
        [Record("c", key, None, None)],
    )
    assert result["summary"]["review"] == 2


def test_conflicting_identifiers():
    left = [Record("a", "04252011000110", "Café Azul", "3550308")]
    right = [Record("b", "12ABC34501DE35", "Cafe Azul", "3550308")]
    result = match(left, right)["results"][0]
    assert result["status"] == "review"
    assert result["candidates"][0]["cnpj_evidence"] == "different_valid_cnpj"


def test_conflicting_exact_municipality():
    key = "04252011000110"
    result = match(
        [Record("a", key, "Loja", "3550308")],
        [Record("b", key, "Loja", "3304557")],
    )["results"][0]
    assert result["status"] == "review"
    assert result["reason"] == "conflicting_exact_key_evidence"


def test_invalid_key_not_exact():
    result = match(
        [Record("a", "00000000000000", None, None)], [Record("b", "00000000000000", None, None)]
    )
    assert result["summary"]["unmatched"] == 1
    assert result["input_key_states"]["left"]["invalid"] == 1


def test_reject_duplicate_ids_and_numeric_cnpj():
    with pytest.raises(ValueError, match="Duplicate"):
        match([Record("a", None, None, None)] * 2, [])
    with pytest.raises(ValueError, match="text"):
        Record("a", 4252011000110, None, None)


@pytest.mark.parametrize(
    "arguments", [{"top_k": 0}, {"min_score": float("nan")}, {"min_score": 1.1}]
)
def test_invalid_parameters(arguments):
    with pytest.raises(ValueError):
        match([], [], **arguments)


def test_empty_inputs():
    assert match([], [])["results"] == []
    assert match([Record("a", None, "Loja", "3550308")], [])["summary"]["unmatched"] == 1
