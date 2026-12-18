"""Read pinned public reports and compare with ADEBench, without requesting a rank."""
from pathlib import Path
import hashlib
import json
import statistics
import subprocess
import sys

UPSTREAM = "02784f2b66ee4b1632850fd0142fa6c64c5ccaac"
PROVIDER = "aeb81a1e6021219d57b400f06710dee8f674cbd5"


def read(path):
    return json.loads(path.read_bytes())


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main(upstream, adapter):
    revision = subprocess.check_output(["git", "-C", upstream, "rev-parse", "HEAD"], text=True)
    assert revision.strip() == UPSTREAM
    subprocess.run(["git", "-C", upstream, "diff", "--exit-code", "HEAD", "--quiet"], check=True)
    sys.path.insert(0, str(upstream.resolve()))
    from adebench import site
    rows = site.board_rows(site.loaded())
    core = adapter / "examples/ai_memory_book_report"
    search = core / "document_search"
    provenance = read(core / "provenance.json")
    ext = read(search / "plan.json")
    for meta in (provenance, ext):
        assert meta["provider_commit"] == PROVIDER and meta["upstream_commit"] == UPSTREAM
        plan = meta.get("reproduction", meta)
        for group in ("candidate_sources", "public_inputs", "upstream_sources"):
            for path, expected in plan[group].items():
                assert digest(adapter / path) == expected
                if group != "candidate_sources":
                    assert digest(upstream / path) == expected
    assert len(provenance["report_files"]) == 12
    for row in provenance["report_files"]:
        assert digest(adapter / row["file"]) == row["sha256"]
    hashes = read(search / "report_hashes.json")
    assert len(hashes) == 12
    for path, expected in hashes.items():
        assert digest(search / path) == expected

    result = {"upstream": UPSTREAM, "provider": PROVIDER, "official_ranking": None,
              "core_plan_sha256": provenance["reproduction_plan_sha256"],
              "search_plan_sha256": read(search / "preflight.json")["plan_sha256"]}
    for plan, key in ((provenance["reproduction"], "core_plan_sha256"), (ext, "search_plan_sha256")):
        assert hashlib.sha256(json.dumps(plan, sort_keys=True).encode()).hexdigest() == result[key]
    for name, key, folder, expected_hash in (
            ("quick", "dq", "runs", "0f9a4640dc"),
            ("public2", "d", "runs_public2", "a57efdf692")):
        score_key = "core_mean" if name == "quick" else "p2_core"
        runs_key = "runs" if name == "quick" else "p2_runs"
        scored = [r for r in rows if r[score_key] is not None]
        assert all(r[key]["config"]["cases_hash"] == expected_hash for r in scored)
        comparable = [r for r in scored if site.core(r[key])[1] == 55]
        leader = max(comparable, key=lambda r: r[score_key])
        published = site.measures(leader[key])
        measured = {"core": [], "with_file_search": [], "mean_chars": [], "mean_position": []}
        for base, weight in ((core, 55), (search, 65)):
            reports = sorted((base / folder).glob("*.json"))
            assert len(reports) == 3
            for i, report in enumerate(reports):
                data = read(report)
                assert data["config"]["cases_hash"] == expected_hash
                assert data["measured_weight"] == weight
                assert not data["counts"]["ERROR"] and not data["counts"]["SKIP"]
                assert site.core(data)[1:] == (55, [])
                score = site.core(data)[0]
                if weight == 55:
                    measured["mean_chars"].append(site.measures(data)["chars"])
                    measured["mean_position"].append(site.measures(data)["position"])
                    measured["core"].append(score)
                else:
                    assert measured["core"][i] == score
                    measured["with_file_search"].append(data["total"])
        result[name] = dict(
            ranking_metric=name == "quick", cases_hash=expected_hash,
            scored_configurations=len(scored), scored_projects=len({r["repo"] for r in scored}),
            complete_core_configurations=len(comparable),
            complete_core_projects=len({r["repo"] for r in comparable}),
            missing_results=len(rows) - len(scored),
            best_published_core=leader[score_key], best_project=leader["name"],
            published_builds=leader[runs_key], published_reference_chars=published["chars"],
            published_reference_position=published["position"], local_public=measured,
            difference_points=round(statistics.mean(measured["core"]) - leader[score_key], 1),
        )
    print(json.dumps(result, sort_keys=True, indent=2))


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Run without -O so assertions are active.")
    main(*(Path(x) for x in sys.argv[1:]))
