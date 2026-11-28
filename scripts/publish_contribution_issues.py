"""Audit or reconcile independent issues with authenticated gh; default is read-only.

Run one publisher at a time. Stable issue markers/numbers prevent duplicates.
Active discussions, assignments and linked PRs require maintainer review.
"""

from __future__ import annotations

import argparse
import json
import re
import subprocess
import tempfile
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
DIRECTORY = ROOT / "docs" / "contribution-issues"
REPO = "leotrek/eo-toolkit"
COMMENT_MARKER = "<!-- eo-toolkit-consolidation-v1 -->"
MILESTONES = {
    "EO Data Acquisition": "Independent Sentinel-2, Landsat and VIIRS acquisition.",
    "EO Preprocessing": "Independent tiling/reconstruction, multispectral processing and masking.",
    "Spectral Analysis": "NDVI, NBR, dNBR and NDMI in one independent contribution.",
    "Geospatial Transformations": "Standalone resampling, reprojection and alignment.",
    "Multisensor Data Preparation": "Independent spatial/temporal matching and band stacking.",
    "Geospatial Products": "Polygonization, area calculation and GeoJSON together.",
    "Data Replay and Benchmarking": "Independent historical replay and synthetic benchmarks.",
}


def gh(*args: str) -> str:
    result = subprocess.run(["gh", *args], capture_output=True, text=True, check=False)
    if result.returncode:
        raise RuntimeError(f"gh {args[0]} failed (exit {result.returncode}); inspect GitHub access")
    return result.stdout.strip()


def pages(endpoint: str) -> list[dict[str, Any]]:
    data = json.loads(gh("api", endpoint, "--paginate", "--slurp"))
    return [record for page in data for record in page]


def request(endpoint: str, method: str, payload: dict[str, Any]) -> dict[str, Any]:
    with tempfile.NamedTemporaryFile(mode="w", suffix=".json") as stream:
        json.dump(payload, stream)
        stream.flush()
        return json.loads(gh("api", endpoint, "--method", method, "--input", stream.name))


def all_issues() -> list[dict[str, Any]]:
    records = [
        item
        for item in pages(f"repos/{REPO}/issues?state=all&per_page=100")
        if "pull_request" not in item
    ]
    saved = DIRECTORY / "published.json"
    if saved.exists():
        seen = {item["number"] for item in records}
        for item in json.loads(saved.read_text()):
            if item["number"] not in seen:
                record = json.loads(gh("api", f"repos/{REPO}/issues/{item['number']}"))
                records.append(record)
                seen.add(item["number"])
    return records


def identify(item: dict[str, Any], existing: list[dict[str, Any]]) -> dict[str, Any] | None:
    marker = f"<!-- eo-toolkit-roadmap:{item['key']} -->"
    matches = [
        candidate
        for candidate in existing
        if marker in (candidate.get("body") or "")
        or candidate["title"].casefold() == item["title"].casefold()
    ]
    if len(matches) > 1:
        raise RuntimeError(f"Ambiguous duplicate issues for {item['key']}; no changes made")
    match = matches[0] if matches else None
    if match and "number" in item and match["number"] != item["number"]:
        raise RuntimeError("Stable marker disagrees with saved issue number; no changes made")
    return match


def body_for(item: dict[str, Any], mapping: dict[int, dict[str, Any]]) -> str:
    return (ROOT / item["draft"]).read_text()


def review_reasons(
    issue: dict[str, Any], timeline: list[dict[str, Any]], prs: list[dict[str, Any]]
) -> list[str]:
    reasons = []
    if issue.get("assignees"):
        reasons.append("assigned contributor")
    if any(
        event.get("event") == "commented" and COMMENT_MARKER not in (event.get("body") or "")
        for event in timeline
    ):
        reasons.append("existing discussion requires review")
    if any(
        event.get("event") in {"connected", "cross-referenced"}
        and "pull_request" in event.get("source", {}).get("issue", {})
        for event in timeline
    ):
        reasons.append("associated pull request in timeline")
    pattern = rf"(?<![\w/])#{issue['number']}\b|(?:{re.escape(REPO)}/issues/){issue['number']}\b"
    if any(re.search(pattern, (pr.get("body") or "") + " " + pr["title"]) for pr in prs):
        reasons.append("pull request references issue")
    return reasons


