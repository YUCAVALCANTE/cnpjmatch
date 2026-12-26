import hashlib
import json

import pyarrow as pa
import pyarrow.parquet as pq
import pytest

from cnpjmatch import Columns, load_records
from cnpjmatch._cli import main


def test_csv_parquet_and_cli(tmp_path):
    csv = tmp_path / "left.csv"
    parquet = tmp_path / "right.parquet"
    out = tmp_path / "report.json"
    data = b"id,cnpj,name,municipality\na,04252011000110,Cafe Azul,3550308\n"
    csv.write_bytes(data)
    pq.write_table(
        pa.table(
            {
                "id": ["b"],
                "cnpj": ["04252011000110"],
                "name": ["Cafe Azul"],
                "municipality": ["3550308"],
            }
        ),
        parquet,
    )
    assert load_records(csv)[0].cnpj == "04252011000110"
    assert main(["match", str(csv), str(parquet), "-o", str(out)]) == 0
    payload = json.loads(out.read_text(encoding="utf-8"))
    assert payload["summary"]["exact_key"] == 1
    assert payload["sources"]["left"]["sha256"] == hashlib.sha256(data).hexdigest()
    assert main(["match", str(csv), str(parquet), "-o", str(out)]) == 2
    assert main(["match", str(csv), str(parquet), "-o", str(csv)]) == 2
    assert csv.read_bytes() == data


def test_reject_numeric_parquet(tmp_path):
    path = tmp_path / "numeric.parquet"
    pq.write_table(
        pa.table(
            {
                "id": ["a"],
                "cnpj": [4252011000110],
                "name": ["A"],
                "municipality": ["1"],
            }
        ),
        path,
    )
    with pytest.raises(ValueError, match="textual"):
        load_records(path)


@pytest.mark.parametrize(
    "content",
    [
        "id,cnpj,name,municipality\na,,Loja\n",
        "id,cnpj,cnpj,name,municipality\na,,,Loja,1\n",
        "id,cnpj,name\na,,Loja\n",
    ],
)
def test_invalid_csv(tmp_path, content):
    path = tmp_path / "input.csv"
    path.write_text(content, encoding="utf-8")
    with pytest.raises(ValueError):
        load_records(path)


def test_custom_columns(tmp_path):
    path = tmp_path / "custom.csv"
    path.write_text("ID,CNPJ,RAZAO,IBGE\na,,Loja,3550308\n", encoding="utf-8")
    records = load_records(path, columns=Columns("ID", "CNPJ", "RAZAO", "IBGE"))
    assert records[0].name == "Loja"
