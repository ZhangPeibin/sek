# Mudi source inventory

Source ZhangPeibin/mudi at 0063ee45580d4e8575f79067fa90c96bf337debf (MIT).
Target SEK at 5345b7c2a436e2592789e3d63feafda3db28c939.
These are candidate extractions. A target names a responsibility, not permission to copy an entire file.
Retain the upstream copyright notice when moving source.

## Synthetic observation cases

Only Codex CLI is in scope. Use tests/fixtures/observations/expected.json for rollout-shared.jsonl.

| Case | Input transformation | Expected result |
|---|---|---|
| F01 | Empty directory then empty files | No observed rows |
| F02 | Read the rollout | One matching row with one compaction |
| F03 | Read first three lines then append remainder | Full result equals F02 |
| F04 | Replace each file with its first three lines | Codex uncached input 10 output 4, no compactions |
| F05 | Fail enumeration for one root after F02 | Mark coverage partial, preserve inaccessible rows as stale |
| F06 | Remove one file after F02 and finish complete scan | No rows remain |
| F07 | Two candidate processes for the same session or reused PID | No confirmed association or control |
| F08 | Restart after deleting the disposable index | Same observation as F02 |

## File disposition

| Upstream file | Target or disposition | Verification |
|---|---|---|
| `Cargo.toml` | Reuse SEK Python package and entry point | M02 Python integration, M03 isolation |
| `models/catalog.json` | src/sek/runtime/ (Python behavior only) | M04 F02–F06, F08 |
| `skills/mudi-handoff/SKILL.md` | src/sek/runtime/ (Python behavior only) | M10 worker and artifact lifecycle |
| `src/adapters/config.rs` | src/sek/runtime/ (Python behavior only) | M03 F01–F07 |
| `src/adapters/handoff.rs` | src/sek/runtime/ (Python behavior only) | M10 worker and artifact lifecycle |
| `src/adapters/handoff_worker.rs` | src/sek/runtime/ (Python behavior only) | M10 worker and artifact lifecycle |
| `src/adapters/macos/clipboard.rs` | Keep SEK UI and platform boundaries, exclude upstream UI | M05 terminal regression |
| `src/adapters/macos/mod.rs` | src/sek/runtime/ (Python behavior only) | M03 F01–F07 |
| `src/adapters/macos/notification.rs` | Keep SEK UI and platform boundaries, exclude upstream UI | M05 terminal regression |
| `src/adapters/managed_session/evidence.rs` | src/sek/runtime/ (Python behavior only) | M09 identity and restart |
| `src/adapters/managed_session/mod.rs` | src/sek/runtime/ (Python behavior only) | M09 identity and restart |
| `src/adapters/managed_session/provider_runtime.rs` | src/sek/runtime/ (Python behavior only) | M09 identity and restart |
| `src/adapters/mod.rs` | Reuse SEK Python package and entry point | M02 Python integration, M03 isolation |
| `src/adapters/models.rs` | src/sek/runtime/ (Python behavior only) | M04 F02–F06, F08 |
| `src/adapters/observation.rs` | src/sek/runtime/ (Python behavior only) | M03 F01–F07 |
| `src/adapters/persistence/index/mod.rs` | src/sek/runtime/ (Python behavior only) | M04 F02–F06, F08 |
| `src/adapters/persistence/mod.rs` | Reuse SEK Python package and entry point | M02 Python integration, M03 isolation |
| `src/adapters/persistence/session_metadata.rs` | src/sek/runtime/ (Python behavior only) | M09 ownership, M11 snapshot round trip |
| `src/adapters/persistence/state/bindings.rs` | src/sek/runtime/ (Python behavior only) | M09 ownership, M11 snapshot round trip |
| `src/adapters/persistence/state/managed_sessions.rs` | src/sek/runtime/ (Python behavior only) | M09 ownership, M11 snapshot round trip |
| `src/adapters/persistence/state/mod.rs` | src/sek/runtime/ (Python behavior only) | M09 ownership, M11 snapshot round trip |
| `src/adapters/persistence/tasks.rs` | src/sek/runtime/ (Python behavior only) | M10 worker and artifact lifecycle |
| `src/adapters/project.rs` | src/sek/runtime/ (Python behavior only) | M03 F01–F07 |
| `src/adapters/providers/claude.rs` | src/sek/runtime/ (Python behavior only) | M03 F01–F07 |
| `src/adapters/providers/codex.rs` | src/sek/runtime/ (Python behavior only) | M03 F01–F07 |
| `src/adapters/providers/mod.rs` | src/sek/runtime/ (Python behavior only) | M03 F01–F07 |
| `src/adapters/providers/state.rs` | src/sek/runtime/ (Python behavior only) | M03 F01–F07 |
| `src/adapters/refresh.rs` | Separate observation from mutations before reuse | M03 no writes, M09 reconciliation |
| `src/adapters/skills/handoff.rs` | src/sek/runtime/ (Python behavior only) | M10 worker and artifact lifecycle |
| `src/adapters/skills/mod.rs` | src/sek/runtime/ (Python behavior only) | M10 worker and artifact lifecycle |
| `src/adapters/successor.rs` | src/sek/runtime/ (Python behavior only) | M10 worker and artifact lifecycle |
| `src/adapters/system/mod.rs` | src/sek/runtime/ (Python behavior only) | M03 F01–F07 |
| `src/adapters/system/process.rs` | src/sek/runtime/ (Python behavior only) | M03 F01–F07 |
| `src/adapters/system/terminal_macos.rs` | Keep SEK UI and platform boundaries, exclude upstream UI | M05 terminal regression |
| `src/adapters/system/tmux.rs` | src/sek/runtime/ (Python behavior only) | M09 identity and restart |
| `src/application/alerts.rs` | src/sek/tui/ (behavior only) | M05 display |
| `src/application/attention.rs` | src/sek/tui/ (behavior only) | M05 display |
| `src/application/clipboard.rs` | Keep SEK UI and platform boundaries, exclude upstream UI | M05 terminal regression |
| `src/application/handlers.rs` | Keep SEK UI and platform boundaries, exclude upstream UI | M05 terminal regression |
| `src/application/handoff/application.rs` | src/sek/runtime/ (Python behavior only) | M10 worker and artifact lifecycle |
| `src/application/handoff/artifact.rs` | src/sek/runtime/ (Python behavior only) | M10 worker and artifact lifecycle |
| `src/application/handoff/contract.rs` | src/sek/runtime/ (Python behavior only) | M10 worker and artifact lifecycle |
| `src/application/handoff/mod.rs` | src/sek/runtime/ (Python behavior only) | M10 worker and artifact lifecycle |
| `src/application/handoff/ports.rs` | src/sek/runtime/ (Python behavior only) | M10 worker and artifact lifecycle |
| `src/application/managed_session/binding.rs` | src/sek/runtime/ (Python behavior only) | M09 identity and restart |
| `src/application/managed_session/current_run_access.rs` | src/sek/runtime/ (Python behavior only) | M09 identity and restart |
| `src/application/managed_session/evidence.rs` | src/sek/runtime/ (Python behavior only) | M09 identity and restart |
| `src/application/managed_session/launch.rs` | src/sek/runtime/ (Python behavior only) | M09 identity and restart |
| `src/application/managed_session/mod.rs` | src/sek/runtime/ (Python behavior only) | M09 identity and restart |
| `src/application/managed_session/ports.rs` | src/sek/runtime/ (Python behavior only) | M09 identity and restart |
| `src/application/managed_session/reconciliation.rs` | src/sek/runtime/ (Python behavior only) | M09 identity and restart |
| `src/application/managed_session/repository.rs` | src/sek/runtime/ (Python behavior only) | M09 identity and restart |
| `src/application/managed_session/start_new.rs` | src/sek/runtime/ (Python behavior only) | M09 identity and restart |
| `src/application/managed_session/start_resume.rs` | src/sek/runtime/ (Python behavior only) | M09 identity and restart |
| `src/application/mod.rs` | Reuse SEK Python package and entry point | M02 Python integration, M03 isolation |
| `src/application/observation/collect.rs` | src/sek/runtime/ (Python behavior only) | M03 F01–F07 |
| `src/application/observation/frame.rs` | src/sek/runtime/ (Python behavior only) | M03 F01–F07 |
| `src/application/observation/mod.rs` | src/sek/runtime/ (Python behavior only) | M03 F01–F07 |
| `src/application/observation/project.rs` | src/sek/runtime/ (Python behavior only) | M03 F01–F07 |
| `src/application/observation/publish.rs` | Separate observation from mutations before reuse | M03 no writes, M09 reconciliation |
| `src/application/observation/read_model.rs` | src/sek/runtime/ (Python behavior only) | M03 F01–F07 |
| `src/application/observation/reconcile.rs` | Separate observation from mutations before reuse | M03 no writes, M09 reconciliation |
| `src/application/observation/refresh.rs` | Separate observation from mutations before reuse | M03 no writes, M09 reconciliation |
| `src/application/provider_runtime.rs` | src/sek/runtime/ (Python behavior only) | M09 identity and restart |
| `src/application/session_labels.rs` | src/sek/runtime/ (Python behavior only) | M09 ownership, M11 snapshot round trip |
| `src/application/signals.rs` | src/sek/tui/ (behavior only) | M05 display |
| `src/application/successor.rs` | src/sek/runtime/ (Python behavior only) | M10 worker and artifact lifecycle |
| `src/application/tasks.rs` | src/sek/runtime/ (Python behavior only) | M10 worker and artifact lifecycle |
| `src/domain/binding.rs` | src/sek/runtime/ (Python behavior only) | M09 identity and restart |
| `src/domain/managed_current_run.rs` | src/sek/runtime/ (Python behavior only) | M09 identity and restart |
| `src/domain/managed_session.rs` | src/sek/runtime/ (Python behavior only) | M09 identity and restart |
| `src/domain/mod.rs` | src/sek/runtime/ (Python behavior only) | M03 F01–F07 |
| `src/domain/process.rs` | src/sek/runtime/ (Python behavior only) | M03 F01–F07 |
| `src/domain/project.rs` | src/sek/runtime/ (Python behavior only) | M03 F01–F07 |
| `src/domain/provider.rs` | src/sek/runtime/ (Python behavior only) | M03 F01–F07 |
| `src/domain/session.rs` | src/sek/runtime/ (Python behavior only) | M03 F01–F07 |
| `src/domain/usage.rs` | src/sek/runtime/ (Python behavior only) | M04 F02–F06, F08 |
| `src/lib.rs` | Reuse SEK Python package and entry point | M02 Python integration, M03 isolation |
| `src/main.rs` | Reuse SEK Python package and entry point | M02 Python integration, M03 isolation |
| `src/presentation/app.rs` | Keep SEK UI and platform boundaries, exclude upstream UI | M05 terminal regression |
| `src/presentation/mod.rs` | Keep SEK UI and platform boundaries, exclude upstream UI | M05 terminal regression |
| `src/presentation/tui/attention_summary.rs` | Keep SEK UI and platform boundaries, exclude upstream UI | M05 terminal regression |
| `src/presentation/tui/chrome.rs` | Keep SEK UI and platform boundaries, exclude upstream UI | M05 terminal regression |
| `src/presentation/tui/chrome_test.rs` | Keep SEK UI and platform boundaries, exclude upstream UI | M05 terminal regression |
| `src/presentation/tui/context.rs` | Keep SEK UI and platform boundaries, exclude upstream UI | M05 terminal regression |
| `src/presentation/tui/context_test.rs` | Keep SEK UI and platform boundaries, exclude upstream UI | M05 terminal regression |
| `src/presentation/tui/detail.rs` | Keep SEK UI and platform boundaries, exclude upstream UI | M05 terminal regression |
| `src/presentation/tui/detail_test.rs` | Keep SEK UI and platform boundaries, exclude upstream UI | M05 terminal regression |
| `src/presentation/tui/editor.rs` | Keep SEK UI and platform boundaries, exclude upstream UI | M05 terminal regression |
| `src/presentation/tui/editor_test.rs` | Keep SEK UI and platform boundaries, exclude upstream UI | M05 terminal regression |
| `src/presentation/tui/field.rs` | Keep SEK UI and platform boundaries, exclude upstream UI | M05 terminal regression |
| `src/presentation/tui/field_test.rs` | Keep SEK UI and platform boundaries, exclude upstream UI | M05 terminal regression |
| `src/presentation/tui/guide.rs` | Keep SEK UI and platform boundaries, exclude upstream UI | M05 terminal regression |
| `src/presentation/tui/guide_test.rs` | Keep SEK UI and platform boundaries, exclude upstream UI | M05 terminal regression |
| `src/presentation/tui/hidden_tree.rs` | Keep SEK UI and platform boundaries, exclude upstream UI | M05 terminal regression |
| `src/presentation/tui/layout.rs` | Keep SEK UI and platform boundaries, exclude upstream UI | M05 terminal regression |
| `src/presentation/tui/layout_test.rs` | Keep SEK UI and platform boundaries, exclude upstream UI | M05 terminal regression |
| `src/presentation/tui/managed_start.rs` | Keep SEK UI and platform boundaries, exclude upstream UI | M05 terminal regression |
| `src/presentation/tui/mod.rs` | Keep SEK UI and platform boundaries, exclude upstream UI | M05 terminal regression |
| `src/presentation/tui/modals.rs` | Keep SEK UI and platform boundaries, exclude upstream UI | M05 terminal regression |
| `src/presentation/tui/modals_test.rs` | Keep SEK UI and platform boundaries, exclude upstream UI | M05 terminal regression |
| `src/presentation/tui/overlay.rs` | Keep SEK UI and platform boundaries, exclude upstream UI | M05 terminal regression |
| `src/presentation/tui/overview.rs` | Keep SEK UI and platform boundaries, exclude upstream UI | M05 terminal regression |
| `src/presentation/tui/overview_test.rs` | Keep SEK UI and platform boundaries, exclude upstream UI | M05 terminal regression |
| `src/presentation/tui/path_display.rs` | Keep SEK UI and platform boundaries, exclude upstream UI | M05 terminal regression |
| `src/presentation/tui/project_tree/mod.rs` | Keep SEK UI and platform boundaries, exclude upstream UI | M05 terminal regression |
| `src/presentation/tui/project_tree/model.rs` | Keep SEK UI and platform boundaries, exclude upstream UI | M05 terminal regression |
| `src/presentation/tui/project_tree/state.rs` | Keep SEK UI and platform boundaries, exclude upstream UI | M05 terminal regression |
| `src/presentation/tui/project_tree/tests.rs` | Keep SEK UI and platform boundaries, exclude upstream UI | M05 terminal regression |
| `src/presentation/tui/project_tree/view.rs` | Keep SEK UI and platform boundaries, exclude upstream UI | M05 terminal regression |
| `src/presentation/tui/property_editor.rs` | Keep SEK UI and platform boundaries, exclude upstream UI | M05 terminal regression |
| `src/presentation/tui/property_editor_test.rs` | Keep SEK UI and platform boundaries, exclude upstream UI | M05 terminal regression |
| `src/presentation/tui/provenance_mark.rs` | Keep SEK UI and platform boundaries, exclude upstream UI | M05 terminal regression |
| `src/presentation/tui/provider_mark.rs` | Keep SEK UI and platform boundaries, exclude upstream UI | M05 terminal regression |
| `src/presentation/tui/provider_mark_test.rs` | Keep SEK UI and platform boundaries, exclude upstream UI | M05 terminal regression |
| `src/presentation/tui/router.rs` | Keep SEK UI and platform boundaries, exclude upstream UI | M05 terminal regression |
| `src/presentation/tui/selected_session.rs` | Keep SEK UI and platform boundaries, exclude upstream UI | M05 terminal regression |
| `src/presentation/tui/selected_session_test.rs` | Keep SEK UI and platform boundaries, exclude upstream UI | M05 terminal regression |
| `src/presentation/tui/session_browser.rs` | Keep SEK UI and platform boundaries, exclude upstream UI | M05 terminal regression |
| `src/presentation/tui/session_browser_test.rs` | Keep SEK UI and platform boundaries, exclude upstream UI | M05 terminal regression |
| `src/presentation/tui/signals.rs` | Keep SEK UI and platform boundaries, exclude upstream UI | M05 terminal regression |
| `src/presentation/tui/signals_test.rs` | Keep SEK UI and platform boundaries, exclude upstream UI | M05 terminal regression |
| `src/presentation/tui/split_pane/layout.rs` | Keep SEK UI and platform boundaries, exclude upstream UI | M05 terminal regression |
| `src/presentation/tui/split_pane/mod.rs` | Keep SEK UI and platform boundaries, exclude upstream UI | M05 terminal regression |
| `src/presentation/tui/split_pane/state.rs` | Keep SEK UI and platform boundaries, exclude upstream UI | M05 terminal regression |
| `src/presentation/tui/split_pane/view.rs` | Keep SEK UI and platform boundaries, exclude upstream UI | M05 terminal regression |
| `src/presentation/tui/tasks.rs` | Keep SEK UI and platform boundaries, exclude upstream UI | M05 terminal regression |
| `src/presentation/tui/tasks_test.rs` | Keep SEK UI and platform boundaries, exclude upstream UI | M05 terminal regression |
| `src/presentation/tui/text.rs` | Keep SEK UI and platform boundaries, exclude upstream UI | M05 terminal regression |
| `src/presentation/tui/text_test.rs` | Keep SEK UI and platform boundaries, exclude upstream UI | M05 terminal regression |
| `src/presentation/tui/theme.rs` | Keep SEK UI and platform boundaries, exclude upstream UI | M05 terminal regression |
| `src/presentation/tui/theme_test.rs` | Keep SEK UI and platform boundaries, exclude upstream UI | M05 terminal regression |
| `src/presentation/tui/ui_test.rs` | Keep SEK UI and platform boundaries, exclude upstream UI | M05 terminal regression |
| `tests/attention_conditions.rs` | src/sek/tui/ (behavior only) | M05 display |
| `tests/handoff_tasks.rs` | tests/ (pytest behavior cases) | M10 worker and artifact lifecycle |
| `tests/managed_binding.rs` | tests/ (pytest behavior cases) | M09 identity and restart |
| `tests/managed_launch_failures.rs` | tests/ (pytest behavior cases) | M09 identity and restart |
| `tests/managed_new.rs` | tests/ (pytest behavior cases) | M09 identity and restart |
| `tests/managed_reentry.rs` | tests/ (pytest behavior cases) | M09 identity and restart |
| `tests/managed_restart.rs` | tests/ (pytest behavior cases) | M09 identity and restart |
| `tests/managed_resume.rs` | tests/ (pytest behavior cases) | M09 identity and restart |
| `tests/production_renders.rs` | Keep SEK UI and platform boundaries, exclude upstream UI | M05 terminal regression |
| `tests/project_resolution.rs` | tests/ (pytest behavior cases) | M03 F01–F07 |
| `tests/read_model.rs` | tests/ (pytest behavior cases) | M03 F01–F07 |
| `tests/recent_signals.rs` | src/sek/tui/ (behavior only) | M05 display |
| `tests/refresh_service.rs` | Separate observation from mutations before reuse | M03 no writes, M09 reconciliation |
| `tests/refresh_stages.rs` | Separate observation from mutations before reuse | M03 no writes, M09 reconciliation |
| `tests/session_labels.rs` | tests/ (pytest behavior cases) | M09 ownership, M11 snapshot round trip |
| `tests/source_metadata.rs` | tests/ (pytest behavior cases) | M03 F01–F07 |
| `tests/state_database.rs` | tests/ (pytest behavior cases) | M09 ownership, M11 snapshot round trip |
| `tests/support/mod.rs` | tests/ (pytest behavior cases) | M03 F01–F07 |
