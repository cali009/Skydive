# HANDOFF — openSkydive Windows safety work

## Status: Tasks 1, 2, 2b, 3, Option A and Task 4 (report only) done and pushed;
**F-01 accepted; F-02 design approved and implemented (patch `0119`), STOPPING FOR REVIEW**. Full
dependency findings, tool commands and versions are in `DEPENDENCY_AUDIT.md`; the
Windows failure baseline, merge gate and `_read_within` design are in this file
(§ Task 4) and in that report's "Handoff" section. F-01 is implemented in
`36729ee` + `164d4b4`, with Windows CI run
https://github.com/cali009/Skydive/actions/runs/53189082823 and the
baseline-aware merge gate applied below. The F-02 design is in `F02_DESIGN.md`;
the implementation is § F-02 implementation below. **F-04 is implemented (§ F-04 below),
STOPPING FOR REVIEW**; Tasks 5/6 not started.

The user supplied the full task definitions in chat (there is no issue or file for
them). Work proceeds in order with a review stop after each: 2b → 3 → 4 → 5 → 6.
Tasks 3–6 assume the new defaults; do not weaken `gate.py`, `arbiter.py`,
`hands_off.py`, `scope.py`; follow `AGENTS.md`; update this file after each task
and say what was not run. **The CI workflow `.github/workflows/windows-safety.yml`
can stay, but no workflow may be changed again without asking** — the user
approved one exception, Option A: only that file was changed (commit `6b707c40`),
with `contents: read`, no secrets, SHA-pinned actions and no skipped tests or
ignored failures.

## Current state

- **Base commit:** `ca339334cdaa7a50ebb21c9f300434288925cea5`
  ("[Fix] Count a short clear yes said while a question is read out (#1179)")
  — fetched from `https://github.com/ThinkFlowLab/openSkydive` (local remote `fork`).
- **Branch:** `arena/9a025b34-skydive` (session-pinned; `arena/windows-safety`
  cannot be created). Reset to `ca339334` so the work is based on exactly the
  requested commit.
- **Working tree:** clean; all work pushed to `origin/arena/9a025b34-skydive`.
  F-01 code is `36729ee` + `164d4b4`; the earlier workflow change was `6b707c40`
  and Task 4's report-only commit `2d99a65`. F-01 CI run:
  https://github.com/cali009/Skydive/actions/runs/53189082823 (all five main
  jobs green; `bridge-pytest-312` still red only on the known baseline + flakes).
- **Test environments (gitignored):** `node_modules/`, `dist/`, `bridge/.venv/`
  (Python **3.11**, computer-use driver staged and patched). `scripts/test-env.sh`
  cannot fetch Python 3.12 here (`invalid peer certificate: UnknownIssuer`).

## Task 1 — `safer-defaults.patch`: DONE

Saved verbatim as `safer-defaults.patch`, checked with `git apply --check`,
applied with `git apply` (8 insertions, 8 deletions in
`src-tauri/src/settings.rs`):

| Setting | Old | New |
|---|---|---|
| `confirm_risky` | `false` | `true` |
| `confirm_all` | `false` | `true` |
| `voice_approvals` | `true` | `false` |
| `keep_history` | `true` | `false` |
| `check_updates` | `true` | `false` |
| `mic_on` | `true` | `true` (unchanged) |

`#[serde(default)]` uses `Settings::default()`, so older/partial settings files
inherit the new defaults for missing keys. `voice_approvals = false` also matches
`careful()` (the unreadable-settings fallback).

**Follow-ups (done):** stale Rust tests and doc comments were corrected in
`src-tauri/src/app.rs`, `src-tauri/src/settings.rs` and `src/settings/api.ts`,
including `a_change_the_bridge_reads_at_start_restarts_it_and_others_do_not`
and the `#[cfg(unix)]` InForce test found by Windows CI.

## Task 2 — core-windows and windows-exe pass: DONE

Run URL (both jobs green): **https://github.com/cali009/Skydive/actions/runs/53093935254**
(`core-windows`: 596 lib tests + 170 integration tests, `cargo clippy -- -D warnings`
clean; `windows-exe`: `scripts/build-exe.ps1` built and uploaded the setup .exe).
Later push runs also passed: `53095491014` (docs only) and `53099292990` (the 2b commit).

`.github/workflows/windows-safety.yml` (added in Task 2, to stay; do not change
workflows again without asking) is a branch-push workflow with those two jobs.
It was needed because:

- `gh workflow run tests.yml --ref <branch>` → HTTP 404: `workflow_dispatch`
  requires the workflow on the default branch, and `cali009/Skydive`'s `main`
  has only `README.md`.
- `gh pr create --base main --head <branch>` → "no history in common with main":
  `ca339334` history is unrelated to `ea707a0`.

First run `53092099633` found one stale test
(`private_mode_counts_from_the_edit_by_hand_and_until_it_is_no_longer_in_force`:
`InForce::hides_history` with `keep_history: false`); fixed with an explicit
history-keeping baseline.

### Task 2's other Windows checks — listed as UNRUN then, run later in Option A

| Check | Where it lives | Status at Task 2 → now |
|---|---|---|
| TypeScript on Windows (`npx tsc --noEmit`) | `tests.yml` `overlay-windows` | unrun on Windows; passed on Linux → **passed** in `overlay-windows` |
| Overlay on Windows (`npx vitest run`) | `tests.yml` `overlay-windows` | unrun on Windows; passed on Linux → **passed** in `overlay-windows` |
| Bridge on Windows (Python 3.12 pytest list + `build-screen-stream-win.ps1`) | `tests.yml` `bridge-windows` | unrun → **passed** in `bridge-windows` |
| Driver on Windows (patched driver, `build_windows()`, `IntentTests.csproj`, directed-input tests) | `tests.yml` `driver-patches` windows leg | unrun → **passed** in `driver-patches-windows` |

At Task 2 they were unrun because they live in `tests.yml`, which only triggers on
`pull_request`, `push` to `main`, or `workflow_dispatch` — none available here
(see the two GitHub limits above) — and no workflow changes were allowed without
asking. The user later approved Option A to copy those exact commands into
`.github/workflows/windows-safety.yml`; see the section below for the results.
`scripts/test.sh`'s Windows suites as a whole were still not run.

## Task 2b — finish the new defaults: DONE

**"Missing `voiceApprovals` must mean off":**
- `src/core/overlayState.ts:98` `chosenIn`: `settings.voiceApprovals !== false`
  → `=== true` ("off unless turned on"); `initialState` `voiceApprovals: true`
  → `false`. `preferencesIn(null)` therefore also stays off.

**Fakes / welcome view:**
- `tests/fakeSettingsApi.ts` `DEFAULTS`, `tests/fakeWelcomeApi.ts`
  (`confirmRisky`/`confirmAll = true`), `tests/settingsKeepsText.test.ts`
  `STORED` now mirror the Rust defaults.
- `src/welcome/welcomeView.ts:351` `safetyLines` fallback destructuring
  `confirmRisky`/`confirmAll = true` (askAllTip when the choice is missing).
- Tests that exercise voice approvals now opt in explicitly
  (`preferences: { voiceApprovals: true }` in `controller`, `questionInView`,
  `typingKeepsKeyboard`, `keptVoice`, `micHandover`, `oneArrow`), so their
  coverage is not weakened; new assertions cover the off-by-default case
  (`controller.test.ts` "is off by default…", `overlayState.test.ts:832`,
  `settingsView.test.ts` "starts in Safe mode by default").
- `tests/settingsView.test.ts` switch tests were rewritten relative to the new
  defaults (including the two-changes save tests, which had become no-ops),
  `tests/duplexController.test.ts` expectation, `tests/welcomeView.test.ts`
  safety tips, `tests/screens.ts` added a "ready, no confirmations" screen so
  `askOffTip` stays drawn, and `tests/__snapshots__/setup.en.txt` was updated
  (reviewed: only safety-tip lines and the new screen changed).

