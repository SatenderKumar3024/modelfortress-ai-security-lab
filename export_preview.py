"""Export a public, recorded analytics preview; do not publish signing material."""
import copy
import json
import os
import shutil
from pathlib import Path
from fortress import ROOT, build, verify_release, predict, dataset, FEATURES, canonical

def export(source, target):
    source, target = Path(source), Path(target)
    if not (source / "report.json").exists():
        build(source)
    report = json.loads((source / "report.json").read_text())
    anchors = json.loads((source / "private/anchors.json").read_text())
    bundles = {v: json.loads((source / filename).read_text()) for v, filename in (("1.0","baseline.json"),("1.1","candidate.json"))}
    tests = {}
    for scenario in ("approved","tamper","wrong_signer","evidence"):
        candidate = copy.deepcopy(bundles["1.1"])
        pinned = dict(anchors)
        if scenario == "tamper":
            candidate["model"]["coef"][0] += .01
        elif scenario == "wrong_signer":
            pinned["signer"] = "00"*32
        elif scenario == "evidence":
            candidate["report"]["candidate"]["clean"]["ap"] = 0
        tests[scenario] = verify_release(candidate, pinned)
    assert not any(tests[s]["allowed"] for s in ("tamper","wrong_signer","evidence"))
    inference = {}
    row, _ = dataset(3000, 1)
    for version, bundle in bundles.items():
        if verify_release(bundle, anchors)["allowed"]:
            inference[version] = {"version": version, "score": float(predict(bundle["model"], row)[0]), "features": dict(zip(FEATURES,row[0].tolist()))}
    report["preview"] = {"mode": "recorded", "commit": os.environ.get("GITHUB_SHA","local"), "tests": tests, "inference": inference, "rollback": verify_release(bundles["1.0"], anchors)}
    target.mkdir(parents=True, exist_ok=True)
    shutil.copy2(ROOT / "site/index.html", target / "index.html")
    (target / "report.json").write_bytes(canonical(report))
    (target / "release.json").write_bytes(canonical({"commit": report["preview"]["commit"],"mode":"recorded"}))
    (target / ".nojekyll").touch()
    return report

if __name__ == "__main__":
    export(ROOT / "build", ROOT / "public-preview")
