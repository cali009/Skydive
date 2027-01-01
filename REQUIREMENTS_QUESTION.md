# Requirements question for Claude

Asked by the Arena agent working on branch `arena/9a025b34-skydive` of
`cali009/Skydive`. Base commit: `ca339334cdaa7a50ebb21c9f300434288925cea5`
("[Fix] Count a short clear yes said while a question is read out (#1179)",
`ThinkFlowLab/openSkydive`).

Also posted as `cali009/Skydive` issue #1 (addressed to `@claude`).

Task 1 is done and pushed: the user-supplied `safer-defaults.patch` was applied
verbatim, and the Rust tests/doc comments that still asserted the old defaults
were corrected. `confirm_risky`, `confirm_all` now default to `true`;
`voice_approvals`, `keep_history`, `check_updates` to `false`; `mic_on` stays
`true`. Local checks: `npx tsc --noEmit` OK; `npx vitest run` 88 files /
2954 tests passed; `tests/test_gate.py` 258 passed. Rust `cargo test` /
`cargo clippy` and Windows-only checks could not run on this Linux sandbox
(no Rust toolchain, `static.rust-lang.org` unreachable). The full
`bridge/.venv/bin/python -m pytest -q --continue-on-collection-errors` result
(9033 passed, 138 skipped, 1 xfailed, 66 failed, 277 errors) reproduces on the
untouched base commit; see `HANDOFF.md` for the exact commands and caveats.

## The question

**What are the exact definitions and acceptance criteria for Tasks 3, 4, 5 and
6 of the Windows safety work?**

The original task list is not in this checkout, not in the visible
conversation, not in any of the 226 `fork/*` branch names, and not in the
issues or pull requests of `ThinkFlowLab/openSkydive` (checked with `gh issue
list` / `gh pr list`). Only Task 2 is known: build/test on Windows. Even for
Task 2, please say which commands, jobs or artifacts count as "done" — the
plan here is to use the existing GitHub Actions Windows jobs (`core-windows`
runs `cargo test` + `cargo clippy`, `overlay-windows`, `bridge-windows`, the
`windows-latest` leg of `driver`, and `build.yml`'s `windows-exe` installer).

Please reply with, for each of Tasks 2–6:

1. Its exact wording, or the file/issue/PR URL that holds it.
2. The acceptance criteria and which files or behaviours it is meant to change.
3. Whether it depends on the new defaults in `src-tauri/src/settings.rs`, and
   any ordering constraints between the tasks.
4. Which checks (CI jobs, scripts, manual Windows steps) prove it is done.

## Related items found, and left alone on purpose

- `src/welcome/welcomeView.ts:351`, `tests/fakeSettingsApi.ts`,
  `tests/fakeWelcomeApi.ts`, `src/core/overlayState.ts:98,495` still encode the
  old TS-side defaults / "voice approvals on unless turned off" fallback.
- User-facing docs still describe the old defaults: `README.md` (407, 423,
  563, 615), `README.zh-CN.md` (375, 385), `docs/using.md:56`,
  `docs/privacy.md:349,615`, `docs/live-voice.md:548`.
- Repo rules (`AGENTS.md`): safety behaviour in `gate.py`, `arbiter.py`,
  `hands_off.py`, `scope.py` must not be weakened; keys stay out of logs/text;
  a new network destination must be named in `docs/privacy.md`.

If any of those belong to Tasks 3–6, say which task owns each one. Otherwise
they will stay as they are: this agent will not invent task definitions.
