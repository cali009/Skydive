# Report for Claude — decision brief after Task 4 (dependency audit)

Generated 2027-01-01 (UTC). Purpose: a factual, self-contained status report the
user can hand to Claude so it can decide the next steps. Everything below is
verified from the repository, advisory feeds, the GitHub Actions API and the
uploaded job logs; "unknown" and "not audited" items are explicitly marked. This
is a report, not an instruction to change anything.

## 1. Where the work stands

- Session branch: `arena/9a025b34-skydive` (fixed; do not create/rename branches).
  Base commit required by the user: `ca339334cdaa7a50ebb21c9f300434288925cea5`
  ("[Fix] Count a short clear yes said while a question is read out (#1179)").
  `origin/main` is `ea707a0`, a README-only commit with unrelated history.
- Work based on `ca339334` with the user-supplied `safer-defaults.patch` applied
  cleanly: `confirm_risky=true`, `confirm_all=true`, `voice_approvals=false`,
  `keep_history=false`, `check_updates=false`, `mic_on=true`; `#[serde(default)]`
  uses `Settings::default()` for missing keys. The patch remains untouched.
- Tasks completed, each with a review stop: 1 (patch), 2 (`core-windows` +
  `windows-exe` green, run
  https://github.com/cali009/Skydive/actions/runs/53093935254), 2b (finish the
  new defaults in TS fakes/welcome/overlay/docs including both READMEs; `tsc`,
  `vitest` 88 files/2956 tests, Windows CI green), 3 (report-only
  `SECURITY_AUDIT.md`, 13 findings F-01..F-13), the approved Option A (the
  unrun `tests.yml` Windows checks + full Python 3.12 pytest), and **Task 4
  (report-only `DEPENDENCY_AUDIT.md`, DONE, STOPPING FOR REVIEW)**.
- Latest pushed commit on GitHub: `2c1afc95` (HANDOFF update after Option A);
  the workflow change itself is `6b707c40`. Task 4 created `DEPENDENCY_AUDIT.md`
  and updated `HANDOFF.md` in the working tree (not yet committed/pushed).
  `HANDOFF.md` now contains the Task 4 baseline, merge gate and `_read_within`
  design as well as the earlier log; `CLAUDE_REPORT.md` is this brief.
- **Next after approval:** fix F-01 with Rust tests → propose F-02 design → fix
  F-04, **stopping after each**; then Tasks 5 and 6. F-02 needs its design
  proposal before the fix. F-01/F-02/F-04 fixes and Tasks 5/6 have not started.

## 2. What Task 4 was and what it changed

User task: "audit npm, Python and Rust dependencies → `DEPENDENCY_AUDIT.md` with
tool commands, versions, findings, proposed upgrades"; no dependency/workflow
changes; mark what could not be audited. "In the same report's handoff" =
`HANDOFF.md` must record the 17 upstream test failures + 1 teardown error **by
name as a baseline**, each classified as a test/CI environment problem or a real
Windows runtime bug with evidence (cp1252 and `.EXE` casing kept as possible
runtime bugs until shown otherwise); record the merge gate; report flaky tests
separately; propose a `_read_within` **design only**; stop for review.

**No dependency, manifest, lock, workflow or source file was changed.** Audit
scratch files live in `/tmp`; tools used were node 22.22.3 / npm 10.9.8,
python3 3.11.2 / pip 23.0.1, pip-audit 2.10.1 (throwaway `/tmp/auditvenv`),
RustSec advisory-db shallow clone `013a20c60ebd033bb2a202ec0b133343eb0e54df`,
and a shallow clone of the pinned computer-use commit
`0f3daaae03bba12aac3d78c89679f51e3bdda9b2` (HEAD of the upstream repo equals
the pin in `scripts/computer-use.ref:7`).

