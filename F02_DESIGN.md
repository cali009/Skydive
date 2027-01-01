# F-02 design proposal — the computer-use driver's own log

**Report only. No code, test, dependency, workflow, settings or documentation-of-behaviour
change has been made.** This is a design for approval before any fix. Generated 2027-01-01
(UTC) on `arena/9a025b34-skydive` (HEAD at the time: `2817fb9`). Stopping for review.

## 0. Decision requested

Approve, amend or reject this design. If approved, the later F-02 fix implements it and stops
again for review. F-01 is accepted (`36729ee` + `164d4b4`); F-04 and Tasks 5/6 are not
started. Nothing here weakens `gate.py`, `arbiter.py`, `hands_off.py` or `scope.py`,
and no workflow change is proposed (the user's Option A exception is consumed).

### Evidence base

- In-repo: `SECURITY_AUDIT.md:106-131` (F-02, Confirmed/High),
  `docs/privacy.md:121-128,385-401,402-413,433,451`, `README.md:568`,
  `README.zh-CN.md:492`, `docs/benchmarks.md:408`, `docs/live-voice.md:90`,
  `scripts/computer-use.ref:6-7`, `scripts/computer-use-patches/README.md`,
  `scripts/computer-use-patches/UPGRADING.md`, `scripts/computer_use_patches.py`,
  `scripts/start.sh:32`, `scripts/ci_patch_tests.py`,
  `.github/workflows/tests.yml:466-547`, `.github/workflows/windows-safety.yml:148-228`,
  `.github/workflows/driver-develop.yml`, `bridge/openskydive_bridge/redact.py`,
  `bridge/openskydive_bridge/__main__.py:345-347`,
  `bridge/openskydive_bridge/run_log.py`, `bridge/openskydive_bridge/jiuwen_agent.py:94-101`,
  `bridge/openskydive_bridge/real_agent.py:1152-1173`, `bridge/pyproject.toml:7`,
  `scripts/prune_runtime.py:40-46`, `bridge/tests/test_runs_commands_mac.py:203-217`,
  `qa/live/driver_actions.py`, `qa/demo/run_demo.py:733`, `qa/live/bridge_task.py:307`,
  `src/settings/settingsView.ts:767-775`, `src-tauri/src/app.rs:1485-1488`,
  `AGENTS.md`.
- External, read-only: a fetch of the pinned driver commit
  `0f3daaae03bba12aac3d78c89679f51e3bdda9b2` (`openJiuwen-ai/computer-use`) from
  github.com. Line numbers below such as `interface_adapter/mcp/diagnostics.py:68-161`
  refer to that checkout, **not** to files in this repository. The driver is external and
  pinned; its source is not vendored here.
- **Not proven by a live run:** no driver/app was started, no log produced and no Windows
  ACL inspected. Findings below are from source and from the project's own privacy
  documentation; the "confirmed" status is that of `SECURITY_AUDIT.md`, not a new
  dynamic proof.

## 1. What is logged today, and why the default is unsafe

`Journal` (`interface_adapter/mcp/diagnostics.py:68-161`) is created once per MCP
session (`interface_adapter/mcp/session.py:87`). It always opens one
`<timestamp>-<uuid>.jsonl` file, by default under `COMPUTER_USE_LOG_DIR` or
`~/.computer-use/logs` (`%USERPROFILE%\.computer-use\logs` on Windows;
`diagnostics.py:69-92`). There is **no off switch, no size cap, no age cap and no
rotation**: `flush()` appends (`:144-157`), `record_observation()` writes raw result
bytes (`:126-142`), and `metadata()` only reports `logPath` or `logError` (`:159-161`).
`docs/privacy.md:385-401` says the driver never deletes them and they can reach many
gigabytes; `:451` says uninstalling leaves them.

Every write goes through one of four choke points: `_record()`/`record()` (`:94-124`),
`record_pipeline()` (`:97-99`), `record_observation()` (`:126-142`) and `flush()`
(`:144-157`). That is where a single policy can be enforced.

| What must not be in the log by default | Where it enters today | Evidence |
|---|---|---|
| Step code and typed text (passwords/private messages in that code) | `execution_start` writes `code` and `title` verbatim | `session.py:264`; `docs/privacy.md:388-395` |
| Message contents / window text / field text before and after typing | `output` and `execution_end` write text blocks; `record_observation` writes the native observation `result` bytes; `observation_captured` header can carry `presentation`/`observed` | `session.py:575-585,650-660,526`; `diagnostics.py:126-142`; `interface_adapter/mcp/runtime.py:510-520`; `docs/privacy.md:402-413` (up to 4096 characters per read, up to five reads per typing) |
| Screenshots | `output`/`execution_end` reduce image blocks to `mimeType` / byte count (`session.py:575-585,650-660`), and `worker_transport.py:194-230` encodes only `kind=observation` inspect results; source review found no pixel-bearing field in these paths | `docs/privacy.md:397` says "It holds no pictures". **Not dynamically proven**; the design enforces it structurally anyway |
| Errors | `worker_failure.reason`, `execution_reset.reason`, `application_activity_end.cleanup`, `command_end` results and `Journal._error = str(error)` (`logError` in MCP `_meta`) | `session.py:146,612,650,805`; `diagnostics.py:89,122,141,155-161` |
| Crashes | Worker stderr is already reduced to exception class name plus at most 32 file/line/function frames, and `worker_exit` records `stderrBytes`/`stderrSummary`/`stderrFrames`; unknown launch exceptions are reduced to `type(error).__name__` | `interface_adapter/mcp/worker_lifecycle.py:64-76,89-136`; `session.py:436-450`; `docs/privacy.md` does not describe this |
| Debug output | `pipeline` traces carry canonical fixed fields; upstream already redacts input text in `command_start` for `insert/replace/key/paste`; but `_LOG.debug(..., exc_info=True)` tracebacks reach stderr, and dev-only sinks exist (`OPENSKYDIVE_BRAIN_TRACE` writes requests and pictures, `isolated_launcher.py:256-270` writes free-form `launcher.log`/`launcher-trace.log`) | `interface_adapter/mcp/worker_transport.py:119-133`; `computer_use_engine/native/connection.py:840-856`; `docs/privacy.md:443-445`; `bridge/openskydive_bridge/redact.py` |

The bridge already protects **its own** stderr: `__main__.py:345-347` installs
`scrub_stderr`, and `redact.py` replaces known key values, shaped tokens and passwords
recognised in the user's words with `[redacted]`. Two limits matter for this design:
`Redactor` cannot know arbitrary typed text or window text, and `ScrubbedStream.write`
scrubs each write alone (a secret split across writes can pass — its own "ponytail"
comment says so). The driver's journal is a **separate process's file** and bypasses
that filter entirely. Therefore redaction at the bridge's stderr is not sufficient;
the driver's journal needs a source-side policy.

## 2. Target default: an allow-list at the journal's choke points

**Principle:** by default a log line is built from an allow-list of fixed words,
identifiers, counts and durations. Free-form strings are never copied from an event
into the journal. This is stricter than "redact known secrets": it cannot miss a
password shape, a message in another language or a screenshot encoded as base64.
Two modes only:

- `COMPUTER_USE_LOG_MODE=counts` — **default, set explicitly by the bridge**.
  Structured, fixed-word-only journal.
- `COMPUTER_USE_LOG_MODE=off` — no file at all (no `os.open`, no directory creation).
- Developer opt-in `full` (unsafe) is **not** proposed as a mode of the shipped app.
  If maintainers want one for debugging, it must be a separate, explicitly
  documented environment variable that cannot be set from Settings or MCP, with a
  warning in `docs/privacy.md` like the existing `OPENSKYDIVE_BRAIN_TRACE` warning.
  It must still honour the caps and ACLs below.

### Field policy (applied in `diagnostics.py`, to every line before any write)

| Event | Keep | Drop |
|---|---|---|
| `session` | `kind`, `sdkVersion`, `platform`, `python`, `globalInputAllowed` | — |
| `execution_start` | `kind`, `timestamp`, `executionId`, `code_len`, `title_len`, and a fixed-word `methods` list derived locally with an AST (see § 6) | `code`, `title` |
| `output` | `kind`, `executionId`, `type`, `mimeType`, `text_len`, `image_bytes` | `text`, `data`, `preview`, any free text |
| `execution_end` | `kind`, `executionId`, `durationMs`, `isError`, block type counts and lengths | `content` text |
| `command_start` / `command_end` | `kind`, `method`, `status`, `durationMs`, `timeoutMs`, fixed `kind`/`scope` words, `traceId`, `id` | `params`, `result`, `target`, `detail`, `error`, `presentation`, `observed`, `elementRefs` |
| `observation_captured` and encoded observation results | `kind`, `scope`, `view`, counts of nodes/sections, `operationId`, `operationElapsedMs`, `presentationPrepared` | the entire `result` byte block (`result_json`), `presentation`, `observed` |
| `pipeline` | the canonical fixed fields only (`worker_transport.py:119-133`) | anything outside the canonical field set; unknown keys fail closed |
| `worker_exit`, `worker_failure`, `execution_reset`, `application_activity_end` | `kind`, `returncode`, `phase`, `generation`, `pid`, `stderrBytes`, `stderrTruncated`, `stderrComplete`, `stderrSummary` (exception class), `stderrFrames` (file/line/function), `isError`, `durationMs`, `complete`, fixed status words | any free `reason`, `detail`, `cleanup` text, `str(error)`; `logError` becomes the exception's type name only |
| Any unknown/new event kind | **drop the line** (or a one-line `{kind, timestamp, dropped: <fixed word>}`) | all fields |

Implementation shape for the later fix: one `sanitize(event_or_line)` function in
`interface_adapter/mcp/diagnostics.py`, called at the top of `_record()`,
`record_pipeline()`, `record_observation()` and `flush()`; a size/rotation/ACL
helper in the same file or a new small module; no change to `session.py` call sites.
Because all four write paths are in `diagnostics.py` — a file **untouched by the
existing 104 patches** — this keeps the patch small and avoids the README's rule
that patches should not change the same lines as each other (`session.py` alone is
touched by 10 existing patches).

### Errors, crashes and debug output

- Errors: no `str(error)` in `_error`, `reason`, `detail` or `logError`; only exception
  type names and fixed words. `metadata()` must not return free text.
- Crashes: keep the existing bounded, source-free stderr reduction
  (`worker_lifecycle.py:110-136`); explicitly assert in tests that no raw traceback
  body, source line or account path reaches the journal. No new crash-dump sink is
  introduced; Windows WER/OS dumps are outside this project's code and are listed as
  an unproven area, not silently declared safe.
- Debug: `_LOG.debug(..., exc_info=True)` output goes to the driver's stderr, which
  the bridge relays through `ScrubbedStream`; the test in § 6 searches it. The
  design adds no `logging.FileHandler`, no `faulthandler`, no trace variables and no
  new opt-in file sink. Any future `full`/trace mode stays off unless a developer
  sets it, and is covered by the same ACL and size caps.
- Fail closed: if the allow-list cannot be applied (unexpected event shape, encode
  failure, sanitizer exception), the line is dropped and the journal records only a
  fixed-word marker. A sanitizer failure never falls back to writing the raw event.

## 3. Size and age limits, and safe Windows permissions

Apply to **new logs only** (files created under the new policy). Mirror the in-repo
precedent `bridge/openskydive_bridge/run_log.py:20-30,55-70,99-115`: an off switch,
a 7-day age limit, a count cap and pruning restricted to files whose names match
the tool's own pattern.

| Limit | Proposed value | Enforcement |
|---|---|---|
| Single line | 16 KiB | Longer lines are replaced by a fixed-word summary; never split and appended |
| Single file | 8 MiB | Rotate to a new `<timestamp>-<uuid>.jsonl`; never truncate or rewrite an existing file mid-session |
| Folder total | 64 MiB | Before creating each file, prune oldest-first by mtime until the total is under the cap |
| Number of files | 500 | Prune oldest first, together with the byte cap |
| Age | 7 days | Prune by mtime on session start and before rotation (`RunLog.MAX_AGE` is 7 days) |
| Naming / scope | own regex only, e.g. `\d{8}-\d{6}-[0-9a-f-]+\.jsonl` | Only matching regular files in this exact folder are ever removed; never follow symlinks/junctions, never touch files outside it |
| Failure to enforce | stop logging | If the cap, rotation or ACL cannot be established, `Journal` records `logError=<exception type>` and writes nothing (no unbounded fallback) |

**Where new logs go.** The bridge sets `COMPUTER_USE_LOG_DIR` to an
openSkydive-owned folder: `%APPDATA%\dev.thinkflowlab.openskydive\driver-logs` on
Windows, the equivalent application-data folder on macOS/Linux. The driver's
`computer_use_agent/connection.py:131-145` forwards every `COMPUTER_USE_*` knob to
the server even though stdio's default environment carries only OS basics, so a
`with_driver_env`-style bridge change (precedent:
`bridge/openskydive_bridge/jiuwen_agent.py:94-101`, `real_agent.py:1152-1173`) is
sufficient — no driver patch needed just to move the folder. An explicit developer
override of `COMPUTER_USE_LOG_DIR` may be honoured, but the allow-list, caps and ACL
checks still apply to it; the default never silently returns to
`%USERPROFILE%\.computer-use\logs`. QA/benchmark code reads the same variable
(`qa/live/driver_actions.py:57-59`), so it keeps working.

**Windows permissions.** `os.open(..., 0o600)` and `mkdir(..., mode=0o700)` in
`diagnostics.py:69-92` are POSIX-only semantics; on Windows the files inherit the
user folder's ACL (`docs/privacy.md:397-399`). The design sets, **before the first
file is created**, a protected DACL on the new folder: disable inheritance, grant
full control only to the current user's SID and `SYSTEM` (`S-1-5-18`), with
`(OI)(CI)` so new files inherit only those ACEs; on POSIX keep `0700`/`0600`.
Implementation options for the later fix, in order of preference: `icacls` (already
used as a Windows permission tool in `bridge/tests/test_runs_commands_mac.py:203-217`
and needs no dependency change), or `win32security` via `pywin32`
(`bridge/pyproject.toml:7`) — note `scripts/prune_runtime.py:40-46` prunes unused
pywin32 parts, so an import of `win32security` must be checked against
`PYWIN32_NEEDED` before relying on it in the installed runtime. If the DACL cannot
be set or verified, logging is disabled (fail closed), not continued with inherited
ACLs. No ACL change is made to existing files as part of this design (§ 4).

## 4. How existing logs are handled — no deletion without asking

- **Legacy logs are left alone.** All files already in
  `%USERPROFILE%\.computer-use\logs` / `~/.computer-use/logs` (one JSONL per session
  today) stay where they are, unchanged and unread by the new code. The pruning
  rules match only the new naming pattern in the new folder; no code path walks the
  legacy folder to delete, truncate, rotate or "clean up" files. Uninstalling still
  leaves them (`docs/privacy.md:451`); the uninstaller is not changed.
- **Automatic pruning is limited to new logs**, as explicitly requested by "size and
  age limits for new logs". This is the only deletion the fix may perform without a
  fresh approval, and its scope (own regex, own folder, oldest-first) is testable.
- **Deleting or changing legacy files requires an explicit user decision.** Proposed
  for the later fix, subject to approval: a one-time, user-initiated action in
  Settings → Privacy and safety ("Delete old driver logs") that first shows the
  count and total size and asks for confirmation before removing anything —
  precedent `Settings → History → Clear history`
  (`src/settings/settingsView.ts:767-775`, `src-tauri/src/app.rs:1485-1488`). A
  separate, optional "make the old files readable only by me" action could apply the
  protected DACL to legacy files **in place** without deleting them; it also needs
  approval. Until then, `docs/privacy.md` keeps telling users the manual location
  and that quitting openSkydive and deleting the files removes them.
- **Documentation when the fix lands** (not now): `docs/privacy.md`, both READMEs,
  `docs/benchmarks.md:408`, `docs/live-voice.md:90` and `SECURITY_AUDIT.md` F-02
  must state the new default, the new folder, the caps, the ACL, what happens to old
  logs and how to opt into unsafe debug output. `AGENTS.md` requires a new on-disk
  file/folder to be named in `docs/privacy.md` and in the pull request. New UI
  strings would also need en/zh-CN locale entries and the i18n/screen snapshot tests
  (`tests/i18n.test.ts`, `tests/hardcoded.test.ts`,
  `tests/__snapshots__/settings.en.txt`).

## 5. External pinned driver: patch, configuration or upstream change?

| Route | Can it meet the requirements? | Cost |
|---|---|---|
| **Configuration only** (`COMPUTER_USE_LOG_DIR`, an env override, an "off" trick such as pointing at an unwritable path) | **No.** `Journal` always writes; there is no content policy, no caps, no ACL/rotation. A failed `mkdir`/`os.open` only sets `_error` (`diagnostics.py:88-92,159-161`), which is an accidental failure mode, not a supported off switch. Redirecting to a locked folder helps permissions but leaves plaintext code, text and unbounded growth. | Low, but insufficient on its own; useful only as one part of the fix. |
| **Patch to the pinned driver** (`scripts/computer-use-patches/`) **+ small bridge configuration** | **Yes.** A new `0119-…patch` (next number; series currently ends `0118`) confined to `interface_adapter/mcp/diagnostics.py` adds the `counts`/`off` modes, the allow-list sanitizer, caps/rotation and ACL setup; the bridge sets `COMPUTER_USE_LOG_DIR`/`COMPUTER_USE_LOG_MODE` via the existing `with_driver_env` pattern. No dependency or workflow change. | See the maintenance cost below. |
| **Upstream change** (issue/PR to `openJiuwen-ai/computer-use`, then move the pin) | Yes, eventually, but openSkydive cannot control its timing, and F-02 stays unfixed until upstream lands **and** the pin moves. | No local patch to carry, but a full pin migration: `UPGRADING.md` steps 1-12 (rebase all 104 patches, release-check on all systems, demo replay, installer builds, compare task runs), change `scripts/computer-use.ref`, bump `SETUP_VERSION`. |

**Recommended:** the patch + bridge configuration route, with an upstream issue filed
in the same change, and the patch removed once a later pinned commit has the
behaviour (`Remove when:` note as required by
`scripts/computer-use-patches/README.md`). That is the repository's documented
mechanism for a pinned-driver change: "When it needs a change that upstream does not
have yet, the change lives here as a patch and is reported upstream as an issue."

**Maintenance cost of the patch route (explicit):**

1. Patch creation in a checkout of the pinned commit, tested on every system it
   touches; a note with `What`, `Default behaviour changed`, `Systems`, `Driver
   commit`, `Upstream`, `Remove when`; LF line ends; avoid lines other patches touch.
2. `SETUP_VERSION` bump in `scripts/start.sh` (currently 97), so each development
   setup re-runs `setup-agent.sh`; on macOS the rebuilt native helper may need
   Accessibility and Screen Recording granted again.
3. A row in `scripts/computer-use-patches/UPGRADING.md`; weekly
   `driver-develop.yml` re-checks the whole series against upstream `develop` and
   reports conflicts. Every pin move rebases this patch along with the other 103.
4. CI: `scripts/tests/test_computer_use_patches.py` checks each patch applies alone
   and in series (`driver-patches` in `tests.yml`, `driver-patches-windows` in
   `windows-safety.yml`); `scripts/ci_patch_tests.py` discovers test files from
   `+++ b/...test_*.py` lines in patches, so **new patch tests run in the existing
   Windows job without a workflow change**. Those jobs build the Windows driver and
   native helper, so an ACL/caps test can run on a real Windows runner.
5. Conflict risk is low but real: `diagnostics.py` has no existing patch, while its
   `dumps()` fast paths (`:26-58`) and `record_observation()` integrity digest
   (`worker_transport.py:228-230`) are subtle. Upstream changes to diagnostics are
   the most likely rebasing work. The bridge-side env change is a handful of lines
   and follows `with_prestart`'s precedent.
6. Downstream consumer cost: `qa/live/driver_actions.py:57-70` parses
   `execution_start.code` into fixed method names for `driver_calls` in
   `runs.jsonl`, used by `qa/demo/run_demo.py:733`, `qa/live/bridge_task.py:307`
   and `docs/benchmarks.md:408`. Removing `code` from the journal makes `methods()`
   return nothing. Emitting the fixed-word `methods` list from the sanitizer (§ 2)
   preserves the benchmark with a small, testable adjustment to that reader; the
   fix must include that adjustment and its tests.
7. No new dependency: `icacls` is part of Windows, `windows-sys`'s
   `Win32_Security` feature is already enabled in `src-tauri/Cargo.toml:54`, and
   `pywin32` is already a Windows bridge dependency. No workflow change, no
   secrets, no new network destination.

## 6. Tests: type a fake secret, then search every output for it

The central test types a **unique fake secret** (e.g. `OSD-F02-<uuid>-SECRET`)
through the real driver call, including into a password-like field where the
platform allows, then searches **every persisted/console output** for that exact
string (and its JSON/unicode-escaped forms, mirroring `redact.py`'s `_in_any_form`
idea). Search at least:

- every `*.jsonl` in `COMPUTER_USE_LOG_DIR` and in the legacy folder (to prove no
  new file leaks there), plus any rotated file;
- the driver process's and bridge's stderr/stdout captures (including a secret
  written in chunks, to catch `ScrubbedStream`'s per-write gap);
- `launcher.log`/`launcher-trace.log`, `runs` run logs, `history.jsonl`, the app's
  temp folders, any `*.log`/`*.dmp`/`*.txt` created during the run, and the CI
  `logs/*.txt` artifacts of the job;
- the encoded observation result and pipeline lines (parsed from the journal, or
  captured at the `Journal` boundary), plus MCP `_meta` `logError`/`logPath`
  values.

**Scope note:** the secret legitimately appears in the live `computer_use` call's
`code` (it must reach the field), in the model's conversation if a model is used,
and in the in-memory undo state. Those are the intended data path, not outputs;
the tests must assert that they still work (typing is not broken) while no
*persisted or printed* output contains the secret. Where a scrubber is expected to
act, the test accepts `[redacted]` but never the raw secret.

Test matrix (all in the eventual fix; no test written now):

| # | Scenario | Additional assertion |
|---|---|---|
| 1 | Normal typing of the fake secret, with a screenshot/read in the same call | No secret, no code, no window/field text and no image pixel/base64 marker in any output above; typing still reaches the field |
| 2 | A step that fails after the secret was typed (error path) | No secret in `worker_failure`, `execution_end`, `execution_reset`, `logError`, stderr traceback or MCP `_meta`; only exception types/fixed words |
| 3 | Worker crash / kill after typing, then restart | `worker_exit`/`worker_failure` hold only bounded summary/frames; no raw traceback body; caps still hold |
| 4 | Debug output: force `_LOG.debug(..., exc_info=True)`, a damaged line and an unknown diagnostic kind | Sanitizer drops unknown/free-form fields; no fallback to raw writes |
| 5 | Windows ACL | Folder DACL has inheritance disabled and only the current user's SID + SYSTEM; new files inherit; no `Everyone`/`Users` ACE; other-user read fails |
| 6 | POSIX permissions | `0700` folder, `0600` files (`docs/privacy.md:397-399`) |
| 7 | Caps with fake clock/files | 8 MiB rotation, 64 MiB folder cap, 500-file cap, 7-day age; only own-named files removed; legacy folder untouched; a cap/ACL failure disables logging |
| 8 | Off mode | `COMPUTER_USE_LOG_MODE=off` creates no folder and no file; typing still works |
| 9 | Benchmark reader | `qa/live/driver_actions.py` still produces fixed-word `driver_calls` from the sanitized `methods` list |
| 10 | Patch series | `scripts/tests/test_computer_use_patches.py` (applies alone/in series), new driver-side `test_*.py` auto-discovered by `scripts/ci_patch_tests.py`, bridge-side env-knob unit test |

Where these live: driver-side tests added by the patch (so `ci_patch_tests.py` picks
them up and the Windows `driver-patches-windows` job runs them), bridge tests in
`bridge/tests/`, and `scripts/tests/` for patch-series checks. Every test runs; none
is skipped, xfailed, retried or loosened to get a pass.

## 7. Does the F-01 "blocked" notice tell the user how to recover?

**Partly — yes for a read-only/permission problem, no for a corrupt file.**

- `src/i18n/en.json` → `core.settings.saferDefaultsBlocked` says:
  "openSkydive could not make the older install's settings safer ({error}).
  settings.json was left as it was, and no task will start until it can be read
  and saved. **Give your account access to the file and its folder, then start
  openSkydive again.**" The zh-CN string says the same. That is an actionable
  recovery hint for a read-only file or a folder ACL problem, and it correctly
  states the fail-closed behaviour.
- For a **corrupt** (invalid JSON) `settings.json`, granting access cannot fix it.
  The notice gives no path to the file, no repair/rename/move instruction and no
  in-app recovery; restarting just hits the same parse error. Evidence:
  `FileStore::ensure_safer_defaults` sets `blocked=true` and the announcement
  (`src-tauri/src/settings.rs:805-820`); `untold_notice()` takes that announcement
  first (`settings.rs:823-826`), and `load()` returns `Settings::careful()` early
  while blocked (`settings.rs:875-881`), so `problem()`/`untold_problem()` produce
  nothing; `--doctor` prints `store.problem()`
  (`src-tauri/src/app.rs:2836-2840`). `save()` refuses writes
  (`settings.rs:907-912`), and the corrupt-file test asserts a new start still
  `holds_agent()` (`settings.rs:2580-2593`).
- The existing `core.unread.*` strings do contain repair guidance
  (`core.unread.blocked`: "Or move the file away and choose again in Settings,
  which makes a new file"; `core.unread.copied`: "If you repair the file,
  openSkydive uses it the next time you open the bar"), but **they are not shown**
  in F-01's blocked path.

**Recommendation (design note only, no code):** a follow-up to F-01 should give a
cause-specific notice — read/parse failure vs permission/write failure — naming the
settings file's location and the manual options (repair the copy, move the file
away, or an explicitly user-approved reset), and have `--doctor` show it. That is an
F-01 follow-up requiring its own approval, not part of the F-02 fix. F-01's
fail-closed behaviour, marker and one-time migration should not be weakened.

## 8. What was not run / unverified

No code, test, patch, dependency or workflow change; no CI run was started for this
report beyond the docs-only push that carries it. No driver, bridge or app was run;
no Windows ACL, rotation, crash dump or stderr capture was produced; no upstream
issue was filed; no log was deleted or had its permissions changed. The pinned
driver source was fetched read-only from github.com into `/tmp` (outside the
workspace) for inspection; findings about its runtime behaviour come from source
and `docs/privacy.md`, not from a live reproduction. The six possible Windows
runtime bugs and the 17-failure baseline from `DEPENDENCY_AUDIT.md` are unchanged.

## 9. Acceptance checklist for the later fix (not implemented now)

1. Default `counts` mode: no typed text, passwords, step code, message/window/field
   contents or screenshots in the driver log, including error, crash and debug
   paths; verified by the secret-scanning tests above.
2. `off` mode creates nothing; any unsafe `full`/trace mode is opt-in, documented
   and still capped/ACL-protected.
3. Size, count and age limits with rotation and fail-closed enforcement, applied
   only to new logs with the tool's own file-name pattern.
4. Windows protected DACL (user SID + SYSTEM, inheritance disabled) set before the
   first file; POSIX `0700`/`0600`.
5. Legacy logs untouched; no deletion without the user's explicit confirmation;
   docs and PR name the new file/folder and the legacy handling.
6. One new patch in `scripts/computer-use-patches/` with the required note,
   `UPGRADING.md` row, `SETUP_VERSION` bump, upstream issue, patch tests discovered
   by `scripts/ci_patch_tests.py`, and no workflow or dependency change.
7. The five main CI jobs stay green and the baseline-aware merge gate is applied
   (no failure outside the 17 + 1 baseline and the recorded flaky signatures).
