"""Offline regression coverage for roadmap publication safety."""

import importlib.util
import json
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]


def load_publisher():
    spec = importlib.util.spec_from_file_location(
        "issue_publisher", ROOT / "scripts" / "publish_contribution_issues.py"
    )
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_incomplete_collection_resolves_saved_identity(tmp_path, monkeypatch):
    module = load_publisher()
    (tmp_path / "published.json").write_text(json.dumps([{"number": 42}]))
    monkeypatch.setattr(module, "DIRECTORY", tmp_path)
    monkeypatch.setattr(module, "pages", lambda endpoint: [{"number": 41}])
    calls = []

    def gh(*args):
        calls.append(args)
        return json.dumps({"number": 42})

    monkeypatch.setattr(module, "gh", gh)
    assert [item["number"] for item in module.all_issues()] == [41, 42]
    assert calls == [("api", "repos/leotrek/eo-toolkit/issues/42")]


def test_ambiguous_matches_stop_before_publication():
    module = load_publisher()
    item = {"key": "stable", "title": "A task"}
    candidates = [
        {"number": 1, "title": "A task", "body": ""},
        {"number": 2, "title": "Renamed", "body": "<!-- eo-toolkit-roadmap:stable -->"},
    ]
    with pytest.raises(RuntimeError, match="Ambiguous"):
        module.identify(item, candidates)


def test_fully_reconciled_rerun_performs_no_remote_writes(tmp_path, monkeypatch):
    module = load_publisher()
    source = ROOT / "docs" / "contribution-issues"
    directory = tmp_path / "docs" / "contribution-issues"
    directory.mkdir(parents=True)
    plan = json.loads((source / "manifest.json").read_text())
    (directory / "manifest.json").write_text(json.dumps(plan))
    for item in plan["issues"]:
        (tmp_path / item["draft"]).write_text((ROOT / item["draft"]).read_text())
    monkeypatch.setattr(module, "ROOT", tmp_path)
    monkeypatch.setattr(module, "DIRECTORY", directory)
    # Nonordinal numbers prove dependencies do not assume task number == issue number.
    mapping = {
        item["ordinal"]: {
            "number": item["ordinal"] + 700,
            "html_url": f"https://github.com/leotrek/eo-toolkit/issues/{item['ordinal'] + 700}",
        }
        for item in plan["issues"]
    }
    existing = []
    for item in plan["issues"]:
        existing.append(
            {
                **mapping[item["ordinal"]],
                "title": item["title"],
                "body": module.body_for(item, mapping),
                "labels": [{"name": label} for label in item["labels"]],
                "milestone": {"title": item["milestone"]},
                "assignees": [],
            }
        )
    monkeypatch.setattr(module, "all_issues", lambda: existing)

    def pages(endpoint):
        if "/labels?" in endpoint:
            return [{"name": name} for _, names in module.LABEL_GROUPS.values() for name in names]
        if "/milestones?" in endpoint:
            return [{"title": title} for title in module.MILESTONES]
        raise AssertionError(f"Unexpected endpoint: {endpoint}")

    def gh(*args):
        if args == ("auth", "status"):
            return "authenticated"
        if args == ("repo", "view", module.REPO, "--json", "hasIssuesEnabled"):
            return json.dumps({"hasIssuesEnabled": True})
        raise AssertionError(f"A reconciled rerun must not mutate GitHub: {args}")

    monkeypatch.setattr(module, "pages", pages)
    monkeypatch.setattr(module, "gh", gh)
    module.publish()
    module.publish()
    records = json.loads((directory / "published.json").read_text())
    assert len(records) == 23
    assert records[7]["dependencies"] == [709]
    assert "#709" in (directory / "08-eo-roadmap-08.md").read_text()
    assert "issues/723" in (tmp_path / "docs" / "roadmap.md").read_text()