Commands run (all read-only): `npm audit --package-lock-only --json`,
`npm outdated --json`, `npm view <8 direct deps> version`,
`pip-audit -r /tmp/py_bounds.txt --no-deps --disable-pip -s pypi -f json`,
`pip-audit -r /tmp/py_allowed.txt ...`, `pip index versions <23 packages>`,
and a custom `/tmp/rustsec_match.py` over `src-tauri/Cargo.lock`. The two
synthetic Python pin sets are the declared lower bounds and the highest
versions still allowed by the ranges; there is **no Python lock file** and no
`bridge/.venv`/`node_modules` in this sandbox, so they bound the problem but do
not describe an actual install.

## 3. Dependency findings and proposed upgrades (not applied)

**npm:** `package-lock.json` lockfileVersion 3, 128 packages, **0 entries
without integrity**, all resolved on `registry.npmjs.org`.
`npm audit --package-lock-only` → **0 vulnerabilities** (3 prod, 126 dev, 60
optional). Lock is behind only TypeScript 7.0.2 → 7.1.2 and Vite 8.4.4 → 8.4.6,
both inside the declared `^` ranges; the six other direct deps are at latest.
Proposal: optional lock refresh + `npm ci` / `tsc` / `vitest` / `overlay-windows`
re-run; add `npm audit --package-lock-only` to regular checks.

**Python (`bridge/pyproject.toml`):** no `uv.lock`/hash-locked requirements —
dev, installer and CI resolve the same ranges independently (P-1, high
reproducibility). Concrete drift: the pinned driver declares `pillow>=12.3,<13`
while the bridge declares `pillow>=13,<14`; reconciled only by local patch
`scripts/computer-use-patches/0006-use-pillow-13.patch`. pip-audit on declared
**lower bounds** → **47 unique advisories in 7 packages**: pyjwt 2.10.1 (17),
mcp 1.2.0 (5), certifi 2024.7.4 (1), pillow 13.0.0 (1), pydantic 2.0 (1),
pytest 8.0.0 (1), torch 2.4.0 (21). On the **top of the allowed ranges** only
**one** remains: `pillow 13.0.0` / `CVE-2026-137940` (`GHSA-rr9w-vmjp-9cg9`,
moderate, ImageMath `INT32_MIN / -1` SIGFPE on a crafted mode-`I` TIFF;
`fix_versions: []`). That advisory is already documented in-tree in patch 0006
and `scripts/computer-use-patches/README.md:31`; `grep -rn ImageMath` finds only
the patch header, but no dynamic check was run. Declared caps (`mcp<2`,
`pycryptodome<4.7`, `websockets<17`, `python-socks<3`) are deliberate and
documented at `bridge/pyproject.toml:11-13,17,21-23`. Proposals: create a
hash-locked Python resolution for each shipped surface and audit it with
`pip-audit --require-hashes`; then raise lower bounds (pyjwt ≥2.15.1,
mcp ≥1.28.1, certifi ≥2026.10.18, pydantic ≥2.4.0, pytest ≥9.0.3,
torch ≥2.13.0), pin CI-only `opentelemetry-exporter-otlp-proto-common` /
`filelock`, monitor for a Pillow fix rather than reverting to 12, and keep the
caps until re-checked.

