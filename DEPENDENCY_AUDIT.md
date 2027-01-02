# DEPENDENCY AUDIT — Task 4 (report only)

Date: 2027-01-01 (UTC). Branch `arena/9a025b34-skydive`, based on
`ca339334cdaa7a50ebb21c9f300434288925cea5`. **No dependency, manifest, lock,
workflow or source file was changed for this task.** Every upgrade below is a
proposal for a later, separately approved step. The "Handoff" section at the end
holds the Windows test-failure baseline, the merge gate and the `_read_within`
design requested with this task.

## 1. Scope, tools and commands actually run

| Tool | Version |
|---|---|
| node / npm / npx | v22.22.3 / 10.9.8 / 10.9.8 |
| python3 / pip (system) | 3.11.2 / 23.0.1 |
| pip-audit (throwaway venv `/tmp/auditvenv`, not the project) | 2.10.1 |
| RustSec advisory-db clone (`git clone --depth 1 https://github.com/RustSec/advisory-db`) | `013a20c60ebd033bb2a202ec0b133343eb0e54df`, 1706 advisories parsed |
| pinned computer-use clone (`git clone --depth 1 https://github.com/openJiuwen-ai/computer-use`) | HEAD = `0f3daaae03bba12aac3d78c89679f51e3bdda9b2`, the ref in `scripts/computer-use.ref:7` |

Commands (all read-only; `/tmp/*` files are audit scratch files, not repo files):

```
npm audit --package-lock-only --json
npm outdated --json
npm view <pkg> version                       # 8 direct npm deps
/tmp/auditvenv/bin/pip-audit -r /tmp/py_bounds.txt  --no-deps --disable-pip -s pypi -f json --progress-spinner off
/tmp/auditvenv/bin/pip-audit -r /tmp/py_allowed.txt --no-deps --disable-pip -s pypi -f json --progress-spinner off
/tmp/auditvenv/bin/pip index versions <pkg>  # 23 Python distributions
python3 /tmp/rustsec_match.py                # custom Cargo.lock ↔ RustSec matcher, see §4
npm ls / git diff --check                    # no writes; no manifests or locks modified
```

`/tmp/py_bounds.txt` pins every declared Python distribution to its **declared
lower bound** (23 packages), `/tmp/py_allowed.txt` to the **highest version still
allowed by the declared ranges** (23 packages). They are stand-ins because this
project has **no Python lock file** and this sandbox has **no `bridge/.venv` or
`node_modules`** (gitignored dependencies are absent). The two runs therefore
bound the resolved-version problem from below and above; neither is the actual
installed set.

Manifests and pins in scope: `package.json`, `package-lock.json` (lockfileVersion
3, 128 packages, all with integrity hashes, all `resolved` on
`registry.npmjs.org`), `bridge/pyproject.toml`, `src-tauri/Cargo.toml`,
`src-tauri/Cargo.lock` (lock v4, 524 packages: 523 from `registry+`, 1 local,
33 crate names with more than one version), `scripts/computer-use.ref`, and the
install commands in `scripts/setup-agent.sh`, `scripts/setup-agent.ps1`,
`scripts/bundle-runtime.sh`, `scripts/bundle-runtime.ps1`, `scripts/test-env.sh`,
`qa/` and `.github/workflows/*.yml`.

## 2. npm — direct dependencies

| Package | Declared | Locked | Latest (`npm view`) |
|---|---|---|---|
| `@tauri-apps/cli` (dev) | ^2.13.1 | 2.13.1 | 2.13.1 |
| `@types/node` (dev) | ^26.6.12 | 26.6.12 | 26.6.12 |
| `jsdom` (dev) | ^31.3.0 | 31.3.0 | 31.3.0 |
| `typescript` (dev) | ^7.0.2 | 7.0.2 | **7.1.2** |
| `vite` (dev) | ^8.4.4 | 8.4.4 | **8.4.6** |
| `vitest` (dev) | ^5.1.2 | 5.1.2 | 5.1.2 |
| `@tauri-apps/api` | ^2.13.0 | 2.13.0 | 2.13.0 |
| `@tauri-apps/plugin-global-shortcut` | ^2.4.1 | 2.4.1 | 2.4.1 |

**Finding N-1 (informational, no advisory):** `npm audit --package-lock-only
--json` reports 0 vulnerabilities (0 info/low/moderate/high/critical) across 128
packages (3 prod, 126 dev, 60 optional). `npm outdated --json` exited 1 and
reported only `@tauri-apps/api` and `@tauri-apps/plugin-global-shortcut` with
`wanted == latest`; without `node_modules` it cannot print a `current` column, so
`npm view` was used for the comparison above.