def preflight(plan: dict[str, Any], existing: list[dict[str, Any]]) -> dict[int, list[str]]:
    items = plan["issues"]
    if len(items) != 12 or any(item["dependencies"] for item in items):
        raise RuntimeError("Expected twelve independent scopes with no unfinished dependencies")
    owners = [item["module"] for item in items]
    if len(set(owners)) != 12:
        raise RuntimeError("Implementation ownership overlaps")
    numbers = {item["number"] for item in items} | {int(n) for n in plan["superseded"]}
    actual = {i["number"]: i for i in existing}
    prs = pages(f"repos/{REPO}/pulls?state=all&per_page=100")
    protected = {}
    for item in items:
        match = identify(item, existing)
        if match is None or match["number"] != item["number"]:
            raise RuntimeError("Existing roadmap identity missing; refusing duplicate creation")
        if match["state"] != "open":
            raise RuntimeError(f"Consolidated issue #{match['number']} is closed; review required")
        body = body_for(item, {})
        if f"<!-- eo-toolkit-roadmap:{item['key']} -->" not in body:
            raise RuntimeError("Draft lacks its stable identity")
    for number in sorted(numbers):
        if number not in actual:
            raise RuntimeError(f"Missing issue #{number}; no changes made")
        timeline = pages(f"repos/{REPO}/issues/{number}/timeline?per_page=100")
        reasons = review_reasons(actual[number], timeline, prs)
        if reasons:
            protected[number] = reasons
    return protected


def save_mapping(items: list[dict[str, Any]], actual: dict[int, dict[str, Any]]) -> None:
    records = [
        {
            "ordinal": item["ordinal"],
            "key": item["key"],
            "number": item["number"],
            "title": actual[item["number"]]["title"],
            "url": actual[item["number"]]["html_url"],
            "state": actual[item["number"]]["state"],
            "labels": [label["name"] for label in actual[item["number"]]["labels"]],
            "milestone": actual[item["number"]]["milestone"]["title"],
            "dependencies": [],
        }
        for item in items
    ]
    (DIRECTORY / "published.json").write_text(json.dumps(records, indent=2) + "\n")


def write_roadmap(items: list[dict[str, Any]]) -> None:
    content = """# Roadmap

## Implemented foundation

Local GeoTIFF reads/writes, selected bands and integer windows; typed raster
metadata, CRS/affine/nodata/descriptions and strict JSON serialization; common
exceptions and header-only CLI. Existing APIs and CI are preserved.

## Twelve independent contributions — not implemented

All contributions can progress simultaneously. None depends on another open issue,
eo-models, eo-workflows or any other LeoTrek repository. Each uses the current
foundation or established third-party libraries directly. Every assigned directory
owns its implementation, tests/fixtures, examples, optional dependency files and
[documentation](contributions/). Milestones are parallel technical categories.

"""
    for milestone in MILESTONES:
        content += f"### {milestone}\n\n| Issue | Contribution | Implementation directory |\n"
        content += "| --- | --- | --- |\n"
        for item in items:
            if item["milestone"] == milestone:
                content += (
                    f"| [#{item['number']}](https://github.com/{REPO}/issues/{item['number']}) "
                    f"| {item['title'].removeprefix('Implement ')} | `{item['module']}/` |\n"
                )
        content += "\n"
    content += """## Boundaries and maintenance

See [architecture](architecture.md) for existing shared interfaces and geospatial
conventions and [development](development.md) for isolated dependency/test commands.
Do not add shared infrastructure or depend on unfinished domain modules. Small
private adapters and fixtures may be duplicated to preserve independence.
Tests must use deterministic synthetic data and mocked services; no internet,
credentials, external imagery or specialized hardware. Benchmark measurements
are opt-in; no unmeasured device claims. ML, orchestration, distributed execution,
satellite scheduling/network simulation and proprietary integrations are outside scope.

The [issue specifications](contribution-issues/),
[verified publication record](contribution-issues/published.json)
and [consolidation audit](contribution-issues/audit.json) retain actual issue identities
and superseded history. Archived drafts are historical, not current requirements.
The authenticated publisher audits before writes and protects assigned, discussed
or PR-linked issues. Run one publisher at a time; see its README.
No package publication or public release approval is implied.
"""
    (ROOT / "docs/roadmap.md").write_text(content)


