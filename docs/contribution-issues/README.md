# Independent contribution issue maintenance

The twelve `*-independent-*.md` specifications describe planned work, not implemented
capabilities. `manifest.json` is authoritative for identities, assigned directories,
labels, thematic milestones and superseded issue mappings. Dependencies must be empty.
`published.json` and `audit.json` record verified GitHub state. `archive/` preserves
the original 23 specifications, manifest and publication record as historical context;
never publish the archived dependency graph.

From a checkout with authenticated GitHub CLI and write permissions:

```bash
python scripts/publish_contribution_issues.py          # read-only audit
python scripts/publish_contribution_issues.py --apply  # reconcile and verify
```

Run only one publisher at a time. The publisher checks all issue identities and all
pull requests, assignees and timeline discussions before mutations. Assigned,
discussed or PR-linked scopes stop the entire operation and produce a review report;
obtain maintainer review and reconcile the plan before continuing. Closed replacement
issues and identity conflicts also stop publication. It never creates duplicate
issues or automatically reopens closed contribution scopes.

Existing issue numbers and stable HTML markers are preserved. Six open version
milestones are renamed in place and the transformations category is added; closed
historical milestones are retained. Thematic milestones are parallel categories.
Unrelated issue labels remain; obsolete difficulty/good-first-issue labels are
removed from expanded scopes. Complete scopes remain intermediate or advanced. Issues #6 and #11 also carry
`beginner` for explicitly documented first-contribution entry steps; the publisher
preserves these intentional labels. They are not classified as `good first issue`.
Existing labels are reused; missing required labels are created.

Superseded issues retain their original bodies/history, receive one marked comment
with replacement links, and close as `not_planned`. A rerun skips identical edits,
comments and closures. Tests cover protected contributors, ambiguous identities,
read-only audit, relabeling, closure and no-write repeated reconciliation. After a
partial network failure, inspect remote state and rerun; do not run concurrent writers.
GitHub cannot provide an atomic transaction across issue edits, so contributors may
arrive during a run; inspect current state before subsequent roadmap maintenance.

Review remote requirements/discussion before overwriting managed issue bodies and
reconcile useful maintainer edits locally. No package is published, repository
visibility changed, or Git commit/push performed by the publisher. Repository source
changes must be reviewed and merged through the normal repository process.

References point to official documentation, standards and the cited scientific
publication. Sources were checked on 2026-11-28; check current provider/product
policies again during implementation. NDVI/NBR USGS pages were verified through
indexed official-source results after direct fetch timeouts; no fabricated links
or hardware measurements are included.