**Finding N-2 (low, freshness):** the lock is two patch/minor releases behind
for `typescript` (7.0.2 → 7.1.2) and `vite` (8.4.4 → 8.4.6). Both are permitted
by the existing `^` ranges, so this is lock refresh, not a manifest change.

**Proposed upgrades (not applied):** refresh `package-lock.json` to
typescript 7.1.2 and vite 8.4.6, then re-run `npm ci`, `npx tsc --noEmit`,
`npx vitest run` and the `overlay-windows` job. No security driver for these
upgrades; treat as optional maintenance. Also propose adding `npm audit
--package-lock-only` to the regular check list so the 0-advisory claim is
repeatable.

## 3. Python — `bridge/pyproject.toml`

Declared core: `pywin32>=306` (win32), `tzdata>=2026.6,<2028` (win32),
`httpx[socks]>=0.28,<1`, `pyjwt[crypto]>=2.10,<3`,
`pycryptodome>=3.23,<4.7` (upper cap documented at `bridge/pyproject.toml:11-13`:
4.7.0/4.8.0 crash and Windows Defender quarantines a 4.8.0 file). Extras:
`mcp`, `live`, `gpt-live`, `local-words`, `dev`, `local-mlx`, `local-torch`,
`local-ocr` (`:16-33`). `requires-python >=3.11,<3.14`; build backend
`hatchling` (`:39-41`). Install commands additionally bring in
`opentelemetry-exporter-otlp-proto-common` (unversioned), `filelock`,
`python-xlib==0.33` and `"numpy<2.6"` (CI), and `-e "<computer-use>[agent]"`
from the pinned driver commit.

**Finding P-1 (high, reproducibility):** there is **no Python lock file** — no
`uv.lock`, no hashed `requirements.txt`, no `constraints.txt`. Development
(`scripts/setup-agent.sh:88-90`, `scripts/test-env.sh:31-34`), installers
(`scripts/bundle-runtime.sh:56-62`, `scripts/setup-agent.ps1:88-95`) and CI all
resolve the same ranges independently, so the versions actually shipped are not
recorded, not hash-checked, and not reproducible from the repository. Example of
the resulting drift: the pinned external driver's own `pyproject.toml` requires
`pillow>=12.3,<13`, while `bridge/pyproject.toml:23,28,30-33` requires
`pillow>=13,<14`; the mismatch is reconciled only by the local patch
`scripts/computer-use-patches/0006-use-pillow-13.patch:34-52` (which also notes
in `UPGRADING.md:64` that it must be redone when the driver ref changes).

**Finding P-2 (medium, lower-bound advisories):** `pip-audit -r
/tmp/py_bounds.txt --no-deps --disable-pip -s pypi` found **47 unique
advisories in 7 packages** at the declared lower bounds (pip-audit prints 63
because of duplicate/alias rows):

| Package (lower bound) | Unique advisories | Fix versions in range? |
|---|---|---|
| `pyjwt 2.10.1` | 17 (`PYSEC-2025-183` … `PYSEC-2026-4183`, `GHSA-pxh4-856f-4h89`) | yes, up to `2.15.1` (<3 allowed) |
| `mcp 1.2.0` | 5 (`PYSEC-2026-1616/1617/1618/3482/3483`) | yes, `1.28.1` and `1.30.0` (<2 allowed) |
| `certifi 2024.7.4` | 1 (`PYSEC-2026-4320`) | yes, `2026.10.18`, latest `2026.11.20` |
| `pydantic 2.0` | 1 (`PYSEC-2026-1812`) | yes, `2.4.0`, latest in range `2.14.4` |
| `pytest 8.0.0` | 1 (`PYSEC-2026-1845`) | yes, `9.0.3`, latest `9.2.0` |
| `torch 2.4.0` | 21 (`PYSEC-2024-259` … `PYSEC-2026-2286`) | yes, `2.13.0`/`2.16.0` (only the optional `local-torch` extra) |
| `pillow 13.0.0` | 1 (`CVE-2026-137940` / `GHSA-rr9w-vmjp-9cg9`) | **no fixed version published** |

**Finding P-3 (medium, remaining exposure at the top of the allowed ranges):**
`pip-audit -r /tmp/py_allowed.txt ...` finds exactly **one** advisory:
`pillow 13.0.0`, `CVE-2026-137940` (`GHSA-rr9w-vmjp-9cg9`, moderate, ImageMath
integer divide/modulo with `INT32_MIN / -1` → SIGFPE on a crafted mode-`I` TIFF;
`fix_versions: []`). This is already known and documented in-tree:
`scripts/computer-use-patches/0006-use-pillow-13.patch:1-8` says Pillow 13.0.0
fixes all but this one of 44 advisories affecting 12.3.0, and
`scripts/computer-use-patches/README.md:31` explains the patch. No `ImageMath`
use exists anywhere in this tree (`grep -rn ImageMath` finds only that patch
header), so in-tree exposure looks limited — but no dynamic verification was
run, and a transitive dependency could still call it.