**User docs, including both READMEs:**
- `README.md`, `README.zh-CN.md` (comparison table, features, privacy summary,
  FAQ), `docs/using.md` (Normal/Safe mode section, "How sure is asks first?"),
  `docs/privacy.md` (History, update check, voice approvals),
  `docs/live-voice.md` (setup step, big table, shared-space guidance),
  `docs/install.md` (Updates), `docs/private-mode.md` (defaults after an
  unreadable file).
- App copy: `src/i18n/en.json` and `src/i18n/zh-CN.json` `core.unread.blocked`
  now say "Ask before every click" on, voice approvals off, History off;
  `tests/__snapshots__/bar.en.txt` and the `#[cfg(unix)]` Rust assertion at
  `src-tauri/src/settings.rs:1623` were updated to match.
- Historical `docs/superpowers/plans/` was checked: no default claims to change.

**Done criteria:** `npx tsc --noEmit` OK; `npx vitest run` **88 files / 2956
tests passed**; Windows CI (both `core-windows` and `windows-exe`) passed on the
2b commit — https://github.com/cali009/Skydive/actions/runs/53099292990 . No workflow was changed for 2b.

### What I did not run for 2b

- `cargo test` / `cargo clippy` locally (no Rust toolchain; they ran on
  `windows-latest` in CI).
- Windows TypeScript/overlay/bridge/driver checks (table above); signing and
  installing the .exe on a real Windows desktop; live/desktop tests (real input,
  model calls) — `AGENTS.md` requires the person to ask for those.
- `scripts/test.sh` as a whole (its bridge/driver Windows legs need Python 3.12
  and a Windows runner); only its TS/vitest equivalent was run here.

## Commands run and results

| Command | Result |
|---|---|
| `git reset --hard ca339334…`, `git apply --check safer-defaults.patch && git apply …` | base exact; patch clean (1 file, 8+/8-) |
| `npm ci --no-audit --no-fund` | OK |
| `mkdir -p dist && npx tsc --noEmit` | OK (rerun after every stage) |
| `npx vitest run` | Task 1: 88 files / 2954 passed; **after 2b: 88 files / 2956 passed** |
| `npx vitest run tests/screens.test.ts -u` | 1 snapshot updated (`setup.en.txt`), reviewed |
| `npx vitest run tests/settingsView.test.ts tests/welcomeView.test.ts tests/overlayState.test.ts` | 3 files / 543 passed |
| `bridge/.venv/bin/python -m pytest -q tests/test_gate.py` | 258 passed |
| `bridge/.venv/bin/python -m pytest -q --continue-on-collection-errors` | 9033 passed, 138 skipped, 1 xfailed, 66 failed, 277 errors (473 s, base); later run 9028 passed, 138 skipped, 1 xfailed, **71 failed**, 277 errors (493 s) |
| Re-run of the 71 failed node ids alone (`--tb=line`, `--tb=short`) | **66 failed, 5 passed** — the 5 extra are `test_driver_reconnect.py` timing/load flakiness |
| `bridge/.venv/bin/python -m unittest discover -s scripts/tests` | 21 errors, 8 skipped (all errors in `test_third_party_licenses.py`) |
| `git stash` + re-run failing bridge tests + `git stash pop` | same failures on untouched `ca339334` — pre-existing |
| `gh issue create --repo cali009/Skydive` | issue #1 with the requirements question to `@claude` |
| `gh workflow run tests.yml`, `gh pr create` | 404 / "no history in common" (above) |
| GitHub Actions `53092099633` | `windows-exe` passed; `core-windows` 595 passed / 1 failed / 2 ignored |
| GitHub Actions `53093935254` | **both passed**: 596 lib + 170 integration tests, clippy clean, installer built |
| GitHub Actions `53095491014` | both passed (docs-only commit) |
| GitHub Actions `53099292990` | **both passed on the 2b commit** (`8001966e`): 596 lib + 170 integration tests, clippy clean, installer built |

## Separate request — breakdown of the 66 failures and 277 errors

Both were reproduced on the untouched base and with `git diff --stat ca339334 --
bridge/` empty, i.e. `bridge/` itself is untouched; none come from the new
defaults.

**277 errors:** 273 are collection errors from 273 test files, and 4 are
fixture/setup errors in `tests/test_show_app.py`. Root cause:
`bridge/openskydive_bridge/voice_decide.py:156` (and many test files) use PEP
701 f-strings with a backslash inside the expression, e.g.
`rf"{r'(?<!\d)' if …}"` — valid on Python 3.12+, a `SyntaxError: f-string
expression part cannot include a backslash` on this Python 3.11 venv. The
4 setup errors show the chain: `tests/test_show_app.py` fixture →
`openskydive_bridge.session` → `live_openai` → `voice_overlap` →
`voice_decide.py:156`. A few collection errors are the other 3.12-only syntax
variants (`SyntaxError: unterminated string literal`, `invalid syntax`).

**66 stable failures** (by file: 23 `test_show_app.py`, 10 `test_duplex_replay.py`,
10 `test_voice_models.py`, 4 `test_end_to_end.py`, 4 `test_jiuwen_rails.py`,
3 `test_watch_area_linux.py`, 2 each `test_code_apps.py`, `test_code_loop_mcp.py`,
`test_replay_bench.py`, `test_watch_area.py`, `test_watch_click.py`,
1 `test_forced_end.py`, 1 `test_remote_control.py`) split into:

1. **~50 — Python 3.12-only syntax cascades:** the same `voice_decide.py:156`
   f-string kills the bridge subprocess or an import, seen as "the bridge
   closed its output before finishing", `AssertionError: Traceback (most recent
   call last)` in duplex replay, `assert ('no_picture' == 'sources_disagree')`,
   and `SyntaxError: f-string expression part cannot include a backslash` in
   generated code. `test_code_apps.py`'s two are PEP 695 (`type A = {}`) and
   PEP 701 nested quotes in test data.
2. **9 — 3.12 `tarfile` kwarg:** `voice_models.py:100`
   `tar.extractall(work, filter="data")` raises
   `TypeError: TarFile.extractall() got an unexpected keyword argument 'filter'`
   on Python 3.11 (9 of the 10 `test_voice_models.py` failures; the 10th is a
   f-string syntax cascade).
3. **~7 — local timing/load:** `BrokenPipeError`, `queue.Empty`,
   `DID NOT RAISE CancelledError`, `assert 9 == 8`, and a couple of
   `sources_disagree` mismatches in `test_watch_area_linux.py` /
   `test_remote_control.py`. plus the 5 `test_driver_reconnect.py` failures that
   appear only in the full run and pass when rerun in isolation (66 → 71).
4. `scripts/tests` 21 errors are unrelated: `test_third_party_licenses.py`
   builds tiny fake crates with cargo/network; no Rust toolchain here.

**Which affect Windows:** the Windows CI jobs (`bridge-windows`,
`driver-patches` windows leg, `core-windows`) all install Python **3.12**, so
causes 1 and 2 (3.12-only syntax and `tarfile filter=`) do **not** affect them.
The `bridge-windows` test list overlaps our error/failure list in
`test_windows_reliability.py`, `test_always_ask.py`, `test_saved_text.py`,
`test_task_boundaries.py`, `test_voice_p0.py`, `test_voice_proxy.py` (collection
errors here), `test_end_to_end.py` (1 selected test), `test_forced_end.py` (1),
`test_watch_area.py` (2) — all from the 3.11 syntax cascade, so they should pass
on 3.12. `test_watch_area_linux.py` is Linux-only. Cause 3 (timing/load) is
OS-independent in principle and could surface on any runner, but the Windows
jobs run short targeted lists rather than the whole 9000-test suite; the
`test_driver_reconnect.py` flakiness is not in any Windows job list. None of these
change the safety files `gate.py`, `arbiter.py`, `hands_off.py`, `scope.py`.

## Task 3 — security audit: DONE (report only)

Deliverable: **`SECURITY_AUDIT.md`** (static review at `2991ca04`, no code, dependency or workflow
changes). Every finding is marked **Confirmed** or **Suspected** with severity, file/line evidence and a
proposed fix. Scope: key storage, logs, data sent to providers, MCP, update checks, build downloads.
13 findings: F-01 older settings keep risky values (High), F-02 driver's plaintext unbounded log (High),
F-03 history.jsonl plaintext (Medium), F-04 custom server address unvalidated (Medium), F-05 MCP token
file Windows ACL + relocatable path (Medium), F-06 stale MCP instructions (Low), F-07 redactor blind
spots (Low), F-08 run-log free-form fields (Low), F-09 screenshot pixels not redacted (Low), F-10
unbounded MCP request lines (Low), F-11 keys in the bridge's environment (Low), F-12 CI update-QA
download by TLS alone (Suspected, Low), F-13 `OPENSKYDIVE_GEMINI_URL` key/audio redirect (Low). The
report also lists the controls that looked sound (keychain/CSP/redaction/signature checks/pinned driver)
and states what was not run.

**Older-install answer: YES, saved old values are kept.** `#[serde(default)]`
(`src-tauri/src/settings.rs:162`) fills only *missing* keys from `Settings::default()`; a whole older file
loads as written (`settings.rs:562-576`, `789-814`), every save writes the whole struct (`:704-711`,
`:816-829`), and tests assert this (`:1399-1403`, `:1913-1948`). `note_version` only opens the "updated"
Settings window (`src-tauri/src/app.rs:2027-2041`, `3025-3029`). Proposed handling: one-time
version-gated migration via `lastVersion` that resets the five safety keys, keeps everything else, writes
a marker and shows a notice; alternatives (prompt, document-only, unconditional rewrite) and their
trade-offs are in `SECURITY_AUDIT.md` F-01. **No migration was implemented** (report only).

