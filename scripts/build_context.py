"""Rebuild the standalone context comparison from public data only."""

import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PUBLIC = ROOT / "data/public"
raw = (PUBLIC / "analysis/prereg/prereg6-e11b-ladder/ladder.json").read_bytes()
if (
    hashlib.sha256(raw).hexdigest()
    != "d689842811beaaf7bf7e02ea66bf1227f01197e840f9a66db9beaf9b10d32bb1"
):
    raise ValueError("Recorded calls changed. Recheck the case descriptions.")
comparison = (PUBLIC / "analysis/prereg/prereg6-e11a/part6.json").read_bytes()
if (
    hashlib.sha256(comparison).hexdigest()
    != "66337caf81910e3c40fee74dbf608279e421fc264cd34f15f02d9c5fe0f08ec3"
):
    raise ValueError("Retrieval results changed. Recheck the comparison.")
fields = ("ground_truth", "s_full_correct", "b1_correct", "b2_bm25_correct")
missions = [{key: row[key] for key in fields} for row in json.loads(comparison)["missions"]]
data = {}
for c in json.loads(raw)["cells"]:
    runset = data.setdefault(c["mission_id"], {}).setdefault(c["rung_label"].split()[0], {})
    runset[c["condition"]] = [
        {
            k: r[k]
            for k in (
                "verdict",
                "expected_verdict",
                "raw_correct",
                "strict_correct",
                "citations_valid",
                "citations_out_of_prompt",
                "latency_ms",
                "prompt_tokens",
                "headline_finding",
            )
        }
        for r in c["runs"]
    ]


def source_map(mission):
    manifest = json.loads((PUBLIC / "missions" / mission / "manifest.json").read_text())
    conflict = mission.endswith("contradict")
    trace = mission.replace("__contradict", "__hold")
    cols = json.loads((ROOT / f"web/public/traces/bundle__{trace}.json").read_text())["records"]
    records = {
        k: (p, s, n)
        for k, p, s, n in zip(
            cols["record_id"], cols["source_path"], cols["start_token"], cols["tokens"], strict=True
        )
    }
    layers = list(manifest["layer_unique_tokens"].values())
    assert sum(layers) == manifest["unique_tokens_total"]
    if conflict:
        # The conflict adds a second ruling before the first. Derive offsets from the sibling map.
        delta = sum(layers) - sum(cols["tokens"])
        assert delta == 157
        pos = records["L1-0153"][1]
        records = {k: (p, s + delta if s >= pos else s, n) for k, (p, s, n) in records.items()}
        records["L1-0154"] = records["L1-0153"]
        records["L1-0153"] = ("synthetic/decisions/DR-ALDER-2.md", pos, delta)
    ids = (
        ["L1-0153"] + (["L1-0154"] if conflict else []) + ["L2-4318", "L2-4331", "L2-4353"]
        if mission.startswith("e10")
        else ["L2-0410", "L2-0411", "L2-0412"]
    )
    return {
        "id": mission,
        "count": manifest["total_records"],
        "layers": layers,
        "points": [[k, *records[k]] for k in ids],
        "sizes": data[mission],
    }


cases = [
    source_map(name)
    for name in (
        "e10_briefcase_1785__hold",
        "e10_briefcase_1785__contradict",
        "mission_03_multihop_flip_v2",
    )
]
trial = (PUBLIC / "trial.html").read_text()
fonts = trial.split("<style>", 1)[1].split(":root {", 1)[0]
assert fonts.count("@font-face") == 4
page = (
    (ROOT / "scripts/context.template.html")
    .read_text()
    .replace("/*fonts*/", fonts)
    .replace("__SEARCH__", json.dumps(missions).replace("<", "\\u003c"))
    .replace("__DATA__", json.dumps(cases).replace("<", "\\u003c"))
)
(PUBLIC / "context.html").write_text(page)
