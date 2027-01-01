# Release note — F-02, the computer-use driver's own log

*Draft release text for the version that carries patch `0119`. It is a document, not a change to
`.github/workflows/build.yml`: the release job generates `notes.md` there, and release notes at
https://github.com/cali009/Skydive/releases are created as drafts. Copy this section into that
draft, or append it, when the release is published. No workflow or dependency change was made.*

## The driver's log is now count-only

The computer-use driver's execution journal used to keep one plain-text JSONL file per session
with the code of every step, window titles and text read from your windows, field contents,
observation results, error messages and text the agent typed — passwords and private messages
included — even in Private mode, with no size or age limit and no off switch.

It now keeps **fixed words, ids, counts and durations only**, by default, on macOS, Windows and
Linux. There is **no full/unsafe logging mode**. No typed text, passwords, step code, message,
window or field contents, screenshots or native observation bytes reach the new log. Errors,
worker crashes and debug output are represented by a bounded exception name, frame count and
byte counts. If the sanitizer, a cap or a permission check fails, no log is written (fail closed).

New logs are capped at 16 KiB per line, 8 MiB per file before rotation, 64 MiB per folder, 500
files and 7 days; only this policy's own files are pruned, oldest first. On Windows the new folder
has a protected DACL, with inheritance removed, for your user and SYSTEM only; on macOS and Linux
the folder is `0700` and each file `0600`. New logs go in:

- Windows: `%APPDATA%\dev.thinkflowlab.openskydive\driver-logs`
- macOS: `~/Library/Application Support/dev.thinkflowlab.openskydive/driver-logs`
- Linux: `~/.local/share/dev.thinkflowlab.openskydive/driver-logs`

## Logs already on your computer

**Old logs are left exactly as they are: openSkydive does not read, change, delete or prune
them, and the uninstaller leaves them.** They are still in `.computer-use/logs` in your user
folder:

- Windows: `%USERPROFILE%\.computer-use\logs`
- macOS and Linux: `~/.computer-use/logs`

Those older files can still contain step code, window titles, screen text and typed text in
plain text. To remove them, quit openSkydive and delete the files in that folder yourself. The
new caps, permissions and pruning apply only to the new `driver-logs` folder. See
[Privacy: files openSkydive keeps](privacy.md#files-openSkydive-keeps-on-your-computer).

## How this was checked, and what could not be tested

A unique made-up secret is typed through the real driver worker, and every file the test can see
(journals, rotated files, the folder, and captured console output) is searched for it; this runs
in the `driver-patches` job on Windows and Linux CI. The same tests cover an error step, a worker
crash/restart and forced debug events, the `off` mode, failure of sanitizing, caps and
permissions, rotation, age pruning, the Windows ACL and the benchmark reader's fixed-word
`methods`. The patch series is applied twice to the pinned driver commit in CI.

Not covered by the fake-secret search:

- `launcher.log` / `launcher-trace.log` of the isolated-desktop launcher (a SYSTEM-triggered
  child session on Windows; not exercised by these tests).
- OS crash dumps, Windows Error Reporting files and any `*.dmp` output.
- The bridge's live console stderr/stdout split into several writes (`ScrubbedStream`'s
  per-write gap), beyond the `capsys`/`capfd` captures in the tests.
- MCP `_meta` blocks, conversation history, temporary files created outside the test's folder,
  and other components' `*.log` files.
- CI's own `logs/*.txt` artifacts and the job's console output.
- Full-size 8 MiB / 64 MiB / 500-file boundaries and a fake-clock 7-day boundary: the tests
  use reduced caps and a file's real modification time.
- The live `computer_use` code/model conversation: it is the intended data path, not an output,
  and the secret reaches the model by design; the test asserts typing still works.

The upstream issue for the driver project is drafted in `F02_DESIGN.md` and the `0119` patch
note; it has **not** been posted.
