from __future__ import annotations

from research.lib.benchmark import generate_benchmark, profile_id
from research.lib.catalog_pool import catalog_records
from research.scripts.validate_benchmark import validate, write_hand_check


def test_same_seed_identical():
    a_p, a_q = generate_benchmark(0)
    b_p, b_q = generate_benchmark(0)
    assert [p["profile_id"] for p in a_p] == [p["profile_id"] for p in b_p]
    assert a_p[0]["want_list"][0]["title"] == b_p[0]["want_list"][0]["title"]
    assert a_q[0]["query_id"] == b_q[0]["query_id"]
    c_p, _ = generate_benchmark(1)
    assert a_p[0]["want_list"][0]["title"] != c_p[0]["want_list"][0]["title"] or (
        a_p[3]["want_list"][0]["title"] != c_p[3]["want_list"][0]["title"]
    )


def test_factor_grid_and_sparsity():
    profiles, queries = generate_benchmark(0)
    assert len(profiles) == 48
    assert len(queries) == 240
    zero = [q for q in queries if q["profile_id"].startswith("p_s5_c0p0")]
    assert zero
    assert all(q["abstention_probe"] for q in zero)
    assert all(not q["gold_evidence_ids"] for q in zero)
    rich = [q for q in queries if q["profile_id"] == profile_id(15, 1.0, 0) and not q["abstention_probe"]]
    assert rich
    assert all(q["gold_evidence_ids"] and q["gold_candidates"] for q in rich)


def test_dates_planted_and_staggered():
    profiles, _ = generate_benchmark(0)
    p = profiles[0]
    finishes = [r["finished_at"] for r in p["read_list"]]
    assert all(r["date_source"] == "synthetic_planted" for r in p["read_list"])
    assert len(set(finishes)) >= 2
    years = {f[:4] for f in finishes}
    assert len(years) >= 2 or any("2026" in f and "2020" in "".join(finishes) for f in finishes)


def test_gold_evidence_ids_exist():
    profiles, queries = generate_benchmark(0)
    by_id = {p["profile_id"]: p for p in profiles}
    for q in queries:
        idx = by_id[q["profile_id"]]["evidence_index"]
        for eid in q["gold_evidence_ids"]:
            assert eid in idx
            assert eid.startswith("ev_")


def test_catalog_pool_large_enough():
    assert len(catalog_records()) >= 175


def test_validate_clean(tmp_path):
    from research.lib.benchmark import write_jsonl, schema_document
    import json

    profiles, queries = generate_benchmark(0)
    write_jsonl(tmp_path / "profiles.jsonl", profiles)
    write_jsonl(tmp_path / "queries.jsonl", queries)
    (tmp_path / "schema.json").write_text(json.dumps(schema_document()))
    assert validate(tmp_path) == []
    sample = write_hand_check(tmp_path, queries)
    assert sample.exists()
    text = sample.read_text()
    assert "ok" in text.splitlines()[0]
    assert text.count("\n") >= 40