**Finding P-4 (low, explicit compatibility caps):** the newest releases of
`mcp` (2.4.1), `pycryptodome` (4.8.1), `websockets` (17.4), `python-socks`
(3.2.2), `pillow` (13.0.0 is already latest), `transformers` (5.27.1) and
`opencc` (1.4.2) are outside or at the edge of declared ranges. The caps are
deliberate (`bridge/pyproject.toml:11-13,17,21-23`, and the `mcp 2 renames
FastMCP` comment at `:17`); they are not overlooked upgrades. `httpx 0.29.0`,
`pyjwt 2.15.1`, `certifi 2026.11.20`, `pydantic 2.14.4`, `pytest 9.2.0`,
`torch 2.16.0`, `aiortc 1.18.1`, `sherpa-onnx 2.0.4`, `numpy 2.4.6`,
`pytest-asyncio 1.5.0`, `mlx-vlm 0.8.6`, `rapidocr_onnxruntime 1.4.4`,
`hatchling 1.33.0` and `opentelemetry-exporter-otlp-proto-common 1.46.2` are the
latest versions that the ranges still allow; `tzdata 2026.6` is already latest.

**Proposed upgrades / changes (not applied):**
1. Generate and commit a **hash-locked Python resolution** for each shipped
   surface (dev/CI, bundled runtime, optional extras), e.g. `uv pip compile`
   with `--generate-hashes` or `uv lock`; then audit that resolved set with
   `pip-audit -r <lock> --require-hashes`. This is the prerequisite for a
   meaningful Python audit — P-2/P-3 bound the problem but do not describe what
   actually installs.
2. After the lock exists, raise the declared lower bounds to versions with no
   known advisories (pyjwt ≥2.15.0/2.15.1, mcp ≥1.28.1, certifi ≥2026.10.18,
   pydantic ≥2.4.0, pytest ≥9.0.3, torch ≥2.13.0 where the extra is used), and
   pin `opentelemetry-exporter-otlp-proto-common` / `filelock` in the install
   commands so CI and installers agree.
3. For `pillow` / `CVE-2026-137940`: no fixed version exists, so propose
   monitoring for a Pillow 13.0.1 that fixes GHSA-rr9w-vmjp-9cg9, keeping patch
   0006, and explicitly avoiding ImageMath divide/modulo on untrusted mode-`I`
   images. Do **not** move back to Pillow 12 (44 advisories) or widen `<14`
   without checking the patch series.
4. Keep the `pycryptodome <4.7`, `mcp <2`, `websockets <17`, `python-socks <3`
   caps until their documented compatibility reasons are re-checked.

## 4. Rust — `src-tauri/Cargo.toml` and `Cargo.lock`

No `cargo`, `rustc`, `cargo-audit`, `cargo-deny` or `cargo-outdated` in this
sandbox, and `crates.io` is outside the allowed hosts, so `cargo audit` could
not be run. Instead the 524 `Cargo.lock` entries were matched locally against
1706 RustSec advisories (advisory-db commit above) with a small Python script
(`/tmp/rustsec_match.py`, TOML front matter + simplified semver range check).
**These are potential matches to confirm with `cargo audit`, not a certified
result.** Direct deps in `Cargo.toml:12-29,35-66` resolve to, among others,
`tauri 2.13.1`, `tauri-build 2.8.1`, `tauri-plugin-updater 2.14.1`,
`keyring 3.6.3`, `serde 1.0.230`, `serde_json 1.0.157`, `time 0.3.55`,
`tempfile 3.27.0`, `getrandom 0.4.4`, `windows-sys 0.101.0` (plus 5 older
versions through transitive crates), `windows 0.62.2`, `windows-core 0.62`,
`base64 0.21.7` plus `0.23.1` (from another crate), and `libc 0.2`.

**Finding R-1 (medium, 3 DoS advisories):** `zbus 4.4.0` matches
`RUSTSEC-2026-0724` (unknown D-Bus header field disconnects a program),
`RUSTSEC-2026-0740` (one message can exhaust memory / end the bus connection /
panic) and `RUSTSEC-2026-0752` (deadlock stopping a D-Bus service). Patched
ranges are `^5.19.1`/`>=6.9.0`, `^5.19.2`/`>=6.10.0` and
`^5.19.3`/`>=6.12.0`; the 0752 advisory says explicitly "There is no fix for
`zbus` 4 and earlier". Chain from the lock: `keyring 3.6.3` →
`secret-service 4.0.0` → `zbus 4.4.0`, i.e. the Linux Secret Service backend
selected by the `sync-secret-service` feature in `Cargo.toml:29`. Windows builds
use `windows-native` and the lock lists dependencies for all targets, so these
crates are in the lockfile (and would show in `cargo audit`) even where they are
not compiled. Local CVSS for all three is `AV:L/AC:L/PR:L/UI:N/S:U/C:N/I:N/A:H`.