**Rust:** `Cargo.lock` v4, 524 packages (523 registry, 1 local, 33 crate names
with multiple versions); direct deps resolve to `tauri 2.13.1`,
`tauri-plugin-updater 2.14.1`, `keyring 3.6.3`, `serde 1.0.230`, `time 0.3.55`,
`tempfile 3.27.0`, `getrandom 0.4.4`, `windows-sys 0.101.0` (+5 older),
`windows 0.62.2`, `base64 0.21.7` and `0.23.1`, etc. **No `cargo`/`rustc`/
`cargo-audit` and no crates.io access**, so a hand-written semver-ish matcher
against 1706 RustSec advisories was used; hits need confirmation:
`zbus 4.4.0` → `RUSTSEC-2026-0724` (unknown D-Bus header disconnects a
program), `-0740` (1 MiB call → 3 GiB memory, invalid message ends connection,
Structure conversion panic), `-0752` (service object-tree deadlock; advisory
says no fix for zbus 4 and earlier); `zvariant 4.2.0`, `zbus_names 3.0.0`,
`zvariant_derive 4.2.0` informational "unmaintained" (`RUSTSEC-2026-0370` /
`-0371` / `-0372`, merged into `zbus 6.0.0`); and `zvariant 4.2.0`
`RUSTSEC-2026-0741` as a **likely false positive** (text limits the issue to
`zvariant 5.0.0 … 5.15.1`). Chain `keyring 3.6.3 → secret-service 4.0.0 →
zbus 4.4.0 → {zbus_names 3.0.0, zvariant 4.2.0} → zvariant_derive 4.2.0`:
the Linux Secret Service backend (`Cargo.toml:29`), not the Windows runtime;
CVSS `AV:L/AC:L/PR:L/UI:N/S:U/C:N/I:N/A:H` for the three DoS advisories.
Proposal: confirm with `cargo audit --deny warnings` / `cargo deny check
advisories`, then move `secret-service` to a version carrying `zbus>=5.19.3`
or `>=6.12.0` (exact version **could not be determined** here), `cargo update
-p zbus`, and re-run Rust/Windows checks.

**Explicitly not audited (marked in the report):** `cargo audit`/`cargo tree`/
`cargo deny`/`cargo outdated`; resolved Python environment; `npm ls` of a real
install; OSV (`api.osv.dev` not an allowed host) and vendor feeds; Windows-only
`pywin32` version list; the pinned external driver's transitive stack
(`openjiuwen` etc., plus the effect of the 118 local patches); CI-only unpinned
installs; GitHub Actions SHA pins/advisories; `actionlint`; SBOM/license audit;
any dynamic verification (no `npm ci`, `pip install`, `cargo build`, new CI run,
installer signing/install, live/model/real-input tests). Note also that
`filelock 3.32.7` produced a visible pip resolver conflict with the runner's
`pipx 1.21.3` (`filelock>=4.2`) in the `bridge-pytest-312` job log; this is a
runner-global package, not a project dependency.

## 4. The three CI runs and the resulting failure classification

Only one workflow change was ever approved (Option A, `6b707c40`, **only**
`.github/workflows/windows-safety.yml`): six jobs, `contents: read`, no
secrets, SHA-pinned actions, `2>&1 | tee` under `-eo pipefail`, `if: always()`
log uploads, no skipped tests or ignored failures. Three full-pytest executions
(Python 3.12.10, Windows Server 2025):

| Run | Full pytest | Other five Windows jobs |
|---|---|---|
| `53105704886` attempt 1 (`6b707c40`) | `18 failed, 36164 passed, 292 skipped, 47 xfailed, 2966 warnings, 1 error` in 1588.77 s | all green |
| `53105704886` attempt 2 (`gh run rerun --failed`) | `22 failed, 36160 passed, … 1 error` in 1363.69 s | all green |
| `53113316452` (docs-only push `2c1afc95`) | `18 failed, 36164 passed, 292 skipped, 47 xfailed, 2966 warnings, 1 error` in 1876.41 s | all green |

Artifacts: `18388117594`, `18387109058`, `18387509070` (three log sets),
`18388711129` (`windows-exe`), and `18389482236` / `18391165525` /
`18391664712` (`logs-bridge-pytest-312`, each contains `pytest-312.xml`). Job
logs were read through signed Azure blob URLs; direct curl from this sandbox
cannot reach `productionresultssa*.blob.core.windows.net`. Because the expanded
job fails, **every push to this branch ends in a red workflow**, including
docs-only pushes; nothing was masked to make it green.

`git diff --name-only ca339334..HEAD` has no `bridge/`, `qa/`, `scripts/` or
`tests.yml` path (35 files, 1385+/132-): all failing tests and the code they
exercise are byte-identical to the base commit, and the job uses the exact
upstream dependency/driver commands. Thus **0 failures were caused by our
changes**. Upstream CI never runs the whole suite on Windows, so "present
upstream" rests on byte-identical code plus three consistent runs, not on an
upstream baseline run.