**Pre-merge proposal — SUPERSEDED by the approved Option A (executed at `6b707c40`;
see the section below). Original proposal, as written at Task 3:** `.github/workflows/tests.yml` jobs
`overlay-windows` (TS/overlay), `bridge-windows`, `driver-patches` Windows leg, and a **full Python 3.12
pytest run** are still unrun. Preferred route: **with your approval**, add jobs to the branch-push
`.github/workflows/windows-safety.yml` that copy those exact commands plus a full 3.12 pytest job.
Without workflow changes: run the same commands on a Windows machine/VM and post the console output.
Local 3.12 is blocked here: `uv python install 3.12` → `invalid peer certificate: UnknownIssuer`, and
`curl -fsSL` of that asset → `SSL_ERROR_SYSCALL` at `release-assets.githubusercontent.com:443` (not an
allowed host); `UV_NATIVE_TLS=1` did not help. The existing `bridge/.venv` is 3.11. Exact commands and
the suggested merge gate are in `SECURITY_AUDIT.md` "Before we merge".

### What I did not run for Task 3

No code/config/workflow changes, no live tests, model calls, real input, network probes or dynamic
analysis; no local `cargo test`/`clippy`; no Windows `tests.yml` jobs; no Python 3.12 pytest run. The
external pinned driver's own log (F-02) was read from `docs/privacy.md` and
`scripts/computer-use.ref`, not from an in-tree source file.

## Approved Option A — full Windows checks + full Python 3.12 pytest: DONE, STOPPING FOR REVIEW

**Run URL: https://github.com/cali009/Skydive/actions/runs/53105704886**
(commit `6b707c40`, attempt 1; attempt 2 is `gh run rerun --failed` on the same
URL). Only `.github/workflows/windows-safety.yml` was changed (213+/2-), with the
exact `tests.yml` Windows commands plus a full Python 3.12 pytest run. Validated
locally with PyYAML and `git diff --check`; no `actionlint` available. All seven
`uses` actions are SHA-pinned, `permissions: contents: read` (confirmed in the
job log), no `secrets`, no `continue-on-error`, no skipped tests or ignored
failures (`--continue-on-collection-errors` only reports all of them). Each
command's output goes through `2>&1 | tee` under bash `-eo pipefail`, and
`if: always()` uploads the logs.

| Job | Commands copied from `tests.yml` | Attempt 1 / 2 |
|---|---|---|
| `core-windows` | cargo tests + clippy; now also the timer bridge and `scripts/tests` unittest | success / success |
| `windows-exe` | `npm ci`, `scripts/build-exe.ps1`, artifact | success / success |
| `overlay-windows` | `npm ci`, `npx tsc --noEmit`, `npx vitest run` | **success** / success |
| `bridge-windows` | Python 3.12, `-e ".[dev,live]" "numpy<2.6"`, `build-screen-stream-win.ps1`, the 14-file pytest list | **success** / success |
| `driver-patches-windows` | pinned CU fetch, patches, `build_read_engine`, `build_windows()`, `IntentTests.csproj`, directed-input tests, `scripts/ci_patch_tests.py` | **success** / success |
| `bridge-pytest-312` | same pinned driver/deps/helper, then **full** `python -m pytest -q -rs --continue-on-collection-errors --junitxml=logs/pytest-312.xml` | **failure** / **failure** |

**Uploaded log artifacts** (all on the run page): `logs-overlay-windows`
(`18388117594`), `logs-bridge-windows` (`18387109058`),
`logs-driver-patches-windows` (`18387509070`), `logs-bridge-pytest-312`
attempt 1 (`18389482236`) and attempt 2 (`18391165525`); the last two also hold
`pytest-312.xml`. Job log for the failing pytest step was read from the signed
Azure blob URL (curl from this sandbox cannot reach that host).

**Full pytest result (Python 3.12.10, Windows Server 2025):** attempt 1
`18 failed, 36164 passed, 292 skipped, 47 xfailed, 2966 warnings, 1 error in
1588.77s`; attempt 2 `22 failed, 36160 passed, 292 skipped, 47 xfailed, 1 error
in 1363.69s`. `-q -rs` short summary lists only skips, so the failure list comes
from the FAILURES/ERRORS sections of the job log (and the uploaded JUnit XML).
The five Windows checks above that `tests.yml` defines are now green here; the
failure is only in the new, expanded whole-suite job.

**How failures were classified:** `git diff --name-only ca339334..HEAD` contains
**no** `bridge/`, `qa/`, `scripts/` or `.github/workflows/tests.yml` paths; the
branch changes are Rust settings defaults, five TS source files and the TS
test/doc alignment, plus docs and the branch-push workflow. All failing tests and
the code they exercise are byte-identical to the base commit, and the job uses
the exact `tests.yml` dependency/driver commands. Therefore **0 failures are
caused by our safer-defaults/code changes**. Four are *exposed by* the new job's
environment (patched driver installed, so `offers_read_within()` is true); they
are upstream code/test mismatches, not regressions from the patch. No upstream
CI run exists for the whole suite on Windows, so "present upstream" below means
"in unchanged upstream code, reproduced on both attempts", and "unknown" means
runner/clock-dependent behaviour for which no upstream baseline run exists.