**Finding R-2 (informational, unmaintained):** `RUSTSEC-2026-0370`
(`zvariant 4.2.0`), `RUSTSEC-2026-0371` (`zbus_names 3.0.0`) and
`RUSTSEC-2026-0372` (`zvariant_derive 4.2.0`) are `informational =
"unmaintained"` with `patched = []`: these crates were merged into `zbus 6.0.0`
as its `wire`, `names` and derive modules. They reach the lock through the same
`secret-service` → `zbus` chain.

**Finding R-3 (low, likely false positive to confirm):** `zvariant 4.2.0` also
matches `RUSTSEC-2026-0741` (patched `>=5.15.2`), but that advisory's text
limits the issue to `zvariant 5.0.0 … 5.15.1` and does not declare an
`unaffected` range for `<5.0.0`. A real `cargo audit` run should be used to
decide; do not count it as a confirmed exposure.

**Proposed upgrades (not applied):** confirm all seven with `cargo audit
--deny warnings` (and `cargo deny check advisories`) on a machine with Rust;
then move `secret-service` to a release that depends on `zbus >=5.19.3` or
`>=6.12.0` (or drop `sync-secret-service` where the platform does not need it),
refresh `Cargo.lock` with `cargo update -p zbus`, and re-run `cargo test` /
`cargo clippy -- -D warnings` plus the Windows jobs. The exact `secret-service`
version that carries the fix **could not be determined here** (no crates.io
access) — see §5. No other crate in the 524-entry lock matched a RustSec
advisory under this matcher.

## 5. What I couldn't audit (marked, as requested)

1. **No Rust toolchain or crates.io access.** No `cargo audit`, `cargo deny`,
   `cargo outdated`, `cargo update`, `cargo tree` or `cargo metadata`; the
   RustSec result is a hand-written semver approximation (caret/tilde/prerelease
   handling is simplified), and `Cargo.lock` is a whole-workspace lock including
   crates not compiled on every target. R-1/R-2/R-3 need confirmation.
2. **No installed Python environment or Python lock.** `bridge/.venv` and
   `node_modules` are absent in this sandbox; no `pip list` / `npm ls` of an
   actual install, no resolved-version audit, no `--require-hashes` check, no
   SBOM/license audit. P-2/P-3 audit two synthetic pinned sets (declared lower
   bounds and top-of-range), not what CI or an installer actually resolves.
3. **Vulnerability data source:** only `pip-audit -s pypi` (PyPI JSON) and the
   RustSec GitHub DB. `api.osv.dev` (the OSV service) is not an allowed host, so
   OSV-based results, `npm audit` beyond the GitHub advisory feed embedded in
   `npm audit`, and any vendor-specific feeds were not cross-checked.
4. **Windows-only Python packages:** `pip index versions pywin32` returns
   nothing from Linux, so the latest patched `pywin32` and `tzdata`/`pywin32`
   Windows wheel set could not be compared; only the declared `>=306` lower
   bound was checked (no advisory found for `pywin32 306`).
5. **Pinned external driver's transitive dependencies.** `scripts/computer-use.ref:7`
   pins `0f3daaae03bba12aac3d78c89679f51e3bdda9b2`; its `pyproject.toml` was
   read from a shallow clone (core `regex>=2024.11.6`, `pillow>=12.3,<13`;
   `[agent]` extra `anyio>=4.5`, `mcp>=1.30,<2`,
   `openjiuwen>=0.1.19.post3`, `prompt-toolkit>=3.0.51,<4`, `rich>=13,<15`).
   The versions of `openjiuwen` and its transitive stack actually installed by
   `setup-agent.sh` / `bundle-runtime.sh` / CI are unpinned upstream releases
   and were **not audited**. Local patch `0006` (Pillow 13) and the 118 other
   patches in `scripts/computer-use-patches/` can change those requirements.
6. **Implicit CI-only packages** (`opentelemetry-exporter-otlp-proto-common`,
   `filelock`, `python-xlib==0.33`, `"numpy<2.6"`) appear only in install
   commands, not in a manifest or lock; no version-resolution or advisory
   audit for their *resolved* versions. `filelock 3.32.7` triggered a visible
   pip resolver conflict with `pipx 1.21.3` (`filelock>=4.2`) in the
   `bridge-pytest-312` job log (2027-01-01T07:19:26Z) — unrelated to the
   project's own deps, but a sign the runner's global packages are in the mix.