**The Task 4 baseline, now recorded by name in `HANDOFF.md` and in the
report's Handoff (18 entries = 17 failures + 1 teardown error):**
`test_doctor.py:483,494` `[WinError 2]` wording;
`test_file_tasks.py:592,618,631,648,886` cp1252/UTF-8;
`test_instant_pages.py:415 [brave]` `.EXE` vs `.exe`;
`test_slow_click.py:388` missing `--force-renderer-accessibility`;
`test_session.py:762` ×2, `:773`, `:1909`;
`test_first_look.py:227`, `test_listing_driver_print.py:93` ×2,
`test_open_first.py:192` (extra `_read_within: 6000`); plus the teardown ERROR
`tests/conftest.py:183` (`failed.reason: pop from empty list`, consequential to
`test_session.py:1909`). **12** are classified test/CI environment problems
(e.g. `doctor.py:117-141` returns `str(OSError)` verbatim for a Linux-only
probe; `qa/demo/demo_platform.py:41` caches `WINDOWS` at import while
`test_slow_click.py:382` monkeypatches `sys.platform`; `real_agent.py:638-647`
sends hidden driver metadata that patch 0072 pops and the fake toolkits record
verbatim; `test_session.py` `Overlay` uses `asyncio.sleep(0.001)` polling and a
fake `Scripted._runs.pop(0)`). **6** are held as **possible real Windows runtime
bugs until shown otherwise**: the five cp1252/UTF-8 entries (unencoded
`open(..., "a")` at `qa/demo/run_demo.py:1123` and `write_text` at
`qa/demo/summarize_demo.py:250`) and the `.EXE` casing entry
(`qa/live/instant_pages.py:187-192` `shutil.which` vs
`test_instant_pages.py:405,415` exact string comparison). No entry is claimed as
a confirmed runtime bug, and no demonstration was run to show whether these
QA-facing paths ship in the installed runtime.

**Flaky, reported separately, never skipped or loosened:**
`test_one_session.py:1551` (`0.187 >= 0.19`; failed attempt 1 and docs run,
passed attempt 2) and five `test_x11.py:188/207` parametrizations
(`0.20000000000004547 <= 0.2` via `x11.py:249`; attempt 2 only). 17+1 baseline
+1 flake = 18 failures on attempt 1/docs; 17+1+5 flakes = 22 on attempt 2.

**Merge gate (decision rule, no implementation):** the five main jobs
(`core-windows`, `windows-exe`, `overlay-windows`, `bridge-windows`,
`driver-patches-windows`) must be green; `bridge-pytest-312` must have no
failure outside the baseline, comparing **nodeid and error text** from
`pytest-312.xml` / `logs/bridge-pytest-312.txt` — a **changed error for a
baseline test counts as new**, as does any new nodeid or collection/teardown
error. Known flaky signatures are accounted for in the separate list. This is
not `continue-on-error`, not an ignored exit code, not a shortened test list; no
skip/xfail/retry or threshold widening. The workflow's own conclusion stays red
while the baseline exists; the gate decision comes from the baseline-aware
comparison.

**`_read_within` design (proposal only, D-RW):** one capability source
(`offers_read_within()`), one injection point (`RealAgent._with_read_within`,
first look only, non-negative int ms), test fakes stripping the documented
hidden-argument set and recording hidden metadata in a separate field (so
assertions stay exact and can additionally check the deadline), a capability
matrix covering `True`/`False` in CI, no hidden key in logs/sentences/authorizer
text, and verification commands after approval (the four baseline nodeids plus
`test_open_first.py:1055`, `test_watch_area.py:1112`, then the full
`bridge-pytest-312` job). Rejected alternatives: remove the deadline, always
send the key, or add a product env override. **No code, test or workflow
change was made** for this; the four baseline failures remain unfixed.

