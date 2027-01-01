# HANDOFF — openSkydive Windows safety work

## Status: Tasks 1, 2, 2b and 3 done and pushed; STOPPING FOR REVIEW after Task 3. Tasks 4–6 not started.

The user supplied the full task definitions in chat (there is no issue or file for
them). Work proceeds in order with a review stop after each: 2b → 3 → 4 → 5 → 6.
Tasks 3–6 assume the new defaults; do not weaken `gate.py`, `arbiter.py`,
`hands_off.py`, `scope.py`; follow `AGENTS.md`; update this file after each task
and say what was not run. **The CI workflow `.github/workflows/windows-safety.yml`
can stay, but no workflow may be changed again without asking.**

## Current state

- **Base commit:** `ca339334cdaa7a50ebb21c9f300434288925cea5`
  ("[Fix] Count a short clear yes said while a question is read out (#1179)")
  — fetched from `https://github.com/ThinkFlowLab/openSkydive` (local remote `fork`).
- **Branch:** `arena/9a025b34-skydive` (session-pinned; `arena/windows-safety`
  cannot be created). Reset to `ca339334` so the work is based on exactly the
  requested commit.
- **Working tree:** clean; all work pushed to `origin/arena/9a025b34-skydive`.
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

### Task 2's other Windows checks — UNRUN (listed, as requested)

| Check | Where it lives | Status |
|---|---|---|
| TypeScript on Windows (`npx tsc --noEmit`) | `tests.yml` `overlay-windows` | **unrun** on Windows; passed on Linux here |
| Overlay on Windows (`npx vitest run`) | `tests.yml` `overlay-windows` | **unrun** on Windows; passed on Linux here |
| Bridge on Windows (Python 3.12 pytest list + `build-screen-stream-win.ps1`) | `tests.yml` `bridge-windows` | **unrun** |
| Driver on Windows (patched driver, `build_windows()`, `IntentTests.csproj`, directed-input tests) | `tests.yml` `driver-patches` windows leg | **unrun** |

They are unrun because they live in `tests.yml`, which only triggers on
`pull_request`, `push` to `main`, or `workflow_dispatch` — none available here
(see the two GitHub limits above) — and no workflow changes are allowed without
asking. `scripts/test.sh`'s Windows suites were not run either.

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

**Pre-merge proposal (not executed, no workflow change):** `.github/workflows/tests.yml` jobs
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
   keeps the old risky values — the new defaults are not a migration. Resolve
   before merge/release (options in `SECURITY_AUDIT.md`). This also keeps
   `keepHistory:true` / `checkUpdates:true` / MCP on for those users, so F-03,
   F-04 and F-05 stay live for them.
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
