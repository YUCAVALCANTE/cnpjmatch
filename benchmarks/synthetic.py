"""Deterministic synthetic workload; not a real-data accuracy evaluation."""

import json
import platform
import time
import tracemalloc

from cnpjmatch import Record, match


def run(size: int = 500) -> None:
    left = [Record(f"L{i}", None, f"Loja Marca{i} Ltda", str(i % 100)) for i in range(size)]
    right = [Record(f"R{i}", None, f"Loja Marca{i}", str(i % 100)) for i in range(size)]
    tracemalloc.start()
    start = time.perf_counter()
    report = match(left, right)
    elapsed = time.perf_counter() - start
    _, peak = tracemalloc.get_traced_memory()
    tracemalloc.stop()
    expected_in_top_k = sum(
        any(c["right_id"] == f"R{int(row['left_id'][1:])}" for c in row["candidates"])
        for row in report["results"]
    )
    print(
        json.dumps(
            {
                "dataset": "synthetic-v1",
                "python": platform.python_version(),
                "platform": platform.platform(),
                "elapsed_seconds": elapsed,
                "peak_python_bytes": peak,
                "expected_fixture_in_top_k": expected_in_top_k,
                "summary": report["summary"],
            },
            indent=2,
        )
    )


if __name__ == "__main__":
    run()