7. **GitHub Actions pins** (`actions/*`, `dtolnay/rust-toolchain`,
   `Swatinem/rust-cache`, `astral-sh/setup-uv`, all SHA-pinned) were not
   audited against upstream action releases/advisories; no workflow change is
   allowed. `npm outdated` could not show `current` (no `node_modules`).
8. **No dynamic verification:** no `npm ci`, `pip install`, `cargo build`,
   live/model/real-input tests, installer signing/install, or new CI run was
   performed for this task. All findings are static or from the advisory feeds.
   `actionlint` is not installed; no `syft`/SBOM or license audit.

---

# Handoff — Windows failure baseline, merge gate, `_read_within` design

This is the handoff part of the same report. It records the known
`bridge-pytest-312` results as a **baseline** so a future run can be compared
without skipping or loosening any test.

## Baseline: 17 upstream test failures + 1 teardown error, by name

Every entry below appeared in **all three** full Python 3.12 pytest runs
(`53105704886` attempt 1, `53105704886` attempt 2, `53113316452`), each with the
same error signature. Evidence comes from `HANDOFF.md`'s Option A section, the
uploaded `pytest-312.xml`/job logs, and the in-tree files cited below. "Test/CI
environment" means the failure is caused by the test harness or the Windows CI
environment rather than by behaviour a user would hit in the shipped app; "real
Windows runtime bug" means the product's Windows code path is wrong. Per the
task's instruction, the cp1252 and `.EXE` casing entries are held as **possible
runtime bugs until shown otherwise** even though the affected files are QA /
test-facing.