| # | Failure (test file:line) | Cause | Classification |
|---|---|---|---|
| 1 | `tests/test_doctor.py:483` (`[raise SystemExit('needs python3 3.11')-…]`) | `driver_refusal` returns `[WinError 2] The system cannot find the file specified` without the path the test expects | Present upstream (Windows-only, both attempts) |
| 2 | `tests/test_doctor.py:494` | same WinError message | Present upstream (Windows-only, both attempts) |
| 3 | `tests/test_file_tasks.py:592` | `UnicodeEncodeError` cp1252 from `qa/demo/run_demo.py:1123` `open(..., "a")` with no encoding | Present upstream (Windows locale, both attempts) |
| 4 | `tests/test_file_tasks.py:618` | same cp1252 write | Present upstream |
| 5 | `tests/test_file_tasks.py:631` | `UnicodeDecodeError` reading `summary.md` as utf-8; `qa/demo/summarize_demo.py:250` `write_text` with no encoding (byte `0x96`) | Present upstream |
| 6 | `tests/test_file_tasks.py:648` | same cp1252/utf-8 mismatch | Present upstream |
| 7 | `tests/test_file_tasks.py:886` (`[excel-filter-<lambda>]`) | same cp1252 write | Present upstream |
| 8 | `tests/test_first_look.py:227` | extra `_read_within: 6000` in `toolkit.calls` (`real_agent.py:638-647`, `driver_patches.py:273-275`, patch 0072) | Present upstream code/test mismatch, **exposed by the new job's patched-driver environment** |
| 9 | `tests/test_instant_pages.py:415` (`[brave]`) | Windows returns `brave-browser.EXE`; test asserts `.exe` | Present upstream (case-insensitive FS, both attempts) |
| 10 | `tests/test_listing_driver_print.py:93` (`[prints-itself]`) | `_read_within` extra key | Present upstream, exposed by patched-driver environment |
| 11 | `tests/test_listing_driver_print.py:93` (`[prints-nothing]`) | `_read_within` extra key | Present upstream, exposed by patched-driver environment |
| 12 | `tests/test_one_session.py:1551` | timing `asked - shown = 0.187` vs `>= 0.19` | **Unknown** (runner timing; passed on attempt 2) |
| 13 | `tests/test_open_first.py:192` | `_read_within` extra key | Present upstream, exposed by patched-driver environment |
| 14 | `tests/test_session.py:762` (`[step0]`) | no `resumed` event after `resume` on Windows | Present upstream (untouched `session.py`/test; both attempts) |
| 15 | `tests/test_session.py:762` (`[step1]`) | same | Present upstream |
| 16 | `tests/test_session.py:773` | `hands.starts` 1 instead of 2 | Present upstream |
| 17 | `tests/test_session.py:1909` | no `steer` event; `Agent failed: IndexError` in the captured log | Present upstream |
| 18 | `tests/test_slow_click.py:388` (`[linux-linux-chrome-shows2-True]`) | `--force-renderer-accessibility` missing for the linux branch of `open_page` | Present upstream (both attempts) |
| E1 | ERROR at teardown of #17 (`tests/conftest.py:183`) | autouse fixture sees `failed.reason: pop from empty list` | Present upstream (consequence of #17; both attempts) |
| X1–X5 | `tests/test_x11.py:188`/`:207` `test_active_window_notifications[after|unrelated|gap|timeout|lost]` (attempt 2 only) | `remaining = 0.20000000000004547 <= 0.2` float/clock rounding via `x11.py:249` | **Unknown** (clock-sensitive; untouched upstream code, no upstream baseline run) |

Attempt 2 = the same 17 deterministic failures and the same teardown error, **minus**
#12 (timing passed) **plus** X1–X5, giving 22 failures; the other five Windows
jobs stayed green on both attempts. No failure was masked, and no test was
removed or skipped. No fix was attempted: this step was report-and-classify only.

### What I did not run for Option A

- No local Python 3.12 or local cargo/npm Windows runs; no `actionlint`; no
  installer signing/install on a real Windows desktop; no live/model/real-input
  tests (`AGENTS.md` requires the person to ask).
- No whole-suite Windows baseline run at upstream `ca339334` (upstream never
  runs that suite on Windows), so "present upstream" is established by
  byte-identical code and two identical attempts, not by an upstream CI run.
- No `scripts/test.sh` as a whole; no dependency changes; no F-01/F-02/F-04
  fixes (F-02 needs a design proposal first); **Task 4 was not started at the
  time of that report** (see the Task 4 section below).

## Task 4 — dependency audit + Windows failure baseline: DONE (report only), STOPPING FOR REVIEW

Deliverable: `DEPENDENCY_AUDIT.md` (tool commands and versions, npm/Python/Rust
findings, proposed upgrades, and a "Handoff" section with the full baseline
table, merge gate and `_read_within` design). This section is the handoff summary;
the report has the per-entry evidence. **No dependency, manifest, lock, workflow
or source file was changed.** Nothing was installed into the project; audit
scratch files are in `/tmp` only.

Audit results: `npm audit --package-lock-only` → 0 vulnerabilities over 128
locked packages; lock is behind only for TypeScript (7.0.2→7.1.2) and Vite
(8.4.4→8.4.6), both allowed by the declared ranges. Python has **no lock file**;
`pip-audit 2.10.1` on synthetic declared-lower-bound pins found 47 unique
advisories in 7 packages, and on the top-of-allowed-range pins exactly one,
`pillow 13.0.0` / `CVE-2026-137940` (`GHSA-rr9w-vmjp-9cg9`, no fix published,
already documented in `scripts/computer-use-patches/0006-use-pillow-13.patch`).
Rust could not be checked with `cargo audit` (no Rust toolchain / crates.io
access): a custom semver-ish matcher over `Cargo.lock` (524 packages) against
RustSec advisory-db `013a20c6…` returned 7 hits — 3 `zbus 4.4.0` DoS
advisories, 3 informational "unmaintained" (`zvariant`, `zbus_names`,
`zvariant_derive`), and 1 likely false positive (`zvariant`,
`RUSTSEC-2026-0741`) — all on the Linux `keyring → secret-service → zbus` path.
Proposed upgrades are listed in the report; none applied. Explicitly **not
audited**: `cargo audit`/`cargo tree`, a resolved Python environment, OSV,
Windows-only `pywin32`, the pinned computer-use tree's transitives, CI-only
unpinned packages, GitHub Actions pins, `npm ls`, any dynamic verification.
The Rust matcher is not `cargo audit`; its hits need confirmation.

### Baseline — 17 upstream test failures + 1 teardown error, by name

These appeared with the **same error signature in all three** full Python 3.12
pytest runs (`53105704886` attempts 1 and 2, `53113316452`). Classification is
"test/CI environment problem" or "real Windows runtime bug", with evidence in
the report's handoff table; cp1252 and `.EXE` casing are held as **possible
runtime bugs until shown otherwise**.

