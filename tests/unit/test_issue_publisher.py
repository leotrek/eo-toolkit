"""Offline regression coverage for roadmap publication safety."""

import copy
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


@pytest.mark.parametrize(
    ("issue", "timeline", "prs"),
    [
        ({"assignees": [{"login": "contributor"}]}, [], []),
        ({}, [{"event": "commented", "body": "I am working on this"}], []),
        ({}, [{"event": "cross-referenced", "source": {"issue": {"pull_request": {}}}}], []),
        ({}, [], [{"title": "Implementation", "body": "Related to #2"}]),
        ({}, [], [{"title": "Fix", "body": "https://github.com/leotrek/eo-toolkit/issues/2"}]),
    ],
)
def test_active_contribution_evidence_is_protected(issue, timeline, prs):
    assert load_publisher().review_reasons({"number": 2, **issue}, timeline, prs)


def test_consolidation_comment_is_safe_on_rerun():
    module = load_publisher()
    assert not module.review_reasons(
        {"number": 2}, [{"event": "commented", "body": module.COMMENT_MARKER}], []
    )
    assert not module.review_reasons({"number": 2}, [], [{"title": "Fix #23", "body": ""}])


@pytest.fixture
def remote(tmp_path, monkeypatch):
    module = load_publisher()
    directory = tmp_path / "docs/contribution-issues"
    directory.mkdir(parents=True)
    plan = json.loads((ROOT / "docs/contribution-issues/manifest.json").read_text())
    (directory / "manifest.json").write_text(json.dumps(plan))
    for item in plan["issues"]:
        (tmp_path / item["draft"]).write_text((ROOT / item["draft"]).read_text())
    monkeypatch.setattr(module, "ROOT", tmp_path)
    monkeypatch.setattr(module, "DIRECTORY", directory)
    milestones = [
        {"number": n, "title": title, "state": "open"}
        for n, title in enumerate(module.MILESTONES, 1)
    ]
    by_milestone = {m["title"]: m for m in milestones}
    issues = {
        i["number"]: {
            "number": i["number"],
            "html_url": f"https://github.com/leotrek/eo-toolkit/issues/{i['number']}",
            "title": i["title"],
            "body": module.body_for(i, {}),
            "labels": [{"name": label} for label in i["labels"]],
            "milestone": by_milestone[i["milestone"]],
            "assignees": [],
            "state": "open",
        }
        for i in plan["issues"]
    }
    comments = {}
    for n in plan["superseded"]:
        number = int(n)
        issues[number] = {
            "number": number,
            "html_url": f"https://github.com/leotrek/eo-toolkit/issues/{n}",
            "title": "Old scope",
            "body": "Original history",
            "assignees": [],
            "state": "closed",
            "state_reason": "not_planned",
        }
        comments[number] = [{"body": module.COMMENT_MARKER}]
    timeline = {}
    writes = []
    labels = {label for i in plan["issues"] for label in i["labels"]} | {
        "🟢 beginner",
        "🟡 intermediate",
        "🔴 advanced",
    }

    def pages(endpoint):
        if "/pulls?" in endpoint:
            return []
        if "/labels?" in endpoint:
            return [{"name": label} for label in labels]
        if "/milestones?" in endpoint:
            return copy.deepcopy(milestones)
        if "/timeline?" in endpoint or "/comments?" in endpoint:
            number = int(endpoint.split("/")[-2])
            return copy.deepcopy(
                (timeline if "/timeline?" in endpoint else comments).get(number, [])
            )
        raise AssertionError(endpoint)

    def gh(*args):
        if args == ("auth", "status"):
            return "authenticated"
        if args[0] == "api" and "/issues/" in args[1]:
            return json.dumps(issues[int(args[1].rsplit("/", 1)[1])])
        raise AssertionError(args)

    def request(endpoint, method, payload):
        writes.append((endpoint, method, payload))
        parts = endpoint.split("/")
        number = int(parts[-2] if parts[-1] == "comments" else parts[-1])
        if parts[-1] == "comments":
            comments.setdefault(number, []).append(payload)
            return payload
        issue = issues[number]
        issue.update(payload)
        if "labels" in payload:
            issue["labels"] = [{"name": label} for label in payload["labels"]]
        if "milestone" in payload:
            issue["milestone"] = next(m for m in milestones if m["number"] == payload["milestone"])
        return copy.deepcopy(issue)

    monkeypatch.setattr(module, "pages", pages)
    monkeypatch.setattr(module, "gh", gh)
    monkeypatch.setattr(module, "request", request)
    monkeypatch.setattr(module, "all_issues", lambda: copy.deepcopy(list(issues.values())))
    return module, issues, comments, timeline, writes


def test_fully_reconciled_rerun_performs_no_remote_writes(remote):
    module, _, _, _, writes = remote
    module.publish(apply=True)
    module.publish(apply=True)
    assert writes == []
    records = json.loads((module.DIRECTORY / "published.json").read_text())
    assert len(records) == 12 and all(i["dependencies"] == [] for i in records)


def test_title_update_closure_and_relabel_are_idempotent(remote):
    module, issues, comments, _, writes = remote
    issues[2]["title"] = "Old acquisition title"
    issues[6]["labels"].extend([{"name": "beginner"}, {"name": "good first issue"}])
    issues[7]["state"] = "open"
    comments[7] = []
    module.publish(apply=True)
    assert issues[2]["title"] == "Implement Sentinel-2 data acquisition"
    assert "good first issue" not in {i["name"] for i in issues[6]["labels"]}
    assert "🟢 beginner" in {i["name"] for i in issues[6]["labels"]}
    assert "intermediate" not in {i["name"] for i in issues[6]["labels"]}
    assert issues[7]["state"] == "closed" and issues[7]["state_reason"] == "not_planned"
    assert issues[7]["body"] == "Original history"
    assert len(comments[7]) == 1
    count = len(writes)
    module.publish(apply=True)
    assert len(writes) == count


def test_protected_issue_stops_before_any_write(remote):
    module, _, _, timeline, writes = remote
    timeline[7] = [{"event": "commented", "body": "Working on normalization"}]
    with pytest.raises(RuntimeError, match="maintainer review"):
        module.publish(apply=True)
    assert writes == []


def test_default_is_read_only(remote):
    module, issues, _, _, writes = remote
    issues[2]["title"] = "Needs update"
    module.publish()
    assert writes == [] and issues[2]["title"] == "Needs update"


def test_manifest_has_bounded_labels_and_all_difficulties():
    plan = json.loads((ROOT / "docs/contribution-issues/manifest.json").read_text())
    levels = {"🟢 beginner", "🟡 intermediate", "🔴 advanced"}
    found = set()
    for issue in plan["issues"]:
        labels = set(issue["labels"])
        assert len(labels) == len(issue["labels"]) <= 5
        assert len(labels & levels) == 1
        assert not labels & {"beginner", "intermediate", "advanced"}
        found |= labels & levels
    assert found == levels