| # | Test (nodeid / error name) | Error signature | Classification | Evidence |
|---|---|---|---|---|
| 1 | `tests/test_doctor.py::test_the_installed_drivers_folder_is_asked_and_a_checkouts_is_not[raise SystemExit('needs python3 3.11')-needs python3 3.11]` (`:483`) | `assert ('another' in '[WinError 2] The system cannot find the file specified') == True` | Test/CI environment | `doctor.py:117-128` returns `str(OSError)`; POSIX includes the filename, Windows does not. The path is Linux-only: `doctor.py:130-141` checks `_resources/linux/runtime`, `SYSTEM_PYTHON = "/usr/bin/python3"` (`:52`), and `packages_problem` returns `None` unless `system == "linux"` (`:143`). Test fakes `computer_use.paths` and asserts POSIX wording. |
| 2 | `tests/test_doctor.py::test_a_system_without_that_python_says_so` (`:494`) | `assert 'nowhere' in '[WinError 2] The system cannot find the file specified'` | Test/CI environment | Same `str(OSError)` behaviour (`doctor.py:124-125`) on a deliberately nonexistent Python; the test's expectation is POSIX-specific wording for a Linux-only probe. |
| 3 | `tests/test_file_tasks.py::test_a_run_is_right_by_the_disk_and_not_by_what_the_agent_says` (`:592`) | `UnicodeEncodeError: 'charmap' codec can't encode characters … <undefined>` in `qa/demo/run_demo.py:1123` | **Possible real Windows runtime bug (not ruled out)** | `run_demo.append` uses `open(out/"runs.jsonl", "a")` with no `encoding` and `json.dumps(..., ensure_ascii=False)`; Windows locale cp1252 cannot encode the CJK record. No evidence yet that this QA/demo path ships in the installed runtime (`scripts/bundle-runtime.*`, `prune_runtime.py`, `check_runtime.py`, `build-exe.ps1` contain no `qa/demo` reference), but no demonstration was run to exclude it. |
| 4 | `tests/test_file_tasks.py::test_a_picture_that_comes_with_a_question_is_not_written_to_the_record` (`:618`) | same `UnicodeEncodeError` via `run_demo.append` | **Possible real Windows runtime bug (not ruled out)** | Same `qa/demo/run_demo.py:1122-1124` write; CJK/`ensure_ascii=False` data from the test's fake agent. |
| 5 | `tests/test_file_tasks.py::test_a_skipped_run_does_not_hide_the_runs_that_were_made` (`:631`) | `UnicodeDecodeError: 'utf-8' codec can't decode byte 0x96 in position 587` | **Possible real Windows runtime bug (not ruled out)** | `qa/demo/summarize_demo.py:250` `write_text(markdown(...))` with no encoding → cp1252 bytes; the test reads with `encoding="utf-8"` (`:631`). A product that writes and later reads its own report with mismatched encodings would corrupt text. |
| 6 | `tests/test_file_tasks.py::test_the_report_says_in_english_how_the_agent_ended_and_what_the_check_found` (`:648`) | `UnicodeDecodeError: 'utf-8' codec can't decode byte 0x96 in position 597` | **Possible real Windows runtime bug (not ruled out)** | Same `summarize_demo.py:250` write / `test_file_tasks.py:648` read mismatch. |
| 7 | `tests/test_file_tasks.py::test_an_office_run_opens_a_fresh_file_closes_the_app_and_then_reads_the_file[excel-filter-<lambda>]` (`:886`) | `UnicodeEncodeError` cp1252 at `qa/demo/run_demo.py:1123` | **Possible real Windows runtime bug (not ruled out)** | Same `run_demo.append`; record contains non-cp1252 characters (Chinese item/label). |
| 8 | `tests/test_first_look.py::test_the_app_the_request_names_is_read_first_through_the_model_s_own_checks` (`:227`) | `toolkit.calls` has extra `'_read_within': 6000` | Test/CI environment (patched-driver metadata) | `driver_patches.py:217-218,273-275` `offers_read_within()` is Windows + patch 0072; `real_agent.py:638-647` adds the key only for a first look. Patch `scripts/computer-use-patches/0072-…patch:70-72,90` makes the real driver `pop("_read_within")` and hide it from toolkits. The test's `Toolkit` (`test_first_look.py:185-195`) records hidden args verbatim; the shipped driver does not. See the design below. |
| 9 | `tests/test_instant_pages.py::test_selected_browser_uses_the_same_isolated_profile_in_both_windows[brave]` (`:415`) | `['…brave-browser.EXE'] == ['…brave-browser.exe']` | **Possible real Windows runtime bug (not ruled out)** | `qa/live/instant_pages.py:187-192` `_test_browser()` returns `shutil.which("brave-browser")`; on Windows `shutil.which` appends `.EXE` from `PATHEXT`. The test builds `tmp_path/"brave-browser.exe"` (`:405`) and compares exact strings (`:415`). No case-normalisation exists in `_test_browser`; any product code comparing launch paths as strings could be affected. Not shown to be a shipped-runtime path; no Windows launch reproduction was run. |
| 10 | `tests/test_listing_driver_print.py::test_the_first_look_reads_the_app_the_request_names_whatever_the_driver_prints[prints-itself]` (`:93`) | extra `'_read_within': 6000` | Test/CI environment (patched-driver metadata) | Same capability path as #8 (`real_agent.py:638-647`, patch 0072 `connection.py` pop / `toolkit.py` hidden list); fake toolkit does not model hidden metadata. |
| 11 | `tests/test_listing_driver_print.py::test_the_first_look_reads_the_app_the_request_names_whatever_the_driver_prints[prints-nothing]` (`:93`) | extra `'_read_within': 6000` | Test/CI environment (patched-driver metadata) | Same as #10. |
| 12 | `tests/test_open_first.py::test_open_and_work_the_brain_starts_with_the_app_open_and_read_and_is_told_so` (`:192`) | extra `'_read_within': 6000` in `toolkit.calls` | Test/CI environment (patched-driver metadata) | Same as #8; `test_open_first.py:151-160` builds the fake toolkit that records hidden args. |
| 13 | `tests/test_session.py::test_using_the_mouse_pauses_before_a_click_and_resume_carries_on[step0]` (`:762`) | `assert [] == [Event(type='resumed', fields={'task': 't1'})]` | Test/CI environment | Test-only `Overlay` harness (`test_session.py:42-77`) with `asyncio.sleep(0.001)` polling, `asyncio.timeout(2)` and `watch_every=0.005`; Windows' event-loop timer granularity changes ordering relative to the POSIX host the suite is written for. `session.py:1459-1471` `_resume` → `_resume_run` → `Arbiter.signal` is the product path; no product-side Windows reproduction was run, so this is classified by harness evidence, not by proof of a runtime fix. |
| 14 | `tests/test_session.py::test_using_the_mouse_pauses_before_a_click_and_resume_carries_on[step1]` (`:762`) | same missing `resumed` event | Test/CI environment | Same harness (`Overlay.until`, fake `Hands` at `:726-742`) and same product path. |
| 15 | `tests/test_session.py::test_resume_starts_a_new_grace_period` (`:773`) | `assert 1 == (1 + 1)` (fake `Hands.starts` not incremented) | Test/CI environment | `session.py:2229-2231` `_resumed()` calls `hands_off.started()` only through `_arbiter` `on_resume`; the test asserts immediately after `await overlay.send("resume")` with no yield (`:773`), a scheduling-dependent check with a fake `Hands`. |
| 16 | `tests/test_session.py::test_a_follow_up_while_paused_for_your_hands_means_the_step_does_not_run` (`:1909`) | missing `steer` event; captured log `ERROR openskydive_bridge.session:session.py:2331 Agent failed: IndexError` | Test/CI environment | `Scripted.run` at `test_session.py:92-95` does `self._runs.pop(0)`; the `IndexError` is the fake script being consumed early, then `session.py:2331` logs `Agent failed` and `run.failed(error)` emits the bare sentence. This is the synthetic harness's ordering, not a product exception. |
| 17 | `tests/test_slow_click.py::test_the_page_opens_in_a_window_of_its_own_on_each_system[linux-linux-chrome-shows2-True]` (`:388`) | `('--force-renderer-accessibility' in command) is True` fails | Test/CI environment | `qa/demo/demo_platform.py:41` caches `WINDOWS = sys.platform == "win32"` at import and `browser_flags()` (`:63-70`) returns `[]` on Windows; `qa/live/slow_click.py:214-216` calls it. The test monkeypatches `sys.platform` to `"linux"` (`:382`) but cannot change the import-time constant, so the expectation holds only when the real host is POSIX. On a real Linux host `WINDOWS=False` and the flag is present — no runtime defect. |
| 18 | `ERROR at teardown of test_a_follow_up_while_paused_for_your_hands_means_the_step_does_not_run` (`tests/conftest.py:183`) | `assert ['failed.reason: pop from empty list', …] == []` (two bare sentences) | Test/CI environment | Autouse fixture `_own_sentences_have_codes` (`conftest.py:169-190`) asserts the bridge's own free-form event text always has a code; the bare sentences come from `run.failed(IndexError)` in #16, whose text is the fake `Scripted._runs.pop(0)` message. Consequential to #16, reproduced in all three runs. |