| # | Test (file:line / error name) | Class |
|---|---|---|
| 1 | `tests/test_doctor.py::test_the_installed_drivers_folder_is_asked_and_a_checkouts_is_not[raise SystemExit('needs python3 3.11')-needs python3 3.11]` (`:483`), `[WinError 2]` wording | Test/CI environment |
| 2 | `tests/test_doctor.py::test_a_system_without_that_python_says_so` (`:494`), `[WinError 2]` wording | Test/CI environment |
| 3 | `tests/test_file_tasks.py::test_a_run_is_right_by_the_disk_and_not_by_what_the_agent_says` (`:592`), cp1252 `UnicodeEncodeError`, `qa/demo/run_demo.py:1123` | **Possible real Windows runtime bug** |
| 4 | `tests/test_file_tasks.py::test_a_picture_that_comes_with_a_question_is_not_written_to_the_record` (`:618`), same cp1252 write | **Possible real Windows runtime bug** |
| 5 | `tests/test_file_tasks.py::test_a_skipped_run_does_not_hide_the_runs_that_were_made` (`:631`), `UnicodeDecodeError` byte 0x96, `qa/demo/summarize_demo.py:250` | **Possible real Windows runtime bug** |
| 6 | `tests/test_file_tasks.py::test_the_report_says_in_english_how_the_agent_ended_and_what_the_check_found` (`:648`), same decode | **Possible real Windows runtime bug** |
| 7 | `tests/test_file_tasks.py::test_an_office_run_opens_a_fresh_file_closes_the_app_and_then_reads_the_file[excel-filter-<lambda>]` (`:886`), cp1252 | **Possible real Windows runtime bug** |
| 8 | `tests/test_first_look.py::test_the_app_the_request_names_is_read_first_through_the_model_s_own_checks` (`:227`), extra `_read_within: 6000` | Test/CI environment (patched-driver metadata) |
| 9 | `tests/test_instant_pages.py::test_selected_browser_uses_the_same_isolated_profile_in_both_windows[brave]` (`:415`), `.EXE` vs `.exe` | **Possible real Windows runtime bug** |
| 10 | `tests/test_listing_driver_print.py::test_the_first_look_reads_the_app_the_request_names_whatever_the_driver_prints[prints-itself]` (`:93`), extra `_read_within: 6000` | Test/CI environment |
| 11 | `tests/test_listing_driver_print.py::test_the_first_look_reads_the_app_the_request_names_whatever_the_driver_prints[prints-nothing]` (`:93`), extra `_read_within: 6000` | Test/CI environment |
| 12 | `tests/test_open_first.py::test_open_and_work_the_brain_starts_with_the_app_open_and_read_and_is_told_so` (`:192`), extra `_read_within: 6000` | Test/CI environment |
| 13 | `tests/test_session.py::test_using_the_mouse_pauses_before_a_click_and_resume_carries_on[step0]` (`:762`), missing `resumed` event | Test/CI environment |
| 14 | `tests/test_session.py::test_using_the_mouse_pauses_before_a_click_and_resume_carries_on[step1]` (`:762`), same | Test/CI environment |
| 15 | `tests/test_session.py::test_resume_starts_a_new_grace_period` (`:773`), `1 == 2` fake `Hands.starts` | Test/CI environment |
| 16 | `tests/test_session.py::test_a_follow_up_while_paused_for_your_hands_means_the_step_does_not_run` (`:1909`), `Scripted._runs.pop(0)` `IndexError` | Test/CI environment |
| 17 | `tests/test_slow_click.py::test_the_page_opens_in_a_window_of_its_own_on_each_system[linux-linux-chrome-shows2-True]` (`:388`), missing `--force-renderer-accessibility` | Test/CI environment |
| 18 | `ERROR at teardown of test_a_follow_up_while_paused_for_your_hands_means_the_step_does_not_run` (`tests/conftest.py:183`), `failed.reason: pop from empty list` | Test/CI environment (consequential to #16) |

Totals: 12 test/CI-environment entries, 6 possible real Windows runtime bugs not
ruled out; **no entry is claimed as a confirmed runtime bug**. None was caused by
our changes (`git diff --name-only ca339334..HEAD` has no `bridge/`, `qa/`,
`scripts/` or `tests.yml` path).

### Flaky tests — reported separately, never skipped or loosened

- `tests/test_one_session.py::test_the_words_wait_until_the_model_has_the_picture`
  (`:1551`): `asked - shown = 0.187` vs `>= 0.19`; failed attempt 1 and docs
  run, passed attempt 2.
- `tests/test_x11.py::test_active_window_notifications[after|unrelated|gap|timeout|lost]`
  (`:188`, `:207`): `remaining = 0.20000000000004547 <= 0.2` (`x11.py:249`);
  5 parametrizations failed on attempt 2 only.

### Merge gate (decision rule, no implementation)

- The **five main jobs must be green**: `core-windows`, `windows-exe`,
  `overlay-windows`, `bridge-windows`, `driver-patches-windows`.
- `bridge-pytest-312` must have **no failure outside the baseline**: compare
  nodeid **and** error text from `pytest-312.xml` /
  `logs/bridge-pytest-312.txt`; any new nodeid, collection/teardown error, or
  **changed error for a baseline test counts as new**, even when the nodeid is
  already in the baseline. Known flaky signatures are accounted for in the
  separate list above.
- This is a comparison rule, **not** `continue-on-error`, not an ignored exit
  code, not a shortened test list, no skip/xfail/retry/threshold widening.
  Every test still runs and logs are still uploaded; the workflow's own
  conclusion stays red while the baseline exists — the gate decision comes from
  the baseline-aware comparison. Flaky failures are reported separately in each
  handoff with their run IDs.

### `_read_within` — design proposal only

`DEPENDENCY_AUDIT.md` § "Handoff" gives the full D-RW design: one capability
source (`offers_read_within()`), one injection point
(`RealAgent._with_read_within`, first look only, non-negative int ms), test
fakes stripping the documented hidden-argument set and recording hidden metadata
in a separate field, a capability matrix covering both True/False branches in
CI, no hidden key in logs/sentences/authorizer text, and verification commands
after approval. Alternatives rejected: remove the deadline, always send the key,
or add a product env override. **No code, test or workflow change was made**;
the four `_read_within` baseline failures remain unfixed.

### What I did not run (Task 4)

No `cargo audit`/`cargo tree`/`cargo deny`, no `npm ci`/`npm ls`, no `pip
install`/`pip list` against a resolved project environment, no OSV query, no
Windows-only package check, no `actionlint`, no new CI run, no dependency or
workflow change, no F-01/F-02/F-04 fixes, no OmniRoute script or Task 6
proposal. `CLAUDE_REPORT.md` was regenerated for this step.

## F-01 — one-time migration of older installs: DONE, STOPPING FOR REVIEW

User task: one-time migration for settings from older installs. Set
`confirm_risky=true`, `confirm_all=true`, `voice_approvals=false`,
`keep_history=false`, `check_updates=false`; keep all other settings; record that
it ran so later user choices are not overwritten; show a notice saying what
changed; if reading or saving fails, do not let the agent run with old unsafe
values and do not destroy the existing file. Rust tests for: old file, fresh
install, second launch, a later user opt-out, a corrupt or read-only file, and a
failed write. No dependency or workflow changes. Apply the merge gate, push,
give the commit hash and run URL, stop for review.

**Commits and run:** `36729ee4e63128040a96a85b6fbb918679cfdf98` (implementation +
8 Rust tests) and `164d4b45ee867e87c3ae73e02f05e1495cf6923f` (test-assertion type
fix caught by Windows CI). Pushed with ordinary `git push origin
arena/9a025b34-skydive` (`2d99a65..36729ee`, `36729ee..164d4b4`); no merge,
release, force-push, dependency or workflow change. **Run URL:
https://github.com/cali009/Skydive/actions/runs/53189082823** (for `164d4b4`).
The first run `53188575971` for `36729ee` failed at `cargo test` with four
`E0308` mismatches (`Option<String>` vs `Option<&str>` in the new test helper),
was cancelled when the fix landed, and was fixed by `164d4b4`; the failed run is
not hidden or retried.

**What the code does** (`src-tauri/src/settings.rs`, `src-tauri/src/app.rs`, both
locales, `docs/privacy.md`):

- `FileStore::migrate_safer_defaults(running)` reads the file as raw JSON fields
  (`fields()?`); `Ok(None)` (fresh install) or an existing `safetyDefaultsAt`
  marker → `Ok(false)`. Otherwise it sets the five safe values, inserts
  `safetyDefaultsAt: running` and writes through the existing atomic
  `write()`/`replace()` path, **keeping every other field including unknown
  keys** from a newer version. `ensure_safer_defaults` is called at startup after
  `note_version`/`move_work_in_background`/`note_unnamed_entry`, before
  `InForce::new(store.load())`; `Settings::safety_defaults_at` is preserved by
  `from_window`, so a save from the settings window cannot drop the marker.
- `Ok(true)` announces `core.settings.saferDefaults`: both confirmations on,
  voice approvals / History / daily update check off, other choices kept, only
  once, and where to change them. The announcement is delivered once through the
  existing bar-notice path (`unread_settings` → `untold_notice` →
  `src/main.ts` → `controller.ts`), in en and zh-CN; both locale strings appear
  in `tests/__snapshots__/settings.en.txt`. The new on-disk field is named in
  `docs/privacy.md`.
- On any read or write error, `ensure_safer_defaults` sets `blocked=true`,
  replaces `Known` with `Settings::careful()` (`was_wrong=true`), announces
  `core.settings.saferDefaultsBlocked` with `{error}`, and **holds the agent**:
  `load()` returns careful values without reading the file, `save()` refuses to
  write, and `start_bridge` returns early. The existing file is left exactly as
  it was (no `keep_copy`, no truncation); a later restart can migrate it.
- `FileStore::fail_write` (set only by tests) makes `write()` return an error; the
  field and the guard are compiled in normal builds too, so the tested failure
  path is the real one.

**Rust tests (8, all in `src-tauri/src/settings.rs`):**
`an_older_install_gets_only_the_five_safer_choices_and_records_it_ran`,
`an_older_install_is_told_once_what_the_migration_changed`,
`a_fresh_install_needs_no_migration_and_starts_with_the_safe_defaults`,
`a_second_launch_does_not_migrate_or_announce_again`,
`a_later_opt_out_is_not_overwritten_by_the_next_launch`,
`a_corrupt_settings_file_is_left_alone_and_holds_the_agent`,
`a_read_only_settings_file_is_left_alone_and_holds_the_agent`,
`a_failed_write_leaves_the_old_file_and_holds_the_agent_until_the_next_start`.
The old-file fixture includes the model, `pauseOnInput`, a shortcut,
`lastVersion` and an unknown `fromANewerVersion` key; they are asserted
preserved. The failure tests assert the original bytes survive and a blocked
save fails, plus a successful migration on a restart.

**Verification:** Windows `core-windows` `cargo test --lib ... --quiet` green with
**606 lib tests (604 passed, 0 failed, 2 ignored)**, up from **598** in run
`53154891796` — exactly the 8 new tests; `cargo clippy --quiet -- -D warnings`,
the schedule check, `python -m unittest discover -s scripts/tests` and the
ignored `timer_bridge` test all green in that job. Locally: `npm ci` (72
packages, 0 vulnerabilities), `npx tsc --noEmit` (0),
`npx vitest run tests/screens.test.ts -u` (28 passed, 1 snapshot updated), full
`npx vitest run` (88 files / 2956 tests), locale JSON loads, `git diff --check`
clean. `python3 -m unittest discover -s scripts/tests` locally ran 236 tests with
21 `FileNotFoundError: 'cargo'` errors and 8 skips because this sandbox has no
Rust toolchain — not a product failure; the same suite is green in CI.

**Merge gate result (run `53189082823`):** the five main jobs — `core-windows`,
`windows-exe`, `overlay-windows`, `bridge-windows`,
`driver-patches-windows` — are **green**. `bridge-pytest-312` is red with
**22 failed, 36160 passed, 292 skipped, 47 xfailed, 1 error**; the signed job
log and `logs-bridge-pytest-312` artifact (ID `18422622377`) were examined. The
22 = **17 deterministic baseline failures** + **5 known-flaky `test_x11.py`
parametrizations**, and the 1 error is the baseline teardown error
(`tests/conftest.py:183`, `failed.reason: pop from empty list`). Every baseline
nodeid and error signature from `DEPENDENCY_AUDIT.md` § "Handoff" was compared
against the failure reports: the same `WinError 2` wording, cp1252
`UnicodeEncodeError`/`UnicodeDecodeError` positions, `.EXE` casing diff,
`_read_within` extra key, `resumed`/`steer` event assertions,
`--force-renderer-accessibility` and the teardown text. One timing-derived
number differs in a baseline signature: `test_first_look.py:227` showed
`'_read_within': 5984` here (the other three showed 6000); `real_agent.py:646`
computes that value from `time.monotonic()` on every run, so it is the same
extra-key signature, not a changed cause — recorded here rather than ignored.
**No new nodeid, no new collection/teardown error, no changed error for a
baseline test.** No test was skipped, loosened, xfailed, retried or had its
failure ignored; `continue-on-error` was not added and the workflow was not
changed. The job's own conclusion stays red while the baseline exists, as the
gate anticipates.

**Flaky tests for this run (reported separately):** the five
`test_x11.py::test_active_window_notifications[after|unrelated|gap|timeout|lost]`
parametrizations (`tests/test_x11.py:188,207`, `x11.py:249`,
`remaining = 0.20000000000004547 <= 0.2`) failed in run `53189082823`; they had
passed in two of the three baseline runs. `test_one_session.py:1551`
(`0.187 >= 0.19`) passed in this run. Both signatures are already recorded in
`DEPENDENCY_AUDIT.md`; they were not skipped or loosened.

### What I did not run (F-01)

No local `cargo test`, `cargo clippy`, `cargo fmt` or `rustfmt` (no Rust toolchain
in this sandbox), no local `scripts/test.sh`, no local Python 3.12 bridge pytest
(3.11 venv cannot collect the 3.12-only tests), no live app/UI check of the two
notices on a real older install, no installed-binary or installer run, no merge,
release or force-push, no F-02 design/fix, F-04 fix, or Tasks 5/6. Rust checks
were verified only through the Windows CI run above. `CLAUDE_REPORT.md` was
regenerated for this step.

## F-02 implementation — DONE (approved design), STOPPING FOR REVIEW

The user approved `F02_DESIGN.md` with conditions: counts mode by default and **no
full/unsafe logging mode**; the `0119` driver patch plus a small bridge change;
fail closed (sanitizing, caps or permissions fail → no log); do not read, change
or delete existing logs but show their location in the docs and release notes;
run fake-secret tests on Windows CI and list any output that could not be tested;
draft the upstream issue but do not post it; no dependency or workflow changes
(ask if either becomes necessary); apply the merge gate, push, give the commit
hash and run URL, then stop. The corrupt-settings notice fix and F-04 are
separate tasks after review.

What landed in this commit:

- `scripts/computer-use-patches/0119-count-only-driver-journal.patch`: only the
  pinned driver's `interface_adapter/mcp/diagnostics.py` and its own test files.
  `COMPUTER_USE_LOG_MODE=counts` by default, `off` creates nothing, no
  full/unsafe mode. Allow-list at `_record`, `record_pipeline`,
  `record_observation`, `flush`: fixed words/ids/counts/durations; code, titles,
  content, results, params, presentation, observed, free reasons, exception
  messages, stderr frames and encoded observation bytes dropped; derived
  `code_len`, `title_len`, `methods`, `text_len`, `image_bytes`, `block_count`,
  `resultBytes`, `stderrCause`, `stderrFrameCount`. Errors, crashes/restarts and
  debug covered; unknown kinds get no line; non-fixed values fail closed. Caps
  16 KiB/line, 8 MiB rotate, 64 MiB folder, 500 files, 7 days, own-name pruning;
  protected Windows DACL via `icacls`/`whoami` (current user + SYSTEM, no
  inheritance), POSIX `0700`/`0600`; any cap, permission or sanitizer failure
  sets an error-kind name and disables the journal.
- Bridge: `bridge/openskydive_bridge/jiuwen_agent.py` `counts_log_env()` /
  `with_driver_env()` set `COMPUTER_USE_LOG_MODE=counts` and
  `COMPUTER_USE_LOG_DIR` to `<app data>/dev.thinkflowlab.openskydive/driver-logs`
  (Windows `%APPDATA%\dev.thinkflowlab.openskydive\driver-logs`).
  `qa/live/driver_actions.py` reads fixed `methods` words instead of code.
  Bridge tests updated/added.
- Docs and release notes: `docs/privacy.md` (new folder named per `AGENTS.md`,
  legacy folder location and manual removal), `README.md`, `README.zh-CN.md`,
  `docs/benchmarks.md`, `docs/live-voice.md`, `SECURITY_AUDIT.md` (F-02 fixed),
  `docs/release-notes-f02.md` (draft release text with legacy log location and
  the list of outputs the fake-secret tests could not cover). The release job's
  generated `notes.md` in `.github/workflows/build.yml` was **not** changed;
  no dependency or workflow change.
- Patch series upkeep required by `scripts/computer-use-patches/README.md`:
  `SETUP_VERSION` 97 → 98 in `scripts/start.sh`, an `UPGRADING.md` row, a
  README bullet, and the patch note with `Driver commit`, `Upstream: TODO` and
  `Remove when`. `scripts/ci_patch_tests.py` auto-discovers the new test files
  (85 files), so the `driver-patches` job runs the fake-secret tests on Windows
  and Linux without a workflow edit. The upstream issue is drafted in the patch
  note and `F02_DESIGN.md`; **not posted**.

Local checks: 59 driver tests + 2 subtests (including
`tests/unit_tests/test_journal_counts.py`: a fake secret through the real worker,
every file and captured console output searched), 18 `test_driver_actions.py`,
23 `test_computer_use_patches.py` (patch applies twice to the pinned commit),
15 `test_ci_*.py`, 236 `scripts/tests` with the 21 known `cargo`-missing errors.
Local Python is 3.11, so the whole bridge suite cannot be collected here; the
Windows 3.12 CI run is the evidence. No existing log was read, changed or
deleted. The corrupt-settings notice fix and F-04 were not done.

### Windows CI gate (F-02)

Implementation commit `c3bb8175f50df07dd9b37f4d143b9d52691b6101`, run
https://github.com/cali009/Skydive/actions/runs/53225362655: all five main jobs
green (`core-windows`, `windows-exe`, `overlay-windows`, `bridge-windows`,
`driver-patches-windows`), including the fake-secret patch tests on Windows.
`bridge-pytest-312` (job `164825676412`) reported `18 failed, 36166 passed,
292 skipped, 47 xfailed, 2965 warnings, 1 error in 1814.76s`: the same 17
deterministic baseline failures and the same teardown error, with unchanged
error text, plus **one known-flaky failure reported separately**:
`tests/test_warm_on_speech.py::test_what_an_earlier_task_is_owed_is_still_said_after_a_worker_is_let_go[RealAgent]`
(`assert ['reset', 'warm'] == ['warm', 'reset']`). It passed in every earlier
completed whole-suite Windows run; its `KEEP_S=0.02` / `asyncio.sleep(0.06)`
race and the stand-in `Driver` are recorded in `DEPENDENCY_AUDIT.md`'s flaky
table. `_read_within` was `6000` in this run (the clock-derived `5984` variance
seen in the F-01 final run is disclosed there). No new collection error, no
changed baseline error and no failure outside the baseline plus the
separately-reported flaky signature; no test was skipped, loosened, retried or
marked xfail, and no workflow or dependency was changed. The baseline commit
`b243af6`'s completed full run `53197711167` had 18 failures too — 17 baseline
plus the other known flake — which is the comparison control for this gate.

## F-04 — HTTPS for remote custom servers: DONE, STOPPING FOR REVIEW

The user accepted the corrupt-notice fix and asked for F-04 only. No dependency
or workflow change, no Task 5/6 work. The rules are: HTTPS for remote custom
servers; plain HTTP only for true loopback (`localhost`, `127.0.0.0/8`, `::1`),
so OmniRoute at `http://localhost:20128/v1` still works; validate before any key,
audio or screenshot is sent, including saved settings and environment overrides
(F-13 reviewed); refuse look-alike hosts and credentials in the address; no
redirect to an unapproved or non-HTTPS address; a system proxy must not carry
loopback traffic off the PC; both HTTP and WebSocket connections; clear error and
a test for each case.

**What changed:**
- `bridge/openskydive_bridge/model_config.py`: `checked()` is the one check for a
  chosen address, called by `_custom` (`OPENSKYDIVE_API_BASE`), the no-key
  providers' `OPENSKYDIVE_SERVER_URL`, and `gateway()` (also
  `OPENSKYDIVE_GEMINI_URL` with `wss`/`ws`). It reads the literal host, not a URL
  parser's normalised one, so short numeric forms, trailing dots, IDN and names
  such as `localhost.example.com` / `127.0.0.1.example.com` are refused as
  look-alikes; userinfo, `?`, `#`, `%` in the authority and out-of-range ports are
  refused too. `ModelSettings.no_redirects` marks every chosen address.
