# SECURITY AUDIT — openSkydive safer-defaults branch

**Scope:** key storage, logs, data sent to providers, MCP, update checks and build downloads.
**Type:** report only. **No code, dependency, workflow or configuration changes were made** for this audit; the
only files added/changed by this task are `SECURITY_AUDIT.md` and `HANDOFF.md`.

- Branch: `arena/9a025b34-skydive` (base `ca339334cdaa7a50ebb21c9f300434288925cea5`)
- Reviewed tree: `2991ca04` (after Task 1, Task 2, Task 2b)
- Method: static reading of Rust, TypeScript, Python, JSON, shell/PowerShell and workflow files, plus the
  project's own privacy documentation and unit tests. No live tests, model calls, real input, network
  probes or dynamic analysis were performed (`AGENTS.md`: live tests only when the person asks).

## How to read a finding

- **Confirmed** — the behaviour is visible in code, configuration, documentation or a test in this tree.
  Where the *impact* is an inference rather than an observed leak, that is stated separately.
- **Suspected** — the code makes the outcome plausible but it was not reproduced or measured here.
- **Severity:** **High** = credentials or full desktop content can leave the intended boundary with little user
  action; **Medium** = meaningful exposure under specific but realistic conditions; **Low** = hardening /
  accuracy / local-only exposure; **Info** = no issue found.

### Summary

| ID | Status | Severity | Area | Finding |
| --- | --- | --- | --- | --- |
| F-01 | Confirmed | **High** | Settings / all areas | An older install's saved `settings.json` keeps the risky old values; no migration exists |
| F-02 | Confirmed | **High** | Logs | Was: the computer-use driver's own log kept step code, typed text and passwords in plain text, with no size limit and no off switch. Fixed by patch `0119` (count-only by default, capped, permission-checked, fail closed) |
| F-03 | Confirmed | **Medium** | Logs / providers | `history.jsonl` keeps the full request and summary in plain text when History is on |
| F-04 | Confirmed, fixed | **Medium** | Providers / keys | Was: the custom-server address had no scheme/host checks (unlike the gateway path), so key + screenshots could go over plain HTTP to any host |
| F-05 | Confirmed | **Medium** | MCP | `mcp.json` on Windows gets inherited ACLs, and `OPENSKYDIVE_MCP_FILE` can move the token to an arbitrary folder |
| F-06 | Confirmed | **Low** | MCP / data sent | MCP tool instructions still tell calling agents "In Normal mode, the default" — stale after the new defaults |
| F-07 | Confirmed | **Low** | Keys / logs | `redact.py` deliberately skips short/digit-free keys and scrubs each stderr write on its own |
| F-08 | Confirmed | **Low** | Logs | Run logs accept free-form `mark(**fields)` with no scrub or field whitelist |
| F-09 | Confirmed | **Low** | Providers | Screenshot/pixel data is excluded from redaction by design; secrets visible on screen go to the model |
| F-10 | Confirmed | **Low** | MCP | An authenticated MCP client can send unbounded request lines; login line is bounded, later lines are not |
| F-11 | Confirmed | **Low** | Keys | Keys are handed to the bridge in its environment; same-user process inspection is the trust boundary |
| F-12 | Suspected | **Low** | Build downloads | CI update-QA jobs download the previous release installer by TLS alone and run it |
| F-13 | Confirmed | **Low** | Providers | `OPENSKYDIVE_GEMINI_URL` can redirect the Gemini key and audio to any `wss://` host (documented) |

---

## F-01 — Older installs keep the risky old values — **Confirmed, High**

**This answers the extra question. Yes: settings saved by an older install keep the old, riskier values.** The
new defaults apply only where a key is *missing*, not where it was explicitly written.

Evidence:

| File:line | What it shows |
| --- | --- |
| `src-tauri/src/settings.rs:162` | `#[serde(default, rename_all = "camelCase")]` on `Settings` — missing fields come from `Settings::default()`, present fields are taken as written |
| `src-tauri/src/settings.rs:314-353` | `Settings::default()`: `confirm_risky: true`, `confirm_all: true`, `voice_approvals: false`, `keep_history: false`, `check_updates: false`, `mcp_enabled: false` |
| `src-tauri/src/settings.rs:562-576` | `parse()` uses `serde_json::from_slice(json)` into `Settings`; a whole, readable file is `Parsed::Whole` |
| `src-tauri/src/settings.rs:704-711` | `FileStore::write` serialises the **whole** `Settings` struct to `settings.json` |
| `src-tauri/src/settings.rs:789-814`, `816-829` | `load()` returns the parsed file wholesale; `save()` writes it back wholesale |
| `src-tauri/src/settings.rs:1399-1403` | `a_choice_to_be_asked_in_an_older_file_is_kept`: `{"confirmRisky":false}` loads as `false`, `{}` loads as `true` |
| `src-tauri/src/settings.rs:1913-1948` | `a_full_file_from_an_older_version_loads_as_it_did_and_survives_a_round_trip`: an explicit old file with `confirmRisky:false`, `pauseOnInput:false`, `mcpEnabled:true`, `checkUpdates:false` loads and saves back unchanged |
| `src-tauri/src/settings.rs:1950-1956` | `a_file_from_an_older_version_keeps_what_it_has_and_fills_the_rest` |
| `src-tauri/src/settings.rs:1988-1994`, `2005-2016` | Tests for "off in a file from before it" apply to keys that are **absent** (`voiceApprovals`, `checkUpdates`); an explicit `true` still wins |
| `src-tauri/src/settings.rs:754-778` | `note_version` writes only `lastVersion`; it is a version notice, not a migration |
| `src-tauri/src/app.rs:3025-3029` | Startup order: `note_version`, `move_work_in_background`, `note_unnamed_entry`, then `InForce::new(store.load())` — no safety-default rewrite |
| `src-tauri/src/app.rs:2027-2041` | `note_version`'s `updated` result only opens the "updated" Settings window (`show_settings(..., "updated")`) |
| `src-tauri/src/app.rs:1099-1132` | `keep_settings` saves exactly what the window sent (`from_window`, `check_since`, `store.save`), then `put_into_effect` |
| `src-tauri/src/app.rs:173-194` | `invocation_for` uses the loaded values: `!confirm_risky` adds `--no-confirm`, `confirm_all` adds `--confirm-all` |