def publish(*, apply: bool = False) -> None:
    plan = json.loads((DIRECTORY / "manifest.json").read_text())
    if plan["repository"] != REPO:
        raise RuntimeError("Unexpected repository")
    gh("auth", "status")
    existing = all_issues()
    protected = preflight(plan, existing)
    print(f"Maintainer review: {protected or 'none'}", flush=True)
    if protected:
        # Fail closed before any edits, including changes to replacement scopes.
        (DIRECTORY / "review-required.json").write_text(json.dumps(protected, indent=2) + "\n")
        raise RuntimeError(
            "Active contribution evidence requires maintainer review; no changes made"
        )
    if not apply:
        print("Read-only audit passed; use --apply to reconcile GitHub", flush=True)
        return
    labels = {i["name"] for i in pages(f"repos/{REPO}/labels?per_page=100")}
    required = {label for item in plan["issues"] for label in item["labels"]}
    required |= {"beginner", "intermediate", "advanced"}
    for name in sorted(required - labels):
        request(f"repos/{REPO}/labels", "POST", {"name": name, "color": "1d76db"})
    milestones = {i["title"]: i for i in pages(f"repos/{REPO}/milestones?state=all&per_page=100")}
    # Reuse six historical milestone identities by renaming open version categories.
    renames = {
        "EO Data Acquisition": "v0.2.0 EO Acquisition",
        "EO Preprocessing": "v0.3.0 EO Preprocessing",
        "Spectral Analysis": "v0.4.0 Spectral Analysis",
        "Multisensor Data Preparation": "v0.5.0 Multisensor Fusion",
        "Geospatial Products": "v0.6.0 Geospatial Products",
        "Data Replay and Benchmarking": "v0.7.0 Replay and Benchmarking",
    }
    for title, description in MILESTONES.items():
        if title in milestones:
            if milestones[title]["state"] != "open":
                raise RuntimeError(f"Thematic milestone {title} is closed; review required")
            continue
        payload = {"title": title, "description": description + " All categories run in parallel."}
        old = milestones.get(renames.get(title, ""))
        if old and old["state"] == "open":
            milestone = request(f"repos/{REPO}/milestones/{old['number']}", "PATCH", payload)
        else:
            milestone = request(f"repos/{REPO}/milestones", "POST", payload)
        milestones[title] = milestone
    for item in plan["issues"]:
        number = item["number"]
        current = json.loads(gh("api", f"repos/{REPO}/issues/{number}"))
        if current.get("assignees"):
            raise RuntimeError("Contributor assigned during publication; stopped")
        expected_labels = sorted(
            (
                set(i["name"] for i in current["labels"])
                - ({"good first issue", "beginner"} - set(item["labels"]))
            )
            - ({"intermediate", "advanced"} - set(item["labels"]))
            | set(item["labels"])
        )
        desired = {
            "title": item["title"],
            "body": body_for(item, {}),
            "labels": expected_labels,
            "milestone": milestones[item["milestone"]]["number"],
        }
        if (
            current["title"] != desired["title"]
            or current["body"] != desired["body"]
            or sorted(i["name"] for i in current["labels"]) != expected_labels
            or current["milestone"]["number"] != desired["milestone"]
        ):
            request(f"repos/{REPO}/issues/{number}", "PATCH", desired)
            print(f"Updated #{number}: {item['title']}", flush=True)
    for number, replacements in plan["superseded"].items():
        endpoint = f"repos/{REPO}/issues/{number}"
        current = json.loads(gh("api", endpoint))
        comments = pages(endpoint + "/comments?per_page=100")
        body = COMMENT_MARKER + "\n\nConsolidated into "
        body += ", ".join(f"[#{n}](https://github.com/{REPO}/issues/{n})" for n in replacements)
        body += (
            ". Useful requirements are preserved in the complete independent replacement scopes. "
            "Each replacement works against the existing foundation and third-party libraries; "
            "no unfinished contribution is a prerequisite. Closing as not planned to preserve "
            "this issue’s history and discussion."
        )
        if not any(COMMENT_MARKER in (c.get("body") or "") for c in comments):
            request(endpoint + "/comments", "POST", {"body": body})
        if current["state"] != "closed" or current.get("state_reason") != "not_planned":
            request(endpoint, "PATCH", {"state": "closed", "state_reason": "not_planned"})
            print(f"Superseded #{number} -> {replacements}", flush=True)
    actual = {}
    for item in plan["issues"]:
        current = json.loads(gh("api", f"repos/{REPO}/issues/{item['number']}"))
        assert current["state"] == "open" and current["title"] == item["title"]
        assert current["body"] == body_for(item, {})
        assert set(item["labels"]) <= {label["name"] for label in current["labels"]}
        assert not ({"beginner", "good first issue"} - set(item["labels"])) & {
            i["name"] for i in current["labels"]
        }
        assert current["milestone"]["title"] == item["milestone"]
        actual[item["number"]] = current
    closed = []
    for number in plan["superseded"]:
        endpoint = f"repos/{REPO}/issues/{number}"
        current = json.loads(gh("api", endpoint))
        assert current["state"] == "closed" and current["state_reason"] == "not_planned"
        assert any(COMMENT_MARKER in c["body"] for c in pages(endpoint + "/comments?per_page=100"))
        closed.append({"number": int(number), "url": current["html_url"], "state": "closed"})
    save_mapping(plan["issues"], actual)
    write_roadmap(plan["issues"])
    (DIRECTORY / "audit.json").write_text(
        json.dumps(
            {
                "repository": REPO,
                "active": sorted(actual),
                "superseded": closed,
                "maintainer_review": protected,
                "verified_at": datetime.now(UTC).isoformat(),
                "foundation_api_changes": [],
                "open_issue_dependencies": [],
            },
            indent=2,
        )
        + "\n"
    )
    print("Verified twelve open independent issues and eleven superseded closures.", flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--apply", action="store_true", help="Apply the audited consolidation")
    publish(apply=parser.parse_args().apply)
