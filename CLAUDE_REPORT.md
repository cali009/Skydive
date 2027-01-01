# Report for Claude — decision brief after F-01 (one-time safer-defaults migration)

Generated 2027-01-01 (UTC). Purpose: a factual, self-contained status report the
user can hand to Claude so it can decide the next steps. Everything below is
verified from the repository, the GitHub Actions API and the signed Windows job
logs; anything not run or not verified is explicitly marked. This is a report,
not an instruction to change anything. Prior-task detail remains in
`SECURITY_AUDIT.md`, `DEPENDENCY_AUDIT.md` and `HANDOFF.md`.

## 1. Where the work stands

- Session branch: `arena/9a025b34-skydive` (fixed; do not create/rename branches).
  Required base of the work: `ca339334cdaa7a50ebb21c9f300434288925cea5`;
  `origin/main` is `ea707a0`, a README-only commit with unrelated history.
  No merges, releases or force-pushes were made.
- Tasks completed, each with a review stop: 1 (`safer-defaults.patch`), 2
  (`core-windows` + `windows-exe` green), 2b (finish defaults in TS fakes,
  welcome view, overlay fallbacks, docs), 3 (report-only `SECURITY_AUDIT.md`,
  13 findings F-01..F-13), approved Option A (only
  `.github/workflows/windows-safety.yml` changed, `6b707c40`), Task 4
  (report-only `DEPENDENCY_AUDIT.md` + baseline/gate in `HANDOFF.md`, `2d99a65`),
  and now **F-01 (implementation + Rust tests, DONE, STOPPING FOR REVIEW)**.
- F-01 commits: `36729ee4e63128040a96a85b6fbb918679cfdf98` (implementation, 8
  Rust tests, notices, docs) and
  `164d4b45ee867e87c3ae73e02f05e1495cf6923f` (test-assertion type fix). Pushed
  to `origin/arena/9a025b34-skydive` as `2d99a65..36729ee` and
  `36729ee..164d4b4`. The `HANDOFF.md` / this report refresh for this step is a
  docs-only commit on the same branch.
- **F-01 CI run URL:
  https://github.com/cali009/Skydive/actions/runs/53189082823** (commit
  `164d4b4`). The earlier run
  https://github.com/cali009/Skydive/actions/runs/53188575971 (commit
  `36729ee`) **failed at `cargo test`**: four `E0308` mismatches
  (`Option<String>` vs `Option<&str>`) in a new test helper; it was cancelled
  when the fix landed, and the fix is a real correction, not a retry or a
  loosened test.
- **Next after approval:** propose the F-02 design → fix F-04, **stopping after
  each**; then Task 5 (OmniRoute verification script) and Task 6 (prioritized
  improvement proposal). F-02 needs its design before the fix. Nothing from
  F-02, F-04 or Tasks 5/6 has been started.

## 2. What F-01 was and what it changed

User task, verbatim in substance: one-time migration for settings from older
installs. Set `confirm_risky=true`, `confirm_all=true`,
`voice_approvals=false`, `keep_history=false`, `check_updates=false`; keep all
other settings; record that it ran so later user choices are not overwritten;
show a notice saying what changed; if reading or saving fails, do not let the
agent run with old unsafe values and do not destroy the existing file. Rust
tests for an old file, a fresh install, second launch, a later user opt-out, a
corrupt or read-only file and a failed write. No dependency or workflow changes;
apply the merge gate; push; give commit hash and run URL; stop for review.

Six files changed by the implementation commit (290 insertions, 8 deletions):
`src-tauri/src/settings.rs`, `src-tauri/src/app.rs`, `src/i18n/en.json`,
`src/i18n/zh-CN.json`, `tests/__snapshots__/settings.en.txt`,
`docs/privacy.md`. No manifest, lockfile, dependency or workflow change.

**Migration.** `FileStore::migrate_safer_defaults(running)` reads the file as raw
JSON fields (`fields()?`). `Ok(None)` (fresh install) or an existing
`safetyDefaultsAt` marker returns `Ok(false)`. Otherwise it sets the five safe
values, inserts `safetyDefaultsAt: running`, and writes through the existing
atomic `write()` / `replace()` path, so **every other field — including unknown
keys from a newer version — is preserved**. `ensure_safer_defaults(&running)` is
called at startup after `note_version`, `move_work_in_background` and
`note_unnamed_entry`, before `InForce::new(store.load())`.
`Settings::safety_defaults_at: Option<String>` was added and is preserved by
`from_window`, so a save from the settings window cannot drop the marker;
`save()` also preserves the pending announcement when it rebuilds `Known`.

