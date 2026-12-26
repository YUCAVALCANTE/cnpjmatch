# CNPJMatch

Evidence-based Brazilian business establishment matching for CSV and Parquet.
Part of the [Open Data Engineering Toolkit](https://github.com/YUCAVALCANTE/open-data-engineering-toolkit).

[![CI](https://github.com/YUCAVALCANTE/cnpjmatch/actions/workflows/ci.yml/badge.svg)](https://github.com/YUCAVALCANTE/cnpjmatch/actions/workflows/ci.yml)
[![PyPI](https://img.shields.io/pypi/v/cnpjmatch)](https://pypi.org/project/cnpjmatch/)

## Install / Instala��o

Python 3.11+. Install following publication:

```bash
pip install cnpjmatch
```

To work from source: `pip install -e ".[dev]"`.

## Quickstart

```python
from cnpjmatch import Record, match

left = [Record("A", None, "Caf� Azul Ltda", "3550308")]
right = [Record("B", None, "Caf� Azul", "3550308")]
report = match(left, right)
assert report["results"][0]["status"] == "review"
print(report["results"][0]["candidates"])
```

```bash
cnpjmatch match cadastro_a.csv cadastro_b.parquet --min-score 0.7 --top-k 5 -o review.json
```

CSV (UTF-8, comma-separated) and Parquet input columns:
| Column | Description |
| --- | --- |
| `id` | Nonempty, unique source-local text ID |
| `cnpj` | Text or null; numeric columns rejected, leading zeros preserved |
| `name` | Legal name, text or null |
| `municipality` | Same consistent identifier across files; prefer IBGE municipality code as text |
| `trade_name` | Optional trade name |

Custom mappings are available via `load_records(path, columns=Columns("ID", "CNPJ", "RAZAO", "IBGE", "FANTASIA"))`. Parquet columns must be text (including dictionary-encoded strings) or null. CSV cannot distinguish an empty field from null; both are considered missing for CNPJ. IDs remain literal.

## Matching policy

- **exact_key**: same checksum-valid CNPJ, unique on both sides, without contradictory municipality or low name similarity; this is key evidence, **not** a verified real-world identity.
- **review**: duplicate valid keys, contradictory exact-key evidence, or fuzzy proposals. Conflicting valid CNPJs are explicitly flagged. Candidates never become automatic confirmations.
- **unmatched**: no candidate passed the blocking/threshold rules. This does not prove that no real match exists.

CNPJ normalization checks numeric and alphanumeric formats and check digits; it does not look up any government registry. It never restores missing leading zeros. Normalized municipality plus at least one shared normalized legal/trade-name token defines the fuzzy block. The score is the maximum across available name pairs of the mean of SequenceMatcher similarity and token Jaccard. Exact valid keys score 1 by rule. Scores are **not probabilities** or calibrated measures of accuracy. A unique exact key with contradictory municipality or name similarity below 0.5 is reviewed instead.

Results contain source-local IDs, key states (valid/invalid/missing), candidate counts, truncation flags, best name pairing, key evidence, municipality agreement, warnings and scores. Ties sort by right ID; results sort by left ID. The report is directional, not a globally optimized one-to-one assignment; a right-side record can appear in multiple results. For fuzzy matching, shared name tokens are required, so typos without a shared token and municipality mismatches may yield no candidates. Exact-key candidates take precedence over fuzzy ones. Default threshold 0.7 and top-k 5 are heuristics, not empirically calibrated.

The CLI writes JSON to stdout or exclusively creates a new report; it refuses to overwrite existing paths. Exit 0 denotes successful computation (including review/unmatched); 2 denotes malformed input or I/O failure. The CLI records source filenames, size and SHA-256 and checks for changes while loading. It does not upload or modify inputs. Reports may contain sensitive source IDs and should be handled with care. All matching occurs locally: no telemetry or external registry requests.

## Portugu�s

CNPJMatch vincula cadastros de estabelecimentos por CNPJ textual ou por candidatos aproximados de raz�o social/nome fantasia. Casos incertos, duplicados e contradit�rios s�o direcionados para revis�o humana. A chave v�lida por d�gito verificador n�o prova exist�ncia cadastral. O score textual n�o representa probabilidade. Prefira c�digo IBGE textual do munic�pio; nomes iguais de munic�pios podem existir em UFs diferentes. A ferramenta n�o for�a correspond�ncia 1:1 e n�o altera os arquivos de entrada.

Documenta��o de decis�es: [docs/decisions.md](docs/decisions.md). Dados de teste e benchmark s�o sint�ticos e n�o constituem avalia��o de acur�cia em cadastros reais.

## Development

```bash
pip install -e ".[dev]"
ruff check .
ruff format --check .
mypy src
pytest -q
python benchmarks/synthetic.py
```

Apache-2.0. CNPJ checksum convention adapted from the author's [ODE-Alfa](https://github.com/YUCAVALCANTE/ode-alfa). See NOTICE.