## 5. Decisions this enables (for Claude / the user)

1. **Approve Task 4** (report only) and thereby the baseline + merge gate +
   D-RW design; or ask for more evidence on any classification. In particular:
   the 6 "possible real Windows runtime bug" entries need a decision to
   investigate or to accept as QA-only with explicit evidence; the "test/CI
   environment" entries should not be fixed by skipping/loosening tests.
2. **Dependency upgrade policy:** decide whether to generate a hash-locked
   Python resolution (the prerequisite for a real Python audit), raise lower
   bounds, refresh TypeScript/Vite, and/or confirm and remediate the zbus chain
   with `cargo audit`. Any of these is a dependency change requiring approval.
   Pillow's `CVE-2026-137940` has no published fix; decide the monitoring path.
3. **Next fix order after approval:** F-01 (older-install migration, with Rust
   tests) → **F-02 design proposal** → F-04 (custom `http://` address
   validation), **stopping for review after each**; then Task 5 (OmniRoute
   script) and Task 6 (prioritized proposal only).
4. Decide whether the expanded `bridge-pytest-312` job should become a
   required gate: with 17+1 known upstream failures it would block the branch;
   the recorded gate instead accepts the five green jobs plus a
   baseline-aware comparison of its failures.
5. **F-01 (High, confirmed)** still stands: older installs keep saved risky
   values; `SECURITY_AUDIT.md` proposes a one-time version-gated migration.
   Also decide whether the behavioural consequences of the new defaults are
   intended: `confirm_all: true` asks before every click/keystroke, voice
   approvals off, no History, no daily update check.

## 6. Standing constraints to honour

- Work only on `arena/9a025b34-skydive`; no merges, releases or force-pushes;
  PR creation and `workflow_dispatch` on `tests.yml` are unavailable here
  (unrelated histories / workflow not on default branch).
- **Do not change any workflow again without asking.** The Option A exception
  covered exactly one edit to `.github/workflows/windows-safety.yml` and is
  consumed. **No dependency changes without approval** (Task 4 was report only).
- No test may be skipped, loosened, xfailed, retried or have its failure ignored
  to get a pass; flaky tests are reported separately. A changed error for a
  baseline test counts as new.
- Task 3 was report-only; Task 4 is report-only; Task 6 is proposal-only; Task 5
  is a script only (verify OmniRoute `http://localhost:20128/v1` with harmless
  text, image and tool call; CI cannot reach the user's localhost; done only
  when the user's results show all three). `_read_within` is design-only for
  now; F-02 needs a design proposal before its fix.
- Do not weaken `gate.py`, `arbiter.py`, `hands_off.py`, `scope.py`; follow
  `AGENTS.md`; update `HANDOFF.md` after each task; state what was not run;
  mark what couldn't be audited; stop for review after each task.
- Give this same report format after every completed step.

## 7. What was not run

No local Python 3.12, `cargo`/`rustc`/`cargo audit` or local Windows runs; no
`npm ci`/`npm ls`, no `pip install`/`pip list` against a resolved project
environment; no OSV query, `actionlint`, whole `scripts/test.sh`, installer
signing/install on a real Windows desktop, live/model/real-input tests, or new
CI run for Task 4. No whole-suite Windows baseline at upstream `ca339334`
(upstream never runs it). No dependency or workflow changes; no F-01/F-02/F-04
fixes, no `_read_within` implementation, no OmniRoute script, no Task 6
proposal. `cargo audit` remains the open confirmation step for all seven RustSec
matches.

## 8. Local sandbox note (as of this report)

The GitHub branch has the full commit history through `2c1afc95`, but the local
checkout currently reports `HEAD = ea707a0` on `arena/9a025b34-skydive` with
the checked-out project files present as untracked/modified paths (`M
README.md` plus untracked project files). Do not assume local `git log`/`git
diff` reflects the pushed branch; use the GitHub refs and the commits named
above for history. No git state was changed while producing this report.