**Notice.** On `Ok(true)`, `core.settings.saferDefaults` is announced once: both
confirmations on, voice approvals / History / daily update check off, other
choices kept, it happens once, and where to change the choices. It travels the
existing bar-notice path (`unread_settings` → `untold_notice` → `src/main.ts` →
`controller.ts`); both locale strings appear in the updated screen snapshot.
`docs/privacy.md` names the new on-disk field `safetyDefaultsAt`.

**Fail-closed.** On any read or write error, `ensure_safer_defaults` sets
`blocked=true`, replaces `Known` with `Settings::careful()` (`was_wrong=true`)
and announces `core.settings.saferDefaultsBlocked` with `{error}`, the file left
as it was, no task until it can be read/saved, restart openSkydive. `load()`
then returns careful values without reading the file, `save()` refuses to write,
and `start_bridge` returns early (`holds_agent()`). No `keep_copy`, no
truncation, no destruction: a later restart can migrate the untouched file.
`FileStore::fail_write` (set only by tests) makes `write()` error; the field and
its guard are compiled into normal builds so the tested failure path is the real
one.

## 3. Rust tests added (8; all in `src-tauri/src/settings.rs`)

`an_older_install_gets_only_the_five_safer_choices_and_records_it_ran`,
`an_older_install_is_told_once_what_the_migration_changed`,
`a_fresh_install_needs_no_migration_and_starts_with_the_safe_defaults`,
`a_second_launch_does_not_migrate_or_announce_again`,
`a_later_opt_out_is_not_overwritten_by_the_next_launch`,
`a_corrupt_settings_file_is_left_alone_and_holds_the_agent`,
`a_read_only_settings_file_is_left_alone_and_holds_the_agent`,
`a_failed_write_leaves_the_old_file_and_holds_the_agent_until_the_next_start`.

The old-file fixture includes `model`, `pauseOnInput`, a `shortcuts` entry,
`lastVersion` and an unknown `fromANewerVersion` key; all are asserted
preserved. Assertions cover the five values, the marker, the success and blocked
notice codes, careful fallback values, blocked saves, byte-for-byte survival of
the original file and a successful migration on restart. Windows CI shows the
lib test count rising from **598** (run `53154891796`, before F-01) to **606**
(new run) — exactly these 8 tests — with 604 passed, 0 failed, 2 ignored.

## 4. Verification and the merge gate (run `53189082823`)

- **Five main jobs green:** `core-windows`, `windows-exe`, `overlay-windows`,
  `bridge-windows`, `driver-patches-windows`. In `core-windows`:
  `cargo test --lib --test mcp_mode --test update --test install --test doctor
  --test one_copy --test chatgpt --quiet` green (606 lib tests + 55/33/25/5/22/31
  integration tests), `cargo clippy --quiet -- -D warnings` green, the
  desktop/bridge schedule check green, `python -m unittest discover -s
  scripts/tests` green, the ignored `timer_bridge` test green.
- **Locally before the last Rust-only edits:** `npm ci` 72 packages / 0
  vulnerabilities; `npx tsc --noEmit` exit 0;
  `npx vitest run tests/screens.test.ts -u` 28 passed / 1 snapshot updated;
  `npx vitest run` 88 files / 2956 tests passed; both locale JSON files load;
  `git diff --check` clean. `python3 -m unittest discover -s scripts/tests`
  locally: 236 tests, 21 errors / 8 skipped, all errors from
  `FileNotFoundError: 'cargo'` (no Rust toolchain in the sandbox), not product
  failures; the same suite is green in CI.
- `bridge-pytest-312` is **red**: 22 failed, 36160 passed, 292 skipped, 47
  xfailed, 1 error (1559.98 s). The signed job log and the
  `logs-bridge-pytest-312` artifact (ID `18422622377`) were examined. The 22 =
  **17 deterministic baseline failures** + **5 known-flaky `test_x11.py`
  parametrizations**; the 1 error is the baseline teardown error
  (`tests/conftest.py:183`, `failed.reason: pop from empty list`).
- **Nodeid AND error text** were compared for every baseline entry against the
  `DEPENDENCY_AUDIT.md` / `HANDOFF.md` baseline: same `WinError 2` wording,
  cp1252 `UnicodeEncodeError` / `UnicodeDecodeError` positions, `.EXE` casing
  diff, `_read_within` extra key, `resumed` / `steer` event assertions,
  `--force-renderer-accessibility` assertion and teardown text. One
  timing-derived number differs within a baseline signature:
  `test_first_look.py:227` showed `'_read_within': 5984` here, while the other
  three showed 6000; `bridge/openskydive_bridge/real_agent.py:646` computes it
  from `time.monotonic()` on every run, so the extra-key signature and cause are
  unchanged. This is recorded rather than ignored. **No new nodeid, no new
  collection/teardown error, no changed error for a baseline test** → **gate
  passes** under the baseline-aware decision rule.