So an install that ever saved settings (including a version whose *defaults* were old) has a full file with
explicit `confirmRisky:false`, `confirmAll:false`, `keepHistory:true`, `checkUpdates:true`, and — where the
field existed — `voiceApprovals:true`. After upgrading, that file is loaded as-is: no `--confirm-all`,
`--no-confirm` present, History entries still written (`src-tauri/src/app.rs:1432-1448`), the daily update
check still on (`src-tauri/src/app.rs:2640-2660`), and spoken approvals still possible. Files written before
`voiceApprovals` existed are safe on that one key because it is missing and now defaults to `false`
(`src-tauri/src/settings.rs:2005-2016`).

**Suspected impact (not reproduced):** the user believes the upgrade made the app "safe by default" but their
existing profile keeps the pre-upgrade behaviour; a local process or MCP caller inherits the looser policy.
This is the highest-priority result of this audit because it silently defeats the entire point of the new
defaults for the installed base.

**Proposed handling (report only; choose an option before implementing):**

1. **Recommended — one-time, version-gated migration with notice.** Reuse the existing
   `lastVersion`/`note_version` hook (`src-tauri/src/settings.rs:754-778`, `src-tauri/src/app.rs:3025`): on
   the first start of a version that introduces the safer defaults, and only for a file that predates it,
   set the five safety keys to the new defaults, keep everything else (model, addresses, language,
   shortcuts, voice choice), write a marker such as `safetyDefaultsAt: "<version>"` so it never runs twice,
   and show the person a one-line "we turned on asking before every click, turned off History/voice
   approvals/update checks" notice. Add Rust tests for: old full file → migrated; new file → untouched;
   file with a deliberate user choice made *after* the migration → untouched; damaged/absent file → careful
   fallback; migration runs once. Follow `AGENTS.md`: do not weaken `gate.py`, `arbiter.py`,
   `hands_off.py`, `scope.py`.
2. **Stronger — prompt on upgrade.** Same trigger, but ask in the overlay/Settings first and apply only on
   approval; costs a decision on first launch, and leaves the riskier state until answered.
3. **Weaker — document only.** Tell users to check Settings after upgrading. Least surprising to existing
   preferences, but does not fix the installed base and leaves F-03/F-04 consequences live.
4. **Not recommended — unconditional rewrite on every start.** It would override a person's explicit choices
   after they deliberately changed a switch, and `InForce`/edited-by-hand semantics
   (`src-tauri/src/settings.rs:522-548`, `581-590`) make that a subtle correctness bug.

Note the same version hook already migrates `workInBackground` → `mode`
(`src-tauri/src/settings.rs:550,721-731`) and notes the unnamed keychain entry's owner
(`src-tauri/src/settings.rs:735-750`), so option 1 fits an existing pattern. Any new on-disk field must be
named in `docs/privacy.md` per `AGENTS.md`.

---

## F-02 — The driver's own log is plaintext, unbounded and has no off switch — **Confirmed High, fixed by `0119`**

Evidence: `docs/privacy.md:385-401` (project's own description), `docs/privacy.md:121-128` (a password given in
a request reaches the task model, history, and this log "in Private mode too"), `docs/privacy.md:402-413`
(field text read before/after typing, up to 4096 characters per read, also logged). The driver is the pinned
external checkout in `scripts/computer-use.ref:6-7` (`openJiuwen-ai/computer-use` at
`0f3daaae03bba12aac3d78c89679f51e3bdda9b2`), installed by `scripts/setup-agent.sh:93-99` and bundled by
`scripts/bundle-runtime.ps1:56-61`; its log files are outside this repository, so the code path was read
from the maintainer's own privacy documentation rather than from an in-tree source file.

