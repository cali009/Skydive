# Report for Claude — decision brief after the F-02 implementation

Generated 2027-01-01 (UTC). Purpose: a factual, self-contained status report the
user can hand to Claude so it can decide the next steps. Everything below is
verified from the repository, the GitHub Actions API, the signed Windows job logs
and a **read-only** fetch of the pinned external driver; anything not run or not
verified is marked. This is a report, not an instruction to change anything.
The full design is `F02_DESIGN.md`; earlier detail is in `SECURITY_AUDIT.md`,
`DEPENDENCY_AUDIT.md` and `HANDOFF.md`.

## 1. Where the work stands

- Session branch: `arena/9a025b34-skydive` (fixed; no branch creation/renaming).
  Required work base `ca339334cdaa7a50ebb21c9f300434288925cea5`; `origin/main` is
  `ea707a0`, a README-only commit with unrelated history. No merges, releases or
  force-pushes.
- Completed, each with a review stop: 1 (`safer-defaults.patch`), 2, 2b, 3
  (report-only `SECURITY_AUDIT.md`, findings F-01..F-13), approved Option A (only
  `.github/workflows/windows-safety.yml` changed, `6b707c40`), Task 4 (report-only
  `DEPENDENCY_AUDIT.md` + baseline/gate, `2d99a65`), and F-01 (`36729ee` +
  `164d4b4`, 8 Rust tests, run
  https://github.com/cali009/Skydive/actions/runs/53189082823, gate applied).
  **F-01 is accepted.**
- **Current step: F-02 design approved and implemented, STOPPING FOR REVIEW.**
  Patch `0119-count-only-driver-journal.patch` (counts mode by default, no
  full/unsafe mode, fail closed, caps, protected Windows DACL), the small bridge
  env change, the benchmark reader's fixed-word `methods`, fake-secret tests in
  `tests/unit_tests/test_journal_counts.py` (auto-discovered for Windows/Linux
  CI), docs + `docs/release-notes-f02.md`, `SETUP_VERSION` 98 and an
  `UPGRADING.md` row. Old logs at `~/.computer-use/logs` /
  `%USERPROFILE%\.computer-use\logs` are untouched, unread and undeleted; their
  location and manual removal are in `docs/privacy.md`, the release-note draft
  and both READMEs. No dependency or workflow change, no upstream issue posted
  (draft only), no log read/changed/deleted. Full detail: `HANDOFF.md`
  § F-02 implementation and the `0119` patch note.
- **Current step: F-04 implemented, STOPPING FOR REVIEW.** The corrupt-settings
  notice fix was accepted; F-04 is done on its own. HTTPS for remote custom
  servers, plain HTTP/WS only for true loopback (OmniRoute keeps working), one
  shared address check before keys/audio/pictures are sent (saved settings,
  shell and environment overrides included), look-alike and credential-bearing
  hosts refused, no redirect off an approved address, no system proxy for
  loopback traffic, both HTTP and WebSocket clients, clear translated errors and
  tests per case. F-13's `OPENSKYDIVE_GEMINI_URL` was reviewed and uses the same
  check. No dependency or workflow change; no new network destination. Detail:
  `HANDOFF.md` § F-04 and `SECURITY_AUDIT.md` §§ F-04/F-13.
- **Next after review:** Task 5 (OmniRoute verification script; CI cannot reach
  the user's localhost, done only when the user's results show
  text/image/tool-call), then Task 6 (prioritized improvements, no
  implementation). Tasks 5/6 have not started.

## 2. What F-02 is and what the design proposes

*Approved with conditions:* counts by default and **no full/unsafe logging mode**;
fail closed; old logs untouched, unread and undeleted; fake-secret tests on
Windows CI; draft (not post) the upstream issue; no dependency/workflow changes.
The implementation tightens the design's bounded `stderrSummary`/frames to a
fixed exception name and a frame count, so no stderr words are written.

F-02 (Confirmed, High, `SECURITY_AUDIT.md:106-131`): the computer-use driver's
own JSONL journal at `~/.computer-use/logs` / `%USERPROFILE%\.computer-use\logs`
keeps step code, typed text and passwords in plain text, with no size limit and
no off switch; Private mode does not turn it off (`docs/privacy.md:385-401`).
Source: `interface_adapter/mcp/diagnostics.py:68-161` (`Journal`) and
`interface_adapter/mcp/session.py` (call sites) of the pinned driver commit
`0f3daaae03bba12aac3d78c89679f51e3bdda9b2` (`scripts/computer-use.ref:6-7`).

Design headings (full reasoning, tables and line evidence in `F02_DESIGN.md`):

1. **Default `counts` mode — allow-list, not redaction.** One sanitizer at the
   four journal choke points in `diagnostics.py` keeps only fixed words, ids,
   counts and durations. Drops `code`/`title` (`execution_start`), output and
   `execution_end` text, `command_start/end` `params`/`result`, the encoded
   observation `result` bytes, `presentation`/`observed`, and free `reason`,
   `detail`, `str(error)` and `logError`. Unknown event kinds fail closed. So by
   default no typed text, passwords, step code, message/window/field contents or
   screenshots; errors (`worker_failure`, `execution_reset`, `_meta`), crashes
   (bounded `stderrSummary`/frames) and debug output (`pipeline`,
   `_LOG.debug(..., exc_info=True)`, tracebacks reaching stderr) are covered.
   `off` creates nothing; the approved implementation ships **no** `full`/trace
   or unsafe mode at all. Crashes are bounded to a fixed exception name and a
   frame count rather than `stderrSummary` words. The bridge's `scrub_stderr` /
   `redact.py` protects only its own stderr and cannot know arbitrary text.
2. **Limits for new logs:** 16 KiB per line, 8 MiB per file with rotation, 64 MiB
   folder, 500 files, 7 days; pruning by mtime only on own-named regular files
   in the new folder, no symlinks/junctions; cap or ACL failure stops logging.
   Precedent: `bridge/openskydive_bridge/run_log.py` (7 days, 2000, own regex,
   `off`).
3. **Safe Windows permissions:** new folder
   `%APPDATA%\dev.thinkflowlab.openskydive\driver-logs`, set through
   `COMPUTER_USE_LOG_DIR` (`computer_use_agent/connection.py:131-145` forwards
   every `COMPUTER_USE_*` knob); protected DACL, inheritance disabled, only the
   current user's SID + SYSTEM with `(OI)(CI)`; POSIX stays `0700`/`0600`.
   Preferred mechanism `icacls` (no dependency change; used in
   `bridge/tests/test_runs_commands_mac.py:203-217`); `win32security` would need
   checking against `scripts/prune_runtime.py:40-46`.
4. **Existing logs:** legacy files stay untouched, unread and undeleted;
   automatic pruning applies only to new logs. No deletion or ACL change of
   legacy files without an explicit user action with confirmation (precedent
   Settings → History → Clear history) and approval; uninstaller unchanged.
   Docs to update when the fix lands: `docs/privacy.md`, both READMEs,
   `docs/benchmarks.md:408`, `docs/live-voice.md:90`, `SECURITY_AUDIT.md`.
5. **External pinned driver:** config alone cannot do it (`Journal` has no
   supported off switch, content policy, caps or ACL). Recommended: one new
   `0119-…patch` confined to `diagnostics.py` (untouched by the 104 existing
   patches), plus a small bridge env-var change via `with_driver_env`; file an
   upstream issue and remove the patch when a later pin carries it. Upstream-only
   route leaves F-02 unfixed until a pin migration.
   **Maintenance cost:** patch note (What / Default behaviour changed / Systems /
   Driver commit / Upstream / Remove when), `SETUP_VERSION` bump (97),
   `UPGRADING.md` row, weekly `driver-develop.yml` check, rebasing with the
   series on every pin move (`UPGRADING.md` steps 1-12: release-check, demos,
   installers, three systems), `driver-patches` / `driver-patches-windows` CI
   (patch tests auto-discovered by `scripts/ci_patch_tests.py`, so **no workflow
   change**), plus a small adjustment to `qa/live/driver_actions.py` because it
   parses `execution_start.code` for benchmark `driver_calls` — the design emits
   a fixed-word `methods` list instead. No new dependency.
6. **Tests:** type a unique fake secret through the real driver and search every
   persisted/console output for it and its escaped forms — journal/rotated/legacy
   files, stderr+stdout captures (including chunked writes to catch
   `ScrubbedStream`'s per-write gap), `launcher*.log`, run logs, history, temp
   files, `*.log`/`*.dmp`, CI `logs/*.txt`, MCP `_meta` — then repeat for an
   error step, worker crash/restart, forced debug output, Windows/POSIX ACLs,
   caps with a fake clock, `off` mode, benchmark reader and patch-series checks.
   The live `computer_use` code and model conversation are the intended data
   path, not outputs; tests assert typing still works. No test skipped,
   xfailed, retried or loosened.

## 3. F-01 "blocked" notice — answer to the user's question

**Partly: yes for read-only/permission, no for corrupt.** `core.settings.saferDefaultsBlocked`
(en + zh-CN) says "settings.json was left as it was, and no task will start until
it can be read and saved. Give your account access to the file and its folder,
then start openSkydive again." That is actionable for a read-only file or ACL and
correctly states the fail-closed behaviour. For **corrupt JSON** it is
misleading: access cannot repair it, no file path or repair/move/reset instruction
is given, `core.unread.*` repair guidance is suppressed because
`untold_notice()` takes the announcement first and `load()` returns careful
values early, `--doctor` prints an empty `problem()`, `save()` refuses writes,
and a restart still holds the agent (`src-tauri/src/settings.rs:805-826,875-881,907-912`,
`src-tauri/src/app.rs:2836-2840`, F-01 corrupt-file test). A cause-specific
notice is an F-01 follow-up needing its own approval, not part of the F-02 fix.
F-01's fail-closed behaviour, one-time marker and migration stay as accepted.

**Since this report, that follow-up is implemented** (`HANDOFF.md`, "Corrupt-settings
notice + F-02 fallback check"): a corrupt file now gets its own
`core.settings.saferDefaultsCorrupt` notice naming the path and line/column, with
only manual repair steps and an explicit "will not delete, replace or overwrite";
the permission notice names the path too; `--doctor` shows the corrupt notice;
the agent stays held and the file untouched. The same change removes F-02's
identifier-shaped string catch-all in patch `0119` in favour of fixed words and
strict formats, with tests that a password-like word is dropped.

## 4. Prior context that still constrains decisions

- Merge gate (unchanged): five main jobs green (`core-windows`, `windows-exe`,
  `overlay-windows`, `bridge-windows`, `driver-patches-windows`);
  `bridge-pytest-312` no failure outside the **17 upstream failures + 1 teardown
  error** baseline, comparing nodeid **and** error text; a changed error for a
  baseline test counts as new; flaky tests reported separately with run IDs;
  never skip/loosen/retry them; no `continue-on-error` or ignored exit. F-01's
  run `53189082823` passed the gate with 22 failed + 1 error = 17 baseline + 5
  known-flaky `test_x11.py` cases + baseline teardown; one timing-derived number
  in a baseline signature differed (`'_read_within': 5984` vs 6000, computed
  from `time.monotonic()` in `real_agent.py:646`) and was recorded, not ignored.
- Baseline classification: 12 test/CI-environment entries, 6 possible real
  Windows runtime bugs (5 cp1252/UTF-8, 1 `.EXE` casing) not ruled out, none
  confirmed or caused by our changes. `_read_within` (D-RW) is design only.
- `SECURITY_AUDIT.md`: F-01 High (implemented, accepted); **F-02 High** (this
  design); F-04 Medium (custom `http://` endpoint can send key + screenshots);
  F-03/F-05 Medium; F-06..F-11/F-13 Low; F-12 Suspected Low.
- `DEPENDENCY_AUDIT.md`: npm 0 vulnerabilities; Python no lock, one advisory at
  the top of allowed ranges (`pillow 13.0.0`, `CVE-2026-137940`); Rust custom
  RustSec matcher 7 hits around Linux-only `zbus 4.4.0`, unconfirmed by
  `cargo audit`. Audit gaps listed in that report.

## 5. What was not run / unverified

No driver, bridge or app run; no log produced, ACL inspected, crash dump captured
or secret-scanning test executed for the F-02 step; the docs-only push starts
another CI run, which is not awaited or used as evidence. No patch written beyond
`0119`, no upstream issue filed, no dependency/workflow change, no deletion or
permission change of any existing log, no OmniRoute script or Task 6 proposal.
Findings about the external driver come from a read-only fetch of its pinned
commit into `/tmp` (outside the workspace) plus `docs/privacy.md`, not a live
reproduction.

For F-04 the sandbox has no Rust toolchain and no Python 3.12, so `cargo test` /
`cargo clippy` and the full 3.12 bridge suite run only in Windows CI; a local
3.11 copy of the bridge with the one PEP 701 f-string rewritten in `/tmp` (not in
the workspace) let the previously uncollectable voice/proxy suites run. No app,
doctor or live WebSocket connection to a real server was launched. Full details
of what was and was not run go with the F-04 commit/run report.

## 6. Standing constraints

Work only on `arena/9a025b34-skydive`; no branch creation/renaming, merge,
release or force-push. Follow `AGENTS.md`; do not weaken `gate.py`, `arbiter.py`,
`hands_off.py`, `scope.py`; keys stay out of logs/text; name any new on-disk
file/folder and network destination in `docs/privacy.md` and the PR. No workflow
change again without asking (Option A exception consumed); no test may be
skipped, loosened, xfailed, retried or have its failure ignored to get a pass.
Stop for review after each task, update `HANDOFF.md` and regenerate this report,
and state what was not run. Local sandbox: no Rust toolchain and no Python 3.12;
CI is the source of truth for Rust and 3.12 pytest results.