- `real_agent._reach`, `doctor._ping`, `model_proxy.give_to` and the new
  `ws_connect.without_redirects` (used by `live_gemini`, `live_brain`,
  `live_qwen`, `live_openai_realtime`, `minicpm_session`): a chosen address's
  client and setup check follow no redirect, a loopback address gets no proxy at
  all, and an openJiuwen client whose mounts/redirects cannot be controlled is
  refused rather than trusted. `voice_proxy.proxy_for` keeps loopback WS direct.
- `src-tauri/src/address.rs` (new), `settings.rs::check_since`,
  `app.rs::store_key`, `src/settings/modelPicker.ts`: the same rules are applied
  before an address or its key is saved in the core and in the Settings form.
- Clear errors `failed.badAddress` (rewritten) and `failed.addressUnsure`, with
  the zh-CN translations and the Settings copy updated; the behaviour is named in
  `docs/privacy.md`, `docs/models.md` and `SECURITY_AUDIT.md` §§ F-04/F-13.
- Tests for each case: `bridge/tests/test_address_policy.py` (new), additions to
  `test_model_config.py`, `test_model_proxy.py`, `tests/modelPicker.test.ts`,
  `src-tauri/src/address.rs` and `settings.rs` tests; `test_gateway.py`,
  `test_live_gemini.py`, `test_chat_wire.py` and the screen snapshots kept up to
  date. Existing proxy stand-ins that use plain HTTP to a name that resolves
  nowhere now give the client unchecked `ModelSettings` (their subject is proxy
  choice, not address policy); no test was skipped, loosened or xfailed.