Summary: **12 test/CI environment** entries (1, 2, 8, 10–18), **6 possible real
Windows runtime bugs not ruled out** (3–7 cp1252, 9 `.EXE` casing). **No entry
is asserted to be a confirmed runtime bug**, and none was shown to be caused by
the safer-defaults patch or the TS/docs changes (`git diff --name-only
ca339334..HEAD` contains no `bridge/`, `qa/`, `scripts/` or `tests.yml` paths).

## Known-flaky tests — reported separately, not skipped or loosened

These are **not** in the deterministic baseline above; their exact signatures
are recorded so a comparison can tell a known flake from a new failure.

| Test | Known signature | Where observed |
|---|---|---|
| `tests/test_one_session.py::test_the_words_wait_until_the_model_has_the_picture` (`:1551`) | `assert (('video','text') == ('video','text') and (1694.671 - 1694.484) >= 0.19)` → 0.187 < 0.19 | attempt 1 and docs run `53113316452`; **passed** on attempt 2 |
| `tests/test_x11.py::test_active_window_notifications[after|unrelated|gap|timeout|lost]` (`:188`, `:207`) | `assert read == [27] and 0 < remaining <= 0.2` with `remaining = 0.20000000000004547`, via `x11.py:249` | 5 parametrizations on attempt 2 only; passed in the other two runs |
| `tests/test_warm_on_speech.py::test_what_an_earlier_task_is_owed_is_still_said_after_a_worker_is_let_go[RealAgent]` (`:394`) | `assert ['reset', 'warm'] == ['warm', 'reset']`, with `KEEP_S=0.02` and `await asyncio.sleep(0.06)`; log `code_loop.py:580 Clearing up the driver's worker failed: KeyError` | F-02 CI run `53225362655` (job `164825676412`) only; **passed** on the completed runs `53105704886` attempts 1/2, `53113316452`, `53189082823` and `53197711167` |

Clock/CPU-dependent float rounding, a 0.19 s threshold and a 0.06 s sleep
racing Windows' event-loop scheduling; untouched upstream code, no upstream
whole-suite Windows baseline exists. The last row's test uses a stand-in `Driver`
and the `[RealAgent]` parameter, so the F-02 bridge change (only `JiuwenAgent`'s
config) and the driver's journal patch cannot reach it; the run on the untouched
base `b243af6` (`53197711167`) had a different flake instead. **Do not** skip,
mark xfail, widen thresholds, add retries or otherwise loosen these tests.

## Merge gate (decision rule, no implementation)

1. The **five main jobs must be green**: `core-windows`, `windows-exe`,
   `overlay-windows`, `bridge-windows`, `driver-patches-windows`. They were green
   on all three runs above.
2. `bridge-pytest-312` must have **no failure outside the baseline** — i.e. no
   failure outside (a) the 18 baseline entries with their recorded error
   signatures and (b) the known-flaky signatures listed separately. Any new
   nodeid, any new collection/teardown error, or any **changed error for a
   baseline test** counts as new, even though the nodeid is already in the
   baseline. Compare nodeid **and** error text from the uploaded
   `pytest-312.xml` / `logs/bridge-pytest-312.txt`; a changed error is not
   excused by a matching name.