- **Flaky tests for this run (separate):** five
  `test_x11.py::test_active_window_notifications[after|unrelated|gap|timeout|lost]`
  (`tests/test_x11.py:188,207`, `x11.py:249`,
  `remaining = 0.20000000000004547 <= 0.2`) failed in run `53189082823`; they
  passed in two of the three baseline runs. `test_one_session.py:1551`
  (`0.187 >= 0.19`) passed here. Neither was skipped, xfailed, retried,
  widened or ignored; no `continue-on-error`; no workflow change. The job's own
  conclusion stays red while the baseline exists, as the gate anticipates.

## 5. What was not run / known limits

No local `cargo test`, `cargo clippy`, `cargo fmt` or `rustfmt` (no
`cargo`/`rustc`/`rustfmt`, no crates.io/rustup access in this sandbox); no local
`scripts/test.sh`; no local Python 3.12 bridge pytest (local `bridge/.venv` is
3.11 and cannot collect the 3.12-only tests); no live app/UI check of the two
notices against a real older install, no installed-binary, installer or
signed-build run. Rust verification comes only from the Windows CI run above.
The artifact zip could not be downloaded directly in the sandbox (blob TLS
failure), so the baseline comparison used the signed job log text that the
artifact mirrors; the XML/text artifacts themselves remain on GitHub. No
F-02 design/fix, F-04 fix, OmniRoute script or Task 6 proposal.

## 6. Prior audit context that still constrains decisions

- `SECURITY_AUDIT.md`: F-01 High (older install keeps risky values — now
  implemented, pending review); **F-02 High** (plaintext/unbounded driver log,
  needs a design proposal before any fix); **F-04 Medium** (custom `http://`
  endpoint can send key + screenshots); F-03/F-05 Medium; F-06–F-11/F-13 Low;
  F-12 Suspected Low. Verified controls are listed there.
- `DEPENDENCY_AUDIT.md`: npm 0 vulnerabilities / 128 deps; Python no lock, one
  advisory at the top of the allowed ranges (`pillow 13.0.0`,
  `CVE-2026-137940` / `GHSA-rr9w-vmjp-9cg9`, fix_versions `[]`); Rust 524
  packages, custom RustSec matcher 7 hits around `zbus 4.4.0` (Linux-only
  chain via `keyring` → `secret-service`), unconfirmed by `cargo audit` because
  no toolchain. Explicitly not audited: `cargo audit`/`tree`, a resolved Python
  environment, OSV, `pywin32`, pinned-driver transitives, CI-only installs,
  action pins, `npm ls`, SBOM/licenses, dynamic checks.
- **Baseline = 17 upstream failures + 1 teardown error** by name, classified
  with evidence: 12 test/CI environment, 6 possible real Windows runtime bugs
  (5 cp1252/UTF-8, 1 `.EXE` casing), none confirmed as a shipped-runtime bug,
  none caused by our changes. Merge gate: five main jobs green;
  `bridge-pytest-312` no failure outside the baseline (compare nodeid AND error
  text; a changed error for a baseline test is new); flaky tests reported
  separately with run IDs; never skip/loosen/retry them. `_read_within` remains
  **design only** (D-RW in `DEPENDENCY_AUDIT.md`), no code change.
- Option A workflow: six jobs, `contents: read`, 0 unpinned `uses:`, no
  `secrets.`, Windows Server 2025, Python 3.12.10, SHA-pinned actions, logs
  uploaded. No workflow may be changed again without asking.

## 7. Decisions this enables

1. **Approve or reject F-01** (`36729ee` + `164d4b4`). If rejecting, say which
   of the six scenarios, the one-time marker, the notice or the fail-closed
   behaviour needs different handling. No merge/release has been done.
2. After approval: **F-02 design proposal first** (no code), then the F-04 fix,
   **stopping after each**; then Task 5 (script for
   `http://localhost:20128/v1`, harmless text/image/tool call; CI cannot reach
   the user's localhost; done only when the user's results show all three) and
   Task 6 (prioritized safety/reliability/speed improvements with effort and
   risk, no implementation).
3. Decide later whether to address the 6 possible Windows runtime bugs, the
   `_read_within` design, Python lock creation and the Rust `zbus` chain; none is
   required by the current task.

## 8. Standing constraints and sandbox note

Work only on `arena/9a025b34-skydive`; do not create/rename branches, merge,
release or force-push. Follow `AGENTS.md`; do not weaken `gate.py`,
`arbiter.py`, `hands_off.py`, `scope.py`; keys stay out of logs/text; name any
new network destination in `docs/privacy.md`. No dependency or workflow changes
for F-01; no workflow change again without asking; no test may be skipped,
loosened, xfailed, retried or have its failure ignored to get a pass. Update
`HANDOFF.md` after each task, state what was not run, and stop for review after
each task. This sandbox has no Rust toolchain and no local Python 3.12; CI is
the source of truth for Rust and 3.12 pytest results.
