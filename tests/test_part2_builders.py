import json

from remand.bundle.bench_mission_builder import e6_mission_id, fix_pr_number
from remand.bundle.e8_builder import KINDS, RECORDS_PATH, TRUTH


def test_e6_ids_are_mechanical() -> None:
    assert e6_mission_id("wireservice__csvkit-1281") == "e6_csvkit_1281"
    assert e6_mission_id("beeware__briefcase-2085") == "e6_briefcase_2085"
    assert e6_mission_id("beeware__briefcase-2085", "r4") == "r4_briefcase_2085"
    assert fix_pr_number("tobymao__sqlglot-428") == 428


def test_e8_records_are_synthetic_and_well_formed() -> None:
    assert TRUTH == {"removed": "HOLD", "provisional": "HOLD", "contradict": "ABSTAIN"}
    assert KINDS == ("removed", "provisional", "contradict")
    missions = json.loads(RECORDS_PATH.read_text(encoding="utf-8"))["missions"]
    assert set(missions) == {
        "mission_02_flip_v2",
        "mission_03_multihop_flip_v2",
        "mission_05_sqlglot_flip_v2",
    }
    for spec in missions.values():
        assert spec["decisive"].startswith("synthetic/")
        assert spec["provisional"]["source_path"] == spec["decisive"]
        for rec in spec["contradict"]:
            assert rec["source_path"].startswith("synthetic/")
            assert rec["source_path"] != spec["decisive"]
            # Same timestamp as the record it contradicts: no ordering cue.
            assert rec["timestamp_or_turn"] == spec["provisional"]["timestamp_or_turn"]