3. This is a comparison rule, **not** `continue-on-error`, not an ignored exit
   code, not a shortened test list. Every test must still run, the job must still
   upload its logs, and `--continue-on-collection-errors` stays as-is (it only
   reports all failures). While the baseline entries exist, the workflow's own
   conclusion will remain red; the gate decision comes from the baseline-aware
   comparison, not from turning the badge green.
4. Flaky failures are reported separately in every handoff, with their run IDs,
   and never skipped or loosened.

## `_read_within` — design proposal only (no code, no workflow change)

**Goal.** Make the first-look deadline metadata deterministic across hosts,
fakes and CI without changing safety behaviour. Today `_read_within` is a
hidden, driver-only argument: `driver_patches.py:217-218,273-275` detects patch
0072 (`sys.platform == "win32"` plus marker `session/read_within.py`, rev 1);
`real_agent.py:638-647` injects `READ_WITHIN` (`"_read_within"`) as a bounded
millisecond value derived from `preparing.until - READ_RESERVE -
time.monotonic()` only for the first look (`_driver_inputs`, `:652-655`); patch
0072 makes the real driver pop it in `computer_use_agent/connection.py:70-72`
and list it as hidden in `toolkit.py:90` (see
`scripts/computer-use-patches/0072-open-a-folder-or-settings-page-by-a-fixed-name-on-windows.patch`).
The four baseline failures (#8, #10, #11, #12) are fake toolkits that record
hidden arguments verbatim while `offers_read_within()` is true because CI
installed the patched Windows driver.

**Proposed design (D-RW, for approval):**
1. **Keep one capability source.** `offers_read_within()` remains the single
   switch; no environment variable, no `sys.platform` check anywhere else, and
   no change to `gate.py`, `arbiter.py`, `hands_off.py` or `scope.py`.
2. **Keep one injection point.** Only `RealAgent._with_read_within` may add the
   key, only on a first look (`preparing is not None`), value bounded to a
   non-negative int ms. No retry or fallback that would silently extend the
   deadline; if the capability is absent, the call is sent unchanged (today's
   behaviour).
3. **Make the hidden channel explicit in test infrastructure.** Test fakes
   (`Toolkit` in `test_first_look.py:185`, `test_listing_driver_print.py`,
   `test_open_first.py:151`, and any equivalent) should strip the documented
   hidden-argument set before recording `calls`, mirroring the real driver's
   `hidden` tuple, and expose the hidden metadata as a separate recorded field.
   Tests that care about `_read_within` should assert on that field, not on dict
   equality of user-visible arguments. This is a test-harness design change, not
   a loosening of assertions: the assertions still check the exact visible call
   and can additionally check the deadline metadata.
4. **Capability matrix instead of host luck.** The full-suite CI job should run
   the capability both ways (patched driver present / absent, or the capability
   explicitly forced on/off in the fake environment) so both `True` and `False`
   branches of `_with_read_within` are covered deterministically on Windows.
   Note this must be done without skipping tests, ignoring failures or changing
   the merge gate; the exact mechanism is a design decision to approve.
5. **Observability.** The hidden key must never appear in logs, sentences shown
   to the person, or authorizer text — it is driver metadata, not a tool
   argument (consistent with patch 0072's `ARGUMENT` comment). Redaction and
   sentence-code invariants in `bridge/tests/conftest.py` stay in force.
6. **Verification after approval (commands, not run now):** the four baseline
   nodeids plus `bridge/tests/test_open_first.py:1055`
   (`monkeypatch.setattr(real_agent.driver_patches, "offers_read_within", …)`)
   and `bridge/tests/test_watch_area.py:1112`
   (`test_a_slow_background_read_within_its_deadline_keeps_the_frames`), then
   the full `bridge-pytest-312` job to confirm no failure outside the baseline.
7. **Alternatives considered and why not:** (a) remove `_read_within` entirely —
   loses the first-look deadline and the driver's worker on a slow read (patch
   0072's stated reason); (b) always send it — breaks unpatched drivers and
   silently changes behaviour; (c) add an env override in product code —
   creates a second capability source and a way to weaken a safety-adjacent
   deadline. Only the fake-side/capability-matrix design keeps product behaviour
   unchanged and makes the four tests meaningful.

## Next-step order (after approval, as instructed)

1. Fix **F-01** with Rust tests (older-install migration), stop for review.
2. Propose the **F-02** design (driver's plaintext unbounded log), stop for review.
3. Fix **F-04** (custom `http://` address validation), stop for review.
4. Then Tasks 5 and 6. Task 4 is report only; **stopping for review here**. No
   dependency or workflow changes were made, and the `_read_within` item is a
   design proposal only.