What is documented: one JSONL file per session at `~/.computer-use/logs` (Windows
`%USERPROFILE%\.computer-use\logs`), holding the code of every step, the window titles/text read, field
contents and **typed passwords or private messages in plain text**. Private mode does not turn it off,
openSkydive has no setting for it, the driver never deletes it, there is no size/number limit ("can reach
many gigabytes"), uninstalling leaves it, and on Windows the files inherit the user folder's ACL. On
macOS/Linux the folder is `0700` and files `0600`.

**Suspected impact:** long-lived plaintext credentials and screen content at rest, readable by any process
running as the same user, by backups/Cloud sync of the user folder, and by anyone who later gets the disk.
Not an outbound leak by itself (unlike F-03/F-04), but the largest at-rest exposure.

**Proposed fixes (as designed):** (a) a first-party setting/bridge-side patch that redacts or omits step code and field text
in this log (the patch series in `scripts/computer-use-patches/` is the existing mechanism, and must not
weaken `gate.py`/`arbiter.py`/`hands_off.py`/`scope.py`); (b) retention + size cap and a "delete logs"
action; (c) on Windows set an explicit user-only DACL on the folder and files; (d) until then, make the
existing "do not give it: type it yourself" advice (`docs/privacy.md:128`) prominent at the point where a
user might paste a password, and mention the log in the README's privacy summary if the summary stops being
true.

**Implemented (F-02):** `scripts/computer-use-patches/0119-count-only-driver-journal.patch` changes only
`interface_adapter/mcp/diagnostics.py` of the pinned driver (plus the driver's own regression tests):
`COMPUTER_USE_LOG_MODE=counts` is the default, `off` creates nothing, and no full/unsafe mode is shipped.
An allow-list at `_record`, `record_pipeline`, `record_observation` and `flush` keeps fixed words, ids,
counts and durations; code, titles, content, results, params, presentation, observed, free reasons,
exception messages, stderr frames and encoded observation bytes are dropped. Errors, crashes and debug
output get a bounded exception name, frame count and byte counts. Any sanitizer, cap or permission
failure writes no log. New logs: 16 KiB/line, 8 MiB rotation, 64 MiB folder, 500 files, 7 days,
own-name pruning, protected Windows DACL (`icacls`, current user + SYSTEM, no inheritance), POSIX
`0700`/`0600`. The bridge (`bridge/openskydive_bridge/jiuwen_agent.py` `counts_log_env` /
`with_driver_env`) names the new folder `%APPDATA%\dev.thinkflowlab.openskydive\driver-logs` and sets
`counts`; `qa/live/driver_actions.py` reads the fixed `methods` words. No dependency or workflow
change. Fake-secret tests run on Windows and Linux CI; the list of outputs they cannot cover is in
`docs/release-notes-f02.md`.

**Old logs are untouched, unread and undeleted**: `~/.computer-use/logs` (Windows
`%USERPROFILE%\.computer-use\logs`). Their location and manual removal are in
`docs/privacy.md`, `docs/release-notes-f02.md` and the READMEs; the uninstaller is unchanged. The
upstream issue is drafted in `F02_DESIGN.md` and the patch note, and has not been posted.

---

## F-03 — History keeps the full request and summary in plain text — **Confirmed, Medium**

`src-tauri/src/history.rs:1,18-30` (`HistoryEntry.request`, `summary`, no screenshots),
`src-tauri/src/history.rs:117-142` (`record` → `append` → `writeln!` of `serde_json::to_string(entry)`),
`src-tauri/src/app.rs:1432-1448` (`record_history` skips only when
`core.in_force.hides_history(&settings)`), `src-tauri/src/settings.rs:545-547` (`hides_history` =
`!file.keep_history || in_force.is_private(file)`), `docs/privacy.md:349-357` ("plain text and has no
size limit"; Private mode writes nothing; turning the switch off stops new entries but keeps old ones),
`docs/privacy.md:121-126` (a password in a request stays in History unless History is off or Private mode).

New defaults turn History off (`keep_history: false`), so **new and absent-key profiles are fine**. The
installed base is not: F-01 means an older file with `keepHistory:true` keeps writing these entries, and
turning the switch off does not delete old ones. **Suspected impact:** plaintext task text, URLs, names and
possibly passwords at rest with no size limit, read by any same-user process or backup.

**Proposed fixes:** migration from F-01; offer to clear/truncate `history.jsonl` at migration time; add a
retention/size limit; scrub recognised key/password shapes in `request`/`summary` before `append` using the
same ideas as `redact.py`; document the file's location and how to delete it where the switch lives.

---

## F-04 — Custom/gateway address can send the key and screenshots in cleartext — **Confirmed, Medium, fixed**

`bridge/openskydive_bridge/model_config.py:163-167` (`_custom` takes `OPENSKYDIVE_API_BASE` verbatim — no
scheme, host or credential checks), `bridge/openskydive_bridge/model_config.py:146-160` (`gateway()` is the
**strict** path: `https` anywhere, `http` only for loopback, no userinfo/query/fragment),
`bridge/openskydive_bridge/model_config.py:183-200` (gateway replaces `api_base` for providers with keys),
`src-tauri/src/settings.rs:456-460` (`server_address` returns the entered/ shell string without validation),
`src-tauri/src/settings.rs:382-390` (`address_env` passes it to the bridge),
`bridge/openskydive_bridge/providers.json:66-73` (Custom server, optional `OPENSKYDIVE_API_KEY`),
`src-tauri/src/keys.rs:22-54,57-79` (a keychain entry per address, and `given()` gives the key for that
address), `src-tauri/src/app.rs:226-231` (key + address added to the bridge's environment),
`docs/privacy.md:59-62` ("The proxy sees the address, and the content only if the address starts with
`http://` or the proxy is set up to open HTTPS"), `docs/privacy.md:67-70` (a custom server receives the
same requests and its key; the key goes only to the server in `OPENSKYDIVE_API_BASE`),
`docs/privacy.md:10-12` (task + screenshots + accessibility text go to the chosen provider).

`docs/privacy.md:647-650` shows a stricter sibling: local ASR + Chat "Remote servers require HTTPS. A
loopback server can use HTTP and is never reached through a proxy"; `bridge/openskydive_bridge/chat_wire.py:159-174`
enforces loopback and `httpx.AsyncClient(trust_env=False, follow_redirects=False)` at `:129-130`. The task-model
custom path has no equivalent guard.

**Suspected impact:** a mistyped, copied or maliciously suggested `http://` custom address sends the API key
(Bearer header) and every screenshot/tree/task text to that host in cleartext, observable by the local
proxy or anyone on the path. This requires the user (or their shell profile) to choose the address, so it is
not a silent exfiltration path; it is a missing guardrail on an explicit, powerful choice.

**Proposed fixes:** apply `gateway()`'s scheme/credential rules to `OPENSKYDIVE_API_BASE` and the entered
custom address (`https` for remote hosts, `http` only loopback); warn in the UI before saving a plain-HTTP
remote address; validate `serverAddresses` for Ollama/LM Studio similarly; consider `follow_redirects=False`
for the model client as `chat_wire.py` does; name the new behaviour in `docs/privacy.md` (destinations must
be listed there per `AGENTS.md`).

**Fix implemented:** `model_config.checked()` is now the one check for a chosen address (custom server,
`OPENSKYDIVE_SERVER_URL`, `OPENSKYDIVE_GATEWAY_URL`, and `OPENSKYDIVE_GEMINI_URL` with `wss`/`ws`): secure scheme
anywhere, plain scheme only for `localhost`, 127.0.0.0/8, `::1` or IPv4-mapped loopback, no credentials, queries,
fragments, IDN/ambiguous names or look-alike loopback names, and a numeric port in range. It is called from
`from_env`/`resolve` before the model client or the setup check is built. `ModelSettings.no_redirects` makes
`real_agent._reach` and `doctor._ping` refuse redirects for a chosen address; `model_proxy.give_to` gives a
loopback address no proxy at all, and `_reach` refuses an openJiuwen client whose proxy mounts and redirects it
cannot control. `ws_connect.without_redirects` is used by the live WebSocket clients, including Gemini's key-
bearing dial. The Settings form (`modelPicker.ts`) and the core's `check_since`/`store_key` (`address.rs`) check
the same rules before an address or its key is saved. Clear error: `failed.badAddress` (and
`failed.addressUnsure`), translated in the UI. Tests: `bridge/tests/test_address_policy.py`,
`bridge/tests/test_model_config.py`, `bridge/tests/test_gateway.py`, `bridge/tests/test_model_proxy.py`,
`tests/modelPicker.test.ts`, `src-tauri/src/address.rs`, `src-tauri/src/settings.rs`; the behaviour is named in
`docs/privacy.md` and `docs/models.md`.

---

## F-05 — MCP token file: Windows ACLs and a relocatable path — **Confirmed, Medium**

`src-tauri/src/remote.rs:468-491` (`write_connection_file` says "readable by this user only" but sets
`0o600` only inside `#[cfg(unix)]`; Windows inherits the directory DACL), `src-tauri/src/remote.rs:452-457`
(32 random bytes as hex), `src-tauri/src/remote.rs:459-466` (constant-time-ish constant-length comparison),
`src-tauri/src/remote.rs:533-557` (`TcpListener::bind(("127.0.0.1", 0))`), `src-tauri/src/app.rs:2701,2742`
(file removed/rewritten when the door opens or closes; the token changes each time),
`src-tauri/src/app.rs:3070-3072` (`OPENSKYDIVE_MCP_FILE` overrides the location),
`bridge/openskydive_bridge/app_link.py:62-84` (same path logic on the client, no permission check),
`docs/privacy.md:358-364` (project documents "A program that can read the file can start tasks and drive
apps through openSkydive"; Windows gets the user folder's rights; quitting leaves a dead token),
`docs/privacy.md:507-522` (what MCP callers receive).

**Suspected impact:** on Windows, if the user's AppData folder (or the folder named by
`OPENSKYDIVE_MCP_FILE`) is shared with other accounts or synced, an unprivileged local process can read the
token and drive the desktop through the app's own restricted socket. Any same-user process can already do
this by design — that is the MCP trust boundary — but an inherited *broader* ACL or an env-var relocation
widens it without a visible warning. `mcp_enabled` is off by default (`src-tauri/src/settings.rs:346`), so
this only exists after the user turns MCP on; F-01 can keep it on for older installs.

**Proposed fixes:** set an explicit DACL on the file (and its directory if newly created) on Windows; verify
the effective permissions before writing and refuse/warn on a world-readable location; strip the token from
diagnostics (`doctor.py` already scrubs its report — `bridge/openskydive_bridge/doctor.py:417-418`); consider
a per-client consent prompt in the overlay for the first connection of a new caller
(`src-tauri/src/callers.rs`); document the Windows ACL behaviour precisely in `docs/privacy.md`.

---

## F-06 — MCP instructions describe the old defaults — **Confirmed, Low**

`bridge/openskydive_bridge/mcp_server.py:29-33` (`INSTRUCTIONS`: "In Normal mode, the default, it asks about
a step you drive that has words such as delete or send ... In Safe mode it also asks before other steps that
look risky ... the user can make it ask before every step"), `:56-72` (`ACT`: "openSkydive reads titles and
code to decide when it asks the user first (in its Safe mode)"), `:152-154` (`run_task`: "When it asks before
a step is up to the user's Normal or Safe mode ... Spotting risky steps is best effort"), `:178-205`
(`build_server`, `task_status`, `stop`), `src-tauri/src/remote.rs:234-237` (modes an agent may set/name).

After the new defaults, `confirm_all: true` means ask before *every* click/keystroke and Safe mode is the
default (`src-tauri/src/settings.rs:314-353`, `src-tauri/src/app.rs:173-184`). The text given to an external
agent's model therefore understates the real confirmation policy and calls the wrong mode the default. It is
a **fails-safe** mismatch (the app asks more than the agent is told), so no bypass; but negligent guidance
to other agents is a security-relevant accuracy defect.

**Proposed fixes:** update `INSTRUCTIONS`, `ACT` and `run_task`/`begin` docstrings to describe Safe
mode/ask-before-every-step as the default and the switches that change it; add a test that the instructions
mention the current default (a text assertion, not a safety-logic change); keep "Spotting such steps is best
effort" only where it still applies. This is documentation inside code, so it is a code change — **not made
here** (report only).

---

## F-07 — Redactor's deliberate blind spots — **Confirmed, Low**

`bridge/openskydive_bridge/redact.py:14-18` (`MIN_SECRET_LENGTH = 8`; comment: "shorter values are left to
the shapes below ... lower it if a provider issues keys this short"), `:22-30` (`_TOKEN` requires ≥16
characters and a digit; shapes cover bearer, JWT, `sk-`, `key=`, URL userinfo), `:40-49`
(`Redactor.from_env` collects only `KEY_VARIABLES` values of ≥8 characters; `scrub` replaces those exactly
then applies shapes), `:129-140` (`ScrubbedStream.write` scrubs each write alone — the comment explicitly
notes "a key split across two writes would pass; buffer to line ends if a writer ever splits one"),
`:153-158` (`scrub_stderr` installs that stream and `logging.basicConfig`),
`bridge/openskydive_bridge/__main__.py:345-346` (same redactor for the whole process),
`bridge/openskydive_bridge/model_config.py:84` (`KEY_VARIABLES` list),
`bridge/openskydive_bridge/protocol.py:131-141` (every outbound event/reply goes through `scrub_tree`).

**Suspected impact:** a short or digit-free key, or one written across two `stderr.write` calls, could reach
stderr or an outbound protocol line as cleartext. No such key shape is used by the listed providers today
(their keys are long `sk-`/JWT-like values), and `GIVEN` (`:103-126`) additionally hides passwords the user
gave, so no leak was observed.

**Proposed fixes:** exact-value replacement for every non-empty `KEY_VARIABLES` value regardless of length
(with a guard against very short values blanking ordinary words, e.g. only when adjacent to `key`/`token`
or `Bearer`), line-buffered `ScrubbedStream`, and a test that constructs unusual key shapes and split
writes. Re-run `bridge/tests/test_redact.py` equivalents after any change.

---

## F-08 — Run logs accept arbitrary unscrubbed fields — **Confirmed, Low**

`bridge/openskydive_bridge/run_log.py:1-11` ("holds no user content: no task text, typed text, code, window
title or tree, only their lengths where a length helps"), `run_log.py:85-94` (`mark(event, **fields)` writes
`json.dumps` with `default=str` and **no scrub**), `run_log.py:24-28,34-41` (7-day/2000-file retention,
`OPENSKYDIVE_RUN_LOGS=off`), `bridge/openskydive_bridge/jiuwen_rails.py:211-223` (`tool_call` logs
`name = ctx.inputs.tool_name`; `_usage` at `:230-244` logs model, provider, generation id, token counts),
`bridge/openskydive_bridge/jiuwen_agent.py:270-271,294-295` (`plan` logs `outcome.records`; local tool
records are logged verbatim), `docs/privacy.md:381-384` (the documented list of run-log fields).

The convention is currently honoured (callers pass lengths, fixed words, ids, tool names — see
`jiuwen_agent.py:139,178,226` and `jiuwen_rails.py:222` "a fixed word, never the error's text"), but there
is no enforcement: any future `mark(..., detail=some_user_text)` writes that text to a retained JSONL file.

**Proposed fixes:** whitelist field names/values in `RunLog.mark` (or pass `Redactor.scrub` + `without_paths`
there), reject string fields above a length bound, and add a test that `mark("x", text="<task text>")`
cannot write free text. No changes here.

---

## F-09 — Screenshot pixels are deliberately not redacted — **Confirmed, Low**

`bridge/openskydive_bridge/redact.py:52-67` (`scrub_tree` skips `data` of an image block and `preview` of a
confirm; comment "Pixels are not text: a scrub could only corrupt them, and scanning a 2 MB screenshot takes
50 ms"), `docs/privacy.md:10-12` ("To the model provider you pick: your task, and the screenshots and
accessibility text of the apps the agent works in"), `docs/privacy.md:79-95` (the check for deleting and
paying sends window text, with exclusions), `bridge/openskydive_bridge/authorizer.py:310-336,352-370`
(previews and screen text bounds, scrub then cut), `src-tauri/tauri.conf.json:16` (CSP: `connect-src ipc:
http://ipc.localhost`, no outbound fetch from webviews).

**Suspected impact:** a password, API key or private message *visible on screen* is part of a screenshot sent
to the chosen model provider (and to OpenRouter's chosen host), even when `redact.py` keeps the same string
out of logs and events. This is inherent to a screenshot-driven computer-use agent, and the user picks the
provider, but it should be stated as a boundary.

**Proposed fixes:** keep the current design (scrubbing pixels is impractical) but (a) surface "what leaves
your computer" at the point where a provider/voice is enabled, (b) make Private mode's shared-app limit
(`src-tauri/src/settings.rs:375-377`, `scope.py`) prominent, and (c) if cheap screen-text OCR is already
available, warn when key-shaped text would be in the next picture. No code changes here.

---

## F-10 — Unbounded MCP request lines after login — **Confirmed, Low**

`src-tauri/src/remote.rs:512-517` (`MAX_LOGIN = 4096`, `LOGIN_TIMEOUT = 3s`, `WRITE_TIMEOUT = 250ms`),
`src-tauri/src/remote.rs:637-674` (`Hub::serve` → `logs_in` bounds the first line with
`reader.take(MAX_LOGIN).read_line`; `listen` then uses `reader.lines().map_while(Result::ok)` with no
limit), `src-tauri/src/remote.rs:239-283` (`parse_action` parses each line as JSON),
`bridge/openskydive_bridge/app_link.py:14` (`MAX_LINE = 64 * 1024 * 1024` for replies),
`src-tauri/src/remote.rs:117` (`HELD_MAX = 16` bounds queued requests).

**Suspected impact:** a local process that knows the token can stream an enormous line and grow the app's
memory; the write timeout and bounded inbox limit the blast radius but not the read. It needs the token
(F-05) and local access, so this is an availability nit, not a remote DoS.

**Proposed fixes:** apply a byte cap to post-login lines (e.g. `BufReader::take` per line, or reject a line
longer than the largest legitimate `step`/`run_task` payload), and add a Rust test for an oversized line.

---

## F-11 — Keys reach the bridge through its environment — **Confirmed, Low**

`src-tauri/src/backend.rs:118-129` (`Invocation::command` removes `voice_chat::VARIABLES` from the inherited
environment, then `.envs(self.env)`), `src-tauri/src/app.rs:214-231` (`bridge_invocation` adds
`server_vault(...).given(name)`, `brain::credentials`, `voice_setup::credentials`),
`src-tauri/src/keys.rs:100-113` (environment → login shell → keychain lookup),
`src-tauri/src/keys.rs:126-140` (`SystemVault` = Keychain/Credential Manager/Secret Service),
`src-tauri/src/remembered.rs:10,30-42` (key text cached in memory for the process),
`docs/privacy.md:172-179` ("Your keys stay in the system keychain (or your environment)"),
`src-tauri/src/chatgpt.rs:107-125` (the ChatGPT `Record` in the keychain also holds `email`, `subject`,
refresh/access tokens; deliberately no `Debug`),
`src-tauri/src/chatgpt.rs:713-718` (`answer_line` sends the hour token to the bridge alone),
`src-tauri/src/hands.rs:59-63` (`webview_may_send` refuses `model_access` lines from a page),
`src-tauri/src/app.rs:935-939,2975-2992` (only the core answers `model_access_wanted`).

**Suspected impact:** on Linux, `/proc/<pid>/environ` of the child is readable by the same user; on Windows,
a process with sufficient rights can read another process's environment, and crash dumps may include it.
Not a new boundary (the same user can read the keychain through the app), but worth naming. No key is
written to a file of ours (`src-tauri/src/keys.rs:1-2`), no key is in web storage (only mic/voice-sound and
the star-prompt flag use `localStorage`/`sessionStorage`: `src/main.ts:158,175-177`,
`src/ui/starPrompt.ts:11`), and CSP blocks webview network egress (`src-tauri/tauri.conf.json:16`).

**Proposed fixes:** keep the env-based handoff (simplest for a subprocess) but consider a one-shot pipe/fd
handshake for the key on platforms that support it; scrub the child's environment of all
`KEY_VARIABLES` before `.envs` (as is already done for `voice_chat::VARIABLES`); add a test that no key
appears in a command line, file or event (`src-tauri/src/keys.rs:255-262` and
`src-tauri/src/brain.rs:213-217` are the existing pattern).

---

## F-12 — CI update-QA downloads an installer by TLS alone — **Suspected, Low**

`.github/workflows/build.yml:197,214,232` (`curl -fsSL -o ... https://github.com/$GITHUB_REPOSITORY/releases/latest/download/...`,
used by `qa/update/macos.sh`, `qa/update/windows.ps1`, `qa/update/linux.sh` as the "old" installed app for
update tests), `.github/workflows/build.yml:39-40` and throughout (actions pinned to full SHAs),
`.github/workflows/build.yml:349-351,352-380` (the *new* release files are signed and
`scripts/verify-updates.sh` checks minisign signatures before the manifest is published),
`scripts/verify-updates.sh:9-16`, `scripts/update_manifest.py:40-59`,
`src-tauri/src/install.rs:19-25,232-308` (the app's own updater verifies the built-in public key, caps the
download at 1 GiB and 30 minutes).

**Suspected impact:** the three QA jobs fetch and execute the previously published installer without a
pinned digest; a replaced release asset would be run on the CI runner. The runner is ephemeral, the
repository's own release is the source, and actions are SHA-pinned, so this is low. Not verified dynamically.

**Proposed fixes:** pin the "old" asset to a tag + SHA-256 and verify before use, or use the artifact of a
prior tagged workflow run; keep the existing signature verification for the new files. Workflow edits are
**not** made here and require asking first (see the pre-merge section).

---

## F-13 — A gateway variable can redirect a provider key and audio — **Confirmed, Low**

`bridge/openskydive_bridge/live_gemini.py:48-56,82-85` (`address(env) = gateway(env,
"OPENSKYDIVE_GEMINI_URL", ("wss", "ws")) or URL`), `bridge/openskydive_bridge/live_gemini.py:169`
(`websockets.connect(url, ..., additional_headers={"x-goog-api-key": key})`),
`bridge/openskydive_bridge/model_config.py:146-160` (`gateway`: secure scheme anywhere; plain scheme only
loopback; no host allowlist), `docs/privacy.md:172-174,183-185` (documented: with that variable the Gemini
key and all Cloud voice traffic go to that address instead of Google, "but only when the app was started
with that variable"), `bridge/openskydive_bridge/voice_proxy.py:12-23` (proxy selection).

**Suspected impact:** any process able to set the app's startup environment can redirect the Gemini key,
speech and permitted pictures to a `wss://` host it controls. TLS is enforced, credentials in the URL are
refused, and the destination is named in `docs/privacy.md` as `AGENTS.md` requires, so this is an explicit,
documented escape hatch rather than a hidden one.

**Proposed fixes:** show the active voice/gateway destination in Settings → Voice, require an extra click
when it is not a known provider host, and consider an allowlist for `wss` gateways while keeping loopback
`ws` for local relays.

**Reviewed with F-04:** `address()` still goes through `gateway()` with `("wss", "ws")`, but the shared check now
also refuses look-alike loopback names, IDN and encoded hosts, and the WebSocket dial of every live client
(`ws_connect.without_redirects`) cannot be redirected to another host. `ws` remains loopback only, `wss` is the
only scheme for a remote gateway, and a loopback relay is never handed to a system proxy. Showing the active
destination in Settings → Voice and a host allowlist remain out of scope (no new destination was added).

---

## Controls verified (no finding)

These were read and look sound; listed so the audit's coverage is explicit.

**Key storage**
- System keychain only, no key file of ours: `src-tauri/src/keys.rs:1-2,126-140`; `docs/privacy.md:172-179`.
- `store_key` accepts only known variables, trims, rejects empty, and refuses unknown variables without
  echoing the supplied secret: `src-tauri/src/keys.rs:87-89,115-124,255-268`.
- One keychain entry per custom address (`OPENSKYDIVE_API_KEY@<address>`), with an unnamed-entry migration:
  `src-tauri/src/keys.rs:22-54,57-79`; `src-tauri/src/settings.rs:735-750,453-462`.
- Environment → login shell → keychain order; login-shell lookup validates the variable name and bounds the
  command: `src-tauri/src/keys.rs:99-113`; `src-tauri/src/login_env.rs:25-29,206-216`.
- Chat-plan sign-in stored as a JSON `Record` in the keychain with no `Debug`, hour-long access token to the
  bridge alone, webviews cannot send `model_access`: `src-tauri/src/chatgpt.rs:107-125,713-718`;
  `src-tauri/src/hands.rs:59-63`; `bridge/openskydive_bridge/plan_access.py:28-50`;
  `bridge/openskydive_bridge/protocol.py:27-28`.
- `settings.json` writes are atomic-ish (temp file + rename, `0o600` on Unix, permissions preserved, symlink
  chain followed): `src-tauri/src/settings.rs:592-659,704-711`; damaged files fall back to
  `Settings::careful()` with private mode, no mic, no voice approvals, no update checks
  (`src-tauri/src/settings.rs:562-590,356-372`), and the person is told
  (`src-tauri/src/settings.rs:676-690`).
- Webview CSP and capabilities are narrow: `src-tauri/tauri.conf.json:16`;
  `src-tauri/capabilities/default.json:5-6`; `src-tauri/capabilities/alarm.json`.

**Logs / redaction**
- Every Python stderr write and log record is scrubbed; every protocol event/reply is scrubbed:
  `bridge/openskydive_bridge/__main__.py:345-346`; `redact.py:153-158`; `protocol.py:131-141`.
- Given passwords are hidden from stderr in memory for the process's life:
  `redact.py:103-126`; `session.py:416`; `docs/privacy.md:121-128`.
- Error text is bounded/fixed in many paths: `server.py:59,64,75`; `driver.py:133`;
  `jiuwen_rails.py:222` ("a fixed word, never the error's text"); `plan_runner.py:1506`.
- Doctor's one-line report is scrubbed twice: `bridge/openskydive_bridge/doctor.py:417-426`.
- `History` skips Private-mode tasks, retries of unknown tasks and reminder requests:
  `src-tauri/src/history.rs:98-123,39-85`; `src-tauri/src/app.rs:1432-1448`.
- Run logs have retention (7 days / 2000 files) and an off switch: `run_log.py:24-28,34-41,108-113`.

**Data sent to providers**
- One provider list read by Rust and Python; addresses are HTTPS for cloud providers, loopback for local
  ones: `bridge/openskydive_bridge/providers.json`; `src-tauri/src/providers.rs:19-25,45-52`.
- `OpenRouter` routing/reasoning fields are explicit and bounded: `model_config.py:241-268`.
- The local chat brain refuses non-loopback endpoints, disables proxies and redirects:
  `chat_wire.py:129-130,159-174`.
- Texts given to MCP callers have keys and local paths removed:
  `remote_control.py:83-95`; `local_status.py:41-54`; `docs/privacy.md:513-518`.
- Question previews/screen text are size-bounded, scrubbed before cutting:
  `authorizer.py:310-336,352-370`.
- Private mode's shared-app limit and the "ask first" files are untouched by this audit
  (`src-tauri/src/settings.rs:375-377`; `gate.py`, `arbiter.py`, `hands_off.py`, `scope.py`), as
  `AGENTS.md` requires.

**MCP**
- Off by default; loopback-only socket; 32-byte random token; constant-length comparison; bounded login
  line/time; new token whenever the door opens; token file removed when off:
  `src-tauri/src/settings.rs:346`; `src-tauri/src/remote.rs:452-466,512-517,533-557,600-615`;
  `src-tauri/src/app.rs:2701,2742`; `app_link.py:9-18,95-108`.
- Event field allowlist by event type and whether the caller started the task:
  `src-tauri/src/remote.rs:170-208` (and its tests at `:707-760`); `docs/privacy.md:507-522`.
- Remote clients cannot set Background mode or ask for arbitrary modes; a task started by the person is
  almost invisible to them: `src-tauri/src/remote.rs:234-237,239-283`; `remote_control.py:76-78`.
- Step answers go only to the sender; a step's `code` is checked before it reaches the bridge:
  `src-tauri/src/app.rs:2975-2992`; `bridge/openskydive_bridge/remote_control.py`; `protocol.py:153-165`.

**Update checks**
- Off by default (`src-tauri/src/settings.rs:349`); daily at most, one GET with a fixed user agent and a
  20-second curl timeout: `src-tauri/src/update.rs:12,21-25,171-177,358-392`;
  `src-tauri/src/app.rs:2640-2660`; `docs/privacy.md:527-529`.
- Release JSON is schema-checked, versions parsed strictly, asset URLs must start with the project's
  GitHub prefix; Windows `open_link` requires `https://` and rejects NUL:
  `src-tauri/src/update.rs:28-47,88-100,179-199,402-430`.
- Install requires a signature from the built-in minisign key, a size cap, timeouts and an explicit click:
  `src-tauri/src/install.rs:19-25,115-151,232-308`; `src-tauri/update-key.pub:1`;
  `docs/privacy.md:530-535`; `scripts/update_manifest.py:40-59`; `scripts/verify-updates.sh:9-16`.

**Build downloads**
- Pinned driver commit + patch series, not a moving branch: `scripts/computer-use.ref:6-7`;
  `scripts/setup-agent.sh:30-35,93-99`; `scripts/bundle-runtime.ps1:27-34,41-43`.
- Speech-model downloads are fixed GitHub HTTPS URLs with expected sizes and SHA-256 verification,
  `certifi` TLS context, a 30-second timeout, `filter="data"` extraction and a single-download lock:
  `bridge/openskydive_bridge/voice_models.py:41-49,78-100,115-140,143-160`.
- Actions pinned to SHAs; `npm ci` (and `npm ci --ignore-scripts` where only checking) rather than
  arbitrary install scripts: `.github/workflows/build.yml:39-40,56,312,364`;
  `.github/workflows/windows-safety.yml`.

---

## Before we merge: how to run the unrun Windows checks and a Python 3.12 pytest run

**No workflow was changed.** Three ways, in order of preference; option A needs your approval because it
changes a workflow, options B and C do not.

**A. Ask first, then add CI jobs to the branch-push workflow (recommended).** With your approval I would
add jobs to `.github/workflows/windows-safety.yml` (the workflow you allowed to stay) that copy the exact
commands from `.github/workflows/tests.yml`, so the checks run on every push to this branch:

| Check to copy | Source | Exact commands |
| --- | --- | --- |
| TypeScript + overlay on Windows | `tests.yml:88-102` (`overlay-windows`) | `setup-node` 22, `npm ci`, `npx tsc --noEmit`, `npx vitest run` |
| Bridge on Windows | `tests.yml:441-464` (`bridge-windows`) | `setup-python 3.12`, `python -m pip install --quiet -e ".[dev,live]" "numpy<2.6"`, `../scripts/build-screen-stream-win.ps1`, then the 14-file `python -m pytest -q ...` list |
| Driver on Windows | `tests.yml:466-546` (`driver-patches`, `matrix.os: windows-latest`) | fetch pinned commit, `computer_use_patches.py apply`, `pip install`, `build_windows()`, `dotnet run --project tests/native/windows/IntentTests.csproj`, and the listed pytest/unittest invocations |
| **Full Python 3.12 pytest run** | new job, `setup-python 3.12` on `windows-latest` | after the same install steps, `python -m pytest -q -rs --continue-on-collection-errors` on the whole `bridge/tests` tree (the full suite, not just the targeted 14 files); upload the log as an artifact |

Why a workflow is the practical route: `tests.yml` only triggers on `pull_request`, `push` to `main`, or
`workflow_dispatch` (`.github/workflows/tests.yml:7-11`); `gh workflow run tests.yml --ref <branch>`
returns 404 because dispatch requires the workflow on the default branch and `cali009/Skydive`'s `main` has
only `README.md`; a PR fails with "no history in common with main" because `ca339334`'s history is unrelated
to `ea707a0`. A push-triggered workflow on this branch avoids both (that is why `.github/workflows/windows-safety.yml`
exists).

**B. Run the same commands on a Windows machine or VM without any workflow change.** On the user's Windows
desktop (or a throwaway VM, *not* with their keys — `AGENTS.md`), clone this branch and run the four command
blocks from `tests.yml` above in PowerShell; for the Python 3.12 full run use `py -3.12 -m venv .venv312`,
`uv pip install --python .venv312 ...` (or `python -m pip install -e "bridge[dev,mcp,live]" ...`), then
`python -m pytest -q -rs --continue-on-collection-errors`. Post the console output as evidence. I can write
a single `scripts/verify-windows-checks.ps1` that runs these, but writing that script is a code change and
would need approval under "report only".

**C. Local 3.12 attempt here (currently blocked, so not a pass).** `scripts/test-env.sh:22` wants
`uv venv --python 3.12`; `uv python install 3.12` fails in this sandbox with
`invalid peer certificate: UnknownIssuer` on the `github.com/astral-sh/python-build-standalone` asset, and
`curl -fsSL` to the same asset fails `SSL_ERROR_SYSCALL` at `release-assets.githubusercontent.com:443` (not
an allowed outbound host). `UV_NATIVE_TLS=1` did not change that. The existing `bridge/.venv` is Python
3.11, which is why the earlier full run produced 66 stable failures / 277 errors from PEP 701 syntax and
`tarfile(filter="data")` (see `HANDOFF.md`). So a genuine 3.12 full pytest run needs the Windows runner in
option A, or the user's machine in option B.

**Suggested gate before merge:** all four `tests.yml` Windows checks green on this branch's HEAD, a full
Python 3.12 pytest run green (or its failures triaged as pre-existing and listed), plus the existing
`core-windows`/`windows-exe` jobs green (already true at
https://github.com/cali009/Skydive/actions/runs/53099292990).

---

## What I did not run

- No code, dependency, settings, configuration or workflow changes (report only). No live tests, real
  input, model calls, microphone use, network probes or dynamic/penetration testing.
- No `cargo test`/`clippy` locally (no Rust toolchain); the Rust evidence above is static.
- The four Windows checks from `tests.yml` (`overlay-windows`, `bridge-windows`, `driver-patches` Windows
  leg, and the associated TypeScript/overlay checks) and `scripts/test.sh`'s Windows legs remain **unrun**.
- No full Python 3.12 pytest run: blocked as described above; the available venv is 3.11.
- No installer signing, installation on a real Windows desktop, or hardware/driver behaviour tests.
- No verification of the external pinned driver's source beyond the checkout staged at
  `bridge/.venv/computer-use` and the project's own `docs/privacy.md` description (F-02).
