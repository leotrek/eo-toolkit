"""Reconcile the approved contribution roadmap using authenticated gh.

Run from any directory: python scripts/publish_contribution_issues.py
Sequential runs are idempotent. Do not run concurrent publishers: GitHub issue
creation has no atomic uniqueness key. No assignees or package publication.
"""

from __future__ import annotations

import json
import re
import subprocess
import tempfile
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
DIRECTORY = ROOT / "docs" / "contribution-issues"
REPO = "leotrek/eo-toolkit"

LABEL_GROUPS = {
    "Contribution type": (
        "a2eeef",
        ["enhancement", "good first issue", "help wanted", "documentation", "testing"],
    ),
    "Technical area": (
        "1d76db",
        [
            "acquisition",
            "preprocessing",
            "spectral-indices",
            "data-fusion",
            "postprocessing",
            "geospatial",
            "benchmark",
            "simulation",
            "validation",
        ],
    ),
    "Domain": (
        "0e8a16",
        [
            "earth-observation",
            "wildfire",
            "sentinel-2",
            "landsat",
            "optical",
            "thermal",
            "edge-computing",
            "space-computing",
        ],
    ),
    "Difficulty": ("fbca04", ["beginner", "intermediate", "advanced"]),
}
MILESTONES = {
    "v0.2.0 EO Acquisition": "STAC discovery; Sentinel-2, VIIRS and Landsat acquisition.",
    "v0.3.0 EO Preprocessing": "Bounded raster preparation, grids and validity.",
    "v0.4.0 Spectral Analysis": "NDVI, NBR, dNBR and NDMI with documented radiometric assumptions.",
    "v0.5.0 Multisensor Fusion": "Spatial/temporal matching and raster stacking.",
    "v0.6.0 Geospatial Products": "Tile reconstruction, polygonization, area and GeoJSON.",
    "v0.7.0 Replay and Benchmarking": "Offline replay and reproducible benchmarks.",
}


def gh(*args: str) -> str:
    result = subprocess.run(["gh", *args], capture_output=True, text=True, check=False)
    if result.returncode:
        # gh may echo credential-bearing URLs. Keep diagnostics limited to the operation.
        raise RuntimeError(
            f"gh {args[0]} operation failed (exit {result.returncode}); inspect GitHub access"
        )
    return result.stdout.strip()


def pages(endpoint: str) -> list[dict[str, Any]]:
    data = json.loads(gh("api", endpoint, "--paginate", "--slurp"))
    return [record for page in data for record in page]


def all_issues() -> list[dict[str, Any]]:
    records = [
        item
        for item in pages(f"repos/{REPO}/issues?state=all&per_page=100")
        if "pull_request" not in item
    ]
    # A just-created issue may temporarily be absent from the collection endpoint.
    # Resolve saved identities directly before deciding that anything is missing.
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
        raise RuntimeError(
            f"Ambiguous duplicate issues for {item['key']}; resolve before publishing"
        )
    return matches[0] if matches else None


def body_for(item: dict[str, Any], mapping: dict[int, dict[str, Any]]) -> str:
    body = (ROOT / item["draft"]).read_text()
    lines = []
    for ordinal, reason in item["dependencies"]:
        if ordinal in mapping:
            dependency = mapping[ordinal]
            lines.append(f"- #{dependency['number']} — {reason}")
        else:
            lines.append(f"- Roadmap task {ordinal} (issue link pending publication) — {reason}")
    if not lines:
        lines.append(
            "- No prerequisite roadmap issue; build on the existing foundation. "
            "Related capabilities may be integrated later without blocking this contribution."
        )
    return re.sub(
        r"(?s)(## Dependencies\n\n).*?(\n\n## Out of scope)",
        lambda match: match[1] + "\n".join(lines) + match[2],
        body,
    )


def issue_body_file(body: str) -> str:
    # NamedTemporaryFile is closed before gh reads it on all supported platforms.
    with tempfile.NamedTemporaryFile(mode="w", suffix=".md", delete=False) as stream:
        stream.write(body)
        return stream.name


