# Workflow cleanup
Apply changed workflow files at repository root, retaining existing filenames. No workflow deletion is required.

Scheduled production: USA financial acquisition (00:17/06:17/12:17/18:17 UTC), Global/India (02:47/08:47/14:47/20:47 UTC plus Saturday full backfill at 04:43), investment intelligence (11:43 daily), coverage audit (Monday 09:37). Standalone fundamental calculations become manual-only; retain for diagnostics because the integrated engine is not feature-equivalent. Remove acquisition on source pushes; CI remains separate. Legacy MongoDB and maintenance workflows stay manual and are labeled. Nested india/.github/workflows are not active GitHub workflows in this repository and are untouched.

Schedules are staggered, not dependency guarantees: long jobs may overlap. Existing concurrency groups retained to avoid GitHub pending-run replacement across unrelated pipelines. No new permissions or database changes. Investment workflow now tests the entire investment package and uploads evidence even on failure.

Validation: parsed all 12 YAML files locally; no live Actions execution or actionlint validation. Based on uploaded repository and later patches, not verified remote HEAD. Compare current files before applying, especially global.yml. Existing schedules may differ remotely.