## Corrupt-settings notice + F-02 fallback check: DONE, STOPPING FOR REVIEW

The F-01 blocked notice was actionable for permissions but not for broken JSON: it
named no file, gave no repair steps, and `--doctor` printed nothing useful. F-02's
`safe_value()` also had a catch-all (`_IDENT`) for string fields without a listed
format, so a password-shaped word in e.g. a pipeline `branch` reached the journal.

**What changed (no dependency or workflow change):**
- `core.settings.saferDefaultsCorrupt` (en + zh-CN) is the corrupt-file notice: it
  names `{path}` and `{place}` (line/column), says the file was left exactly as it
  is and that openSkydive will not delete, replace or overwrite it, and gives only
  manual repair steps (close the app, copy the file yourself, fix the copy's JSON
  in a text editor, put it back at the same path when ready, restart). The agent
  stays held on every read/write failure; `load()` still returns careful values
  and `save()` still refuses to write. `--doctor` prints the same read-only notice.
- `core.settings.saferDefaultsBlocked` (en + zh-CN) now names `{path}` too, keeps
  its `{error}` and permission steps, and states that the file is not deleted or
  overwritten. `FileStore::json_place()` and `corrupt_notice()` are read-only;
  `ensure_safer_defaults` picks the corrupt notice when JSON cannot be parsed and
  the permission notice otherwise, and sets `blocked` exactly as before.
- Patch `0119`: `safe_value()` has no string catch-all now — a field without a
  fixed vocabulary or strict format returns `_DROP`. `branch` uses a fixed set of
  the driver's declared labels (`_BRANCHES`), `cleanup`/`dispatch` use fixed words
  from the driver's own enums, and ids/versions/timestamps/exception names keep
  their strict formats; `identifiers()` keeps `_IDENT` for declared `path` lists.
  An unlisted word in a canonical pipeline line refuses the journal (fail closed).
  Patch regenerated from the state after patches 0001–0118; no new patch, no
  `SETUP_VERSION` or `computer-use.ref` change.

**Tests:** three Rust unit tests added/updated in `settings.rs` (path, line/column,
repair words, unchanged bytes, no `settings-unreadable.json` copy, agent held,
`save()` refuses, read-only doctor notice, valid file gets no corrupt notice);
three driver tests in `tests/unit_tests/test_journal_counts.py` check that
`SECRET`/`"hunter2"` are `_DROP` in unlisted string fields, that fixed words and
strict formats still pass, and that a password-like word in a canonical line or
pipeline event is dropped with no secret in any file. Snapshot
`tests/__snapshots__/settings.en.txt` regenerated for the two new/updated texts.

**What was not run:** no Rust toolchain here, so `cargo test`/`clippy` are CI-only;
the full Python 3.12 bridge suite cannot be collected locally (Python 3.11); no
app, driver or `--doctor` process was launched, no real (non-test) settings file
was read, changed or deleted, and no existing log was touched. Local checks:
`npm ci` 0 vulnerabilities, `tsc --noEmit` 0, `npx vitest run` 88 files / 2956
tests, `tests/screens.test.ts -u` 28 passed, 23 patch-apply tests OK with
`OPENSKYDIVE_CU_CHECKOUT`, `ci_patch_tests.py` still 85 files, driver fake-secret
suite 13 passed, five affected suites 53 passed + 2 subtests, all 85 patch-test
files 12 env-only Rust-extension failures / 2284 passed / 201 skipped / 653
subtests, `scripts/tests` 236 with 21 `cargo`-missing errors, ruff `E9,F` clean.