def publish() -> None:
    plan = json.loads((DIRECTORY / "manifest.json").read_text())
    assert plan["repository"] == REPO
    items = plan["issues"]
    assert len(items) == 23
    gh("auth", "status")
    repo = json.loads(gh("repo", "view", REPO, "--json", "hasIssuesEnabled"))
    if not repo["hasIssuesEnabled"]:
        raise RuntimeError("Repository issues are disabled; no changes made")
    existing = all_issues()
    # Detect all ambiguous matches before any mutation.
    for item in items:
        identify(item, existing)
    labels = {label["name"] for label in pages(f"repos/{REPO}/labels?per_page=100")}
    milestones = {
        milestone["title"]: milestone
        for milestone in pages(f"repos/{REPO}/milestones?state=all&per_page=100")
    }
    for group, (color, names) in LABEL_GROUPS.items():
        for name in names:
            if name not in labels:
                gh(
                    "label",
                    "create",
                    name,
                    "--repo",
                    REPO,
                    "--color",
                    color,
                    "--description",
                    f"{group}: {name}",
                )
                labels.add(name)
                print(f"Created label: {name}", flush=True)
    for title, description in MILESTONES.items():
        if title not in milestones:
            milestones[title] = json.loads(
                gh(
                    "api",
                    f"repos/{REPO}/milestones",
                    "--method",
                    "POST",
                    "-f",
                    f"title={title}",
                    "-f",
                    f"description={description}",
                )
            )
            print(f"Created milestone: {title}", flush=True)
    mapping: dict[int, dict[str, Any]] = {}
    for item in items:
        match = identify(item, existing)
        if match:
            mapping[item["ordinal"]] = match
    for item in items:
        if item["ordinal"] in mapping:
            print(f"Reusing #{mapping[item['ordinal']]['number']}: {item['title']}", flush=True)
            continue
        filename = issue_body_file(body_for(item, mapping))
        try:
            url = gh(
                "issue",
                "create",
                "--repo",
                REPO,
                "--title",
                item["title"],
                "--body-file",
                filename,
                "--label",
                ",".join(item["labels"]),
                "--milestone",
                item["milestone"],
            )
        finally:
            Path(filename).unlink(missing_ok=True)
        number = int(url.rsplit("/", 1)[1])
        record = {
            "number": number,
            "html_url": url,
            "title": item["title"],
            "body": body_for(item, mapping),
        }
        mapping[item["ordinal"]] = record
        existing.append(record)
        save_mapping(items, mapping)
        print(f"Created #{number}: {url}", flush=True)
    # Re-read remote state; edit each issue only when desired fields differ.
    actual = {item["number"]: item for item in all_issues()}
    for item in items:
        number = mapping[item["ordinal"]]["number"]
        current = actual[number]
        body = body_for(item, mapping)
        missing_labels = set(item["labels"]) - {label["name"] for label in current["labels"]}
        milestone = current.get("milestone")
        if (
            current.get("body") != body
            or missing_labels
            or not milestone
            or milestone["title"] != item["milestone"]
        ):
            filename = issue_body_file(body)
            args = [
                "issue",
                "edit",
                str(number),
                "--repo",
                REPO,
                "--body-file",
                filename,
                "--milestone",
                item["milestone"],
            ]
            if missing_labels:
                args.extend(["--add-label", ",".join(sorted(missing_labels))])
            try:
                gh(*args)
            finally:
                Path(filename).unlink(missing_ok=True)
            print(f"Updated dependencies/metadata: #{number}", flush=True)
        (ROOT / item["draft"]).write_text(body)
    # Verify all fields and issue uniqueness against fresh remote responses.
    fresh = all_issues()
    for item in items:
        current = identify(item, fresh)
        assert current is not None
        assert current["number"] == mapping[item["ordinal"]]["number"]
        assert current["title"] == item["title"]
        assert current["body"] == body_for(item, mapping)
        assert set(item["labels"]) <= {label["name"] for label in current["labels"]}
        assert current["milestone"]["title"] == item["milestone"]
        assert not current["assignees"]
    assert set(name for _, names in LABEL_GROUPS.values() for name in names) <= {
        label["name"] for label in pages(f"repos/{REPO}/labels?per_page=100")
    }
    assert set(MILESTONES) <= {
        milestone["title"] for milestone in pages(f"repos/{REPO}/milestones?state=all&per_page=100")
    }
    save_mapping(items, mapping)
    write_roadmap(items, mapping)
    print(
        "Verified all 23 issues, required labels, milestones and dependency references.", flush=True
    )


