<!--
SYNC IMPACT REPORT
Version change: 1.0.0 → 1.0.1 (PATCH: wording fix, no semantic change)
Modified principles:
  III. User Experience Consistency: the manual check now happens "in the running
    application (browser or desktop)" instead of "in a running browser". The app is
    a native desktop app, so the old wording could not literally be met.
Modified sections:
  Quality Gates: the manual check now happens "in the running application" instead of
    "in a running browser".
Added sections: None
Removed sections: None
Templates requiring follow-up: None. No template refers to the browser wording.
Dependent docs: the interpretation notes in specs/001-uxarray-grid-viewer/plan.md and
  specs/002-point-render-mode/plan.md (Constitution Check III) are no longer needed.
  Removing them is outside this command (see Next Actions).
Follow-up TODOs: None

Previous report (1.0.0, initial ratification): established Principles I–IV and the
Quality Gates, Development Workflow and Governance sections.
-->

# UXarray Viewer Constitution

## Core Principles

### I. Code Quality
Code MUST pass linting and type-checking with zero errors before merge. Functions and
modules MUST be kept small and single-purpose; no dead code, commented-out blocks, or
speculative abstractions may be merged. Naming MUST make intent clear — comments are
reserved for non-obvious rationale (a subtle invariant, a workaround, a hidden
constraint), not restatements of what the code does. Every change MUST go through code
review before merge; the reviewer verifies these standards, not just that the code runs.

**Rationale**: A viewer application accumulates UI and data-handling code quickly;
without enforced quality gates, small shortcuts compound into an unmaintainable
codebase that is expensive to change safely.

### II. Testing Standards (NON-NEGOTIABLE)
Every new feature or bug fix MUST include automated tests (unit and/or integration)
covering both the golden path and relevant edge cases. A bug fix MUST include a test
that fails before the fix and passes after. The full automated test suite MUST pass in
CI before merge; a red suite blocks merge with no exceptions. Test coverage MUST NOT
be reduced by a change without explicit justification in the PR description.

**Rationale**: Regressions in data loading, mesh rendering, or UI state are easy to
introduce and hard to notice by inspection alone; automated tests are the only
reliable guard as the codebase and contributor pool grow.

### III. User Experience Consistency
All user-facing surfaces MUST follow a single, consistent design language: shared
colors, spacing, typography, and interaction patterns across every view. Loading
states, empty states, and error states MUST be handled consistently rather than
ad hoc per component. Any user-facing change MUST be manually exercised in the running
application (browser or desktop) — golden path plus at least one edge case — before
it is reported as done;
type-checks and unit tests verify correctness, not the felt experience of using the
feature. Keyboard navigation and sufficient contrast MUST be considered for new UI.

**Rationale**: A visualization tool lives or dies on whether users trust what they see;
inconsistent interaction patterns or unverified UI changes erode that trust even when
the underlying logic is correct.

### IV. Performance Requirements
Changes that touch data loading, mesh/geometry processing, or the rendering pipeline
MUST be profiled or benchmarked before merge, with before/after numbers included in the
PR description. Interactive views (pan, zoom, layer toggling) MUST remain responsive
under realistic dataset sizes; a change MUST NOT introduce a measurable regression in
load time or frame responsiveness without explicit justification and reviewer sign-off.
Memory usage for large datasets MUST be a stated consideration when adding new data
paths, not an afterthought discovered in production.

**Rationale**: This viewer's core value is making large, complex geoscience datasets
explorable interactively; performance is a correctness property here, not a nice-to-have.

## Quality Gates

Every pull request MUST satisfy all of the following before merge:
- Linting and type-checking pass with zero errors.
- The automated test suite passes in CI, including tests new or updated for this change.
- For any user-facing change: a documented manual verification pass in the running
  application, covering the golden path and at least one edge case.
- For any change touching data loading, geometry processing, or rendering: attached
  before/after benchmark results.

## Development Workflow

- All changes are proposed via pull request; direct commits to the main branch are
  prohibited.
- At least one reviewer MUST approve, confirming compliance with Code Quality, Testing
  Standards, User Experience Consistency, and Performance Requirements before merge.
- Reviewers MUST reject PRs that add unused code, unverified UI changes, or performance-
  sensitive changes without benchmark data.
- Any deviation from these principles MUST be explicitly justified in the PR description;
  unjustified deviations are grounds for rejection.

## Governance

This constitution supersedes any conflicting ad hoc convention or undocumented past
practice. Amendments require: a documented rationale, an update to this file, a version
bump per the policy below, and notice to contributors before the next merge that relies
on the change.

Versioning policy (semantic versioning applied to governance):
- MAJOR: Backward-incompatible governance changes, or removal/redefinition of a
  principle.
- MINOR: A new principle or materially expanded guidance added.
- PATCH: Clarifications, wording, or typo fixes with no semantic change.

Compliance review: every PR and every code review MUST verify compliance with the
principles above. Complexity or deviations MUST be explicitly justified in the PR
description; reviewers MAY reject on constitution grounds alone.

**Version**: 1.0.1 | **Ratified**: 2026-07-30 | **Last Amended**: 2026-12-30