## F-02 — design proposal only: DONE (report only), STOPPING FOR REVIEW

User task: propose the F-02 design, no code changes, report only. Requirements:
by default the driver log must not contain typed text, passwords, step code,
message contents or screenshots; cover errors, crashes and debug output too; say
how existing logs are handled and do not delete them without asking; add size and
age limits for new logs with safe Windows permissions; show whether the external
pinned driver needs a patch, configuration or upstream change, with maintenance
cost; include tests that type a fake secret and search every output for it; also
note whether the F-01 "blocked" notice tells the user how to recover from a
corrupt or read-only settings file.

**Deliverable:** `F02_DESIGN.md` (9 sections). No code, test, patch, dependency,
workflow, settings or behaviour-documentation change; only this handoff, that
report and the regenerated `CLAUDE_REPORT.md` were written. Evidence comes from
in-repo files and a read-only fetch of the pinned driver commit
`0f3daaae03bba12aac3d78c89679f51e3bdda9b2` into `/tmp` (not the workspace).

Summary of the design (full detail in the report):

- **Default `counts` mode** enforced by an allow-list at the four journal choke
  points in the driver's `interface_adapter/mcp/diagnostics.py` (`_record`,
  `record_pipeline`, `record_observation`, `flush`): fixed words, ids, counts and
  durations only; drop `code`, `title`, output/result text, `params`, `presentation`,
  `observed`, free `reason`/`detail`/`str(error)`/`logError`, and the encoded
  observation `result` bytes; unknown event kinds fail closed. `off` mode creates
  nothing; an unsafe `full`/trace mode would be developer opt-in, documented and
  still capped/ACL-protected. Errors, crashes (bounded `stderrSummary`/frames) and
  debug output are in the allow-list and the secret-scanning tests.
- **Limits for new logs:** 16 KiB/line, 8 MiB/file rotation, 64 MiB folder, 500
  files, 7 days, pruning only own-named regular files in the new folder oldest
  first, fail closed if a cap or ACL cannot be enforced. Mirrors
  `bridge/openskydive_bridge/run_log.py` (7 days, 2000, own-name regex, `off`).
- **Windows ACL:** new folder `%APPDATA%\dev.thinkflowlab.openskydive\driver-logs`
  set by the bridge's `COMPUTER_USE_LOG_DIR` (the driver forwards every
  `COMPUTER_USE_*` knob, `computer_use_agent/connection.py:131-145`); protected
  DACL with inheritance disabled, only the current user's SID + SYSTEM, with
  `(OI)(CI)` so files inherit; POSIX stays `0700`/`0600`. `icacls` is the
  preferred mechanism (no dependency change); `win32security` would need checking
  against `scripts/prune_runtime.py`'s `PYWIN32_NEEDED`.
- **Existing logs:** the legacy `%USERPROFILE%\.computer-use\logs` /
  `~/.computer-use/logs` files stay untouched, unread and undeleted; automatic
  pruning applies only to new logs. Any deletion or ACL change of legacy files
  needs an explicit user action with confirmation (precedent: Settings → History →
  Clear history) and the user's approval; the uninstaller is not changed.
- **Patch / configuration / upstream:** configuration alone cannot do it
  (`Journal` has no off switch, content policy, caps or ACL); recommended route
  is one new patch (`0119-…`, confined to `diagnostics.py`, which none of the 104
  existing patches touch) plus a small bridge env-var change, with an upstream
  issue and removal when a later pin has it. Cost: patch note, `SETUP_VERSION`
  bump (97), `UPGRADING.md` row, weekly `driver-develop.yml` conflict check,
  rebasing with the series on each pin move, CI's `driver-patches` /
  `driver-patches-windows` jobs (patch tests auto-discovered by
  `scripts/ci_patch_tests.py`, so no workflow change), and a small adjustment to
  `qa/live/driver_actions.py` because it parses `execution_start.code` for
  benchmark `driver_calls` (the design emits a fixed-word `methods` list instead).
- **Tests:** type a unique fake secret through the real driver and search every
  persisted/console output for it (journal and rotated files, legacy folder,
  stderr/stdout captures including chunked writes, `launcher*.log`, run logs,
  history, temp files, `*.dmp`/`*.log`, CI `logs/*.txt`, MCP `_meta`); repeat for
  an error step, a worker crash/restart, forced debug output, Windows/POSIX ACLs,
  caps with a fake clock, `off` mode, the benchmark reader and patch-series
  checks. The live `computer_use` code and the model conversation are the
  intended data path, not outputs — the tests assert typing still works.
- **F-01 blocked notice answer:** partly. It gives an actionable hint for a
  read-only/permission file ("Give your account access to the file and its
  folder, then start openSkydive again", both locales) and states no task starts;
  for a **corrupt** file it is misleading — granting access cannot repair JSON,
  no path or repair/move/reset instruction is given, `core.unread.*` repair
  guidance is suppressed because `untold_notice()` takes the announcement first
  and `load()` returns careful values early, `--doctor` prints an empty
  `problem()`, `save()` refuses writes, and a restart still holds the agent. A
  cause-specific notice is an F-01 follow-up needing its own approval, not part
  of the F-02 fix.

### What I did not run (F-02 design)

No driver, bridge or app run; no log produced, ACL inspected, crash dump captured
or secret-scanning test executed; the docs-only push starts another CI run, which
is not awaited or used as evidence. No patch written, no upstream issue filed, no
dependency/workflow change, no deletion or permission change of any existing log,
no F-04 fix, OmniRoute script or Task 6 proposal. `CLAUDE_REPORT.md` regenerated.

## Task 3–6 definitions (given in chat, no issue/file)

3. **DONE (report only)** — audit key storage, logs, data sent to providers, MCP,
   update checks and build downloads → `SECURITY_AUDIT.md` with file/line
   evidence, severity, confirmed/suspected status and proposed fixes; plus the
   older-install settings check and a proposal for the unrun Windows checks and
   the Python 3.12 pytest run. No code changes.
4. Audit npm, Python and Rust dependencies → `DEPENDENCY_AUDIT.md` with tool
   commands, versions, findings, proposed upgrades. No dependency changes
   without approval.
5. Verify OmniRoute at `http://localhost:20128/v1` with a text, an image and a
   tool call, harmless test data; CI cannot reach the user's localhost, so
   deliver a script. Done only when the user's results show all three.
6. Propose prioritized improvements (safety, reliability, speed) with effort and
   risk. No implementation.

## Open risks / notes

1. **F-01 (High, confirmed):** an existing `settings.json` from an older install
   kept the old risky values — the new defaults were not a migration
   (options in `SECURITY_AUDIT.md`). **Implemented in `36729ee` + `164d4b4`,
   verified by 8 Rust tests and Windows CI run `53189082823`, ACCEPTED by the
   user** (§ F-01 above). No merge/release was performed; the blocked notice's
   corrupt-file recovery gap is noted in § F-02 design. Without it,
   `keepHistory:true` /
   `checkUpdates:true` / MCP stayed on for those users, so F-03, F-04 and F-05
   stayed live for them.
2. **Behavioural consequences of the new defaults:** `confirm_all: true` asks
   before every click/keystroke until changed; `voice_approvals: false` disables
   spoken yes/no approvals; `check_updates: false` stops the daily GitHub update
   check; `keep_history: false` writes no History. Confirm these are intended as
   product defaults.
3. `bridge/.venv` is Python 3.11 while the CI jobs use 3.12; any local bridge
   pytest result here carries the syntax/tarfile caveats above.
4. Per `AGENTS.md`: safety behaviour in `gate.py`, `arbiter.py`,
   `hands_off.py`, `scope.py` must not be weakened; keys stay out of logs/text
   (`redact.py`); a new network destination must be named in `docs/privacy.md`.
5. Fork remote (`fork` → ThinkFlowLab/openSkydive) is local-only. No merges,
   releases or force-pushes; all commits/pushes are to
   `arena/9a025b34-skydive`.