def save_mapping(items: list[dict[str, Any]], mapping: dict[int, dict[str, Any]]) -> None:
    records = []
    for item in items:
        if item["ordinal"] not in mapping:
            continue
        remote = mapping[item["ordinal"]]
        records.append(
            {
                "ordinal": item["ordinal"],
                "key": item["key"],
                "number": remote["number"],
                "title": item["title"],
                "url": remote["html_url"],
                "labels": item["labels"],
                "milestone": item["milestone"],
                "dependencies": [
                    mapping[ordinal]["number"]
                    for ordinal, _ in item["dependencies"]
                    if ordinal in mapping
                ],
            }
        )
    (DIRECTORY / "published.json").write_text(json.dumps(records, indent=2) + "\n")


def write_roadmap(items: list[dict[str, Any]], mapping: dict[int, dict[str, Any]]) -> None:
    content = """# Roadmap

## Implemented foundation

Local GeoTIFF I/O, selected bands and integer windows; typed raster metadata;
header-only CLI inspection; synthetic tests; packaging and quality checks.

## Contribution roadmap — not implemented

The issues below describe future public contribution work. An issue link does not
mean the capability has been implemented. Dependencies are prerequisites for the
scope described in each issue; some kernels can be developed before their
integration dependencies. Milestones group capabilities, not delivery dates or a
strict chronological implementation order (cloud masking needs resampling within
the same milestone). No contributors are assigned.

"""
    for milestone in MILESTONES:
        content += (
            f"### {milestone}\n\n| Issue | Contribution | Dependencies |\n| --- | --- | --- |\n"
        )
        for item in items:
            if item["milestone"] != milestone:
                continue
            record = mapping[item["ordinal"]]
            dependencies = (
                ", ".join(
                    f"[#{mapping[ordinal]['number']}]({mapping[ordinal]['html_url']})"
                    for ordinal, _ in item["dependencies"]
                )
                or "None"
            )
            content += (
                f"| [#{record['number']}]({record['html_url']}) | "
                f"{item['title']} | {dependencies} |\n"
            )
        content += "\n"
    content += """## Contribution standards and scope

Every capability needs public API types, deterministic offline tests, usage/API
documentation, dependency review and source attribution. Preserve geospatial
metadata and nodata, avoid unnecessary allocations and document memory limits.
Keep ARM64/AMD64 portability and constrained hardware in mind without claiming
untested device support. Follow [CONTRIBUTING.md](../CONTRIBUTING.md).

Wildfire motivates the initial use case; APIs should remain useful for flood,
maritime and vegetation applications. Orchestration, training frameworks,
distributed runtimes and satellite scheduling remain outside this roadmap.
Public release requires LeoTrek AI GmbH approval; no automatic PyPI publishing.

## Roadmap maintenance

Individual issue bodies and their manifest are in [contribution-issues/](contribution-issues/).
[Published records](contribution-issues/published.json) store actual issue numbers,
URLs, labels, milestones and dependencies. The
[publisher](../scripts/publish_contribution_issues.py) checks all open and closed
issues by stable marker and exact title, preserves existing labels, creates only
missing labels/milestones/issues, and reconciles bodies/dependencies. Run one
publisher at a time with authenticated `gh`; see the maintenance README before
rerunning, since marked issue descriptions are managed by these drafts.
"""
    (ROOT / "docs" / "roadmap.md").write_text(content)


if __name__ == "__main__":
    publish()
