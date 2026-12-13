# Maintenance validation

Work is on `maintenance/verifiable-windows-builds`, in ten ordered task commits,
with [PR #1](https://github.com/afkterminal/Automatic_ChessPlayer/pull/1) against main.
No force push, history migration, installer, onedir build, tag or Release was used.

Each task ran `python -m unittest discover -s tests -v` on Windows CPython 3.12.10.
Counts below include skipped tests; a skip is not a passing execution of that case.

| Task | Verification run | Result and limits |
| --- | --- | --- |
| 1. Download trust | 72 tests; root SHA-256 comparison | Passed; original binary build recorded from the known prior build and timestamp. |
| 2. Future-only LFS | 72 tests; `git lfs ls-files`; fresh shallow GitHub clone/checksum | Passed; actual exe downloaded, no history migration. |
| 3. CI integrity/provenance | 73 tests; Windows CI; isolated refresh workflow/PR | Passed; changed-exe and missing-metadata failures tested locally; no deliberately corrupt remote upload. |
| 4. Startup/version information | 74 tests; stable full build; packaged smoke test; native version-resource inspection | Passed after fixing a Tcl test-cleanup crash. No custom icon asset exists. |
| 5. Responsible use/consent | 76 tests | Passed after correcting a consent-dialog test gate. Notice/consent state is tested; no manual dialog-appearance review claimed. |
| 6. Platform interface | 78 Windows tests (1 skipped); Ubuntu CI | Passed. macOS was not executed; native desktop app remains Windows-only. |
| 7. Engine manager/Beginner | 85 Windows tests (1 skipped); real command-line exit regression | Passed after fixing a shutdown hang; reuse/reset/error/stale handling tested. |
| 8. Analysis quality | 88 Windows tests (1 skipped) | Passed; exchange and WDL labels remain estimates, not tactical proofs or certified grades. |
| 9. Strength honesty | 90 Windows tests (1 skipped); real 2-game, 50 ms, 8-ply-cap run | Passed; short run correctly incomplete and labeled smoke. Full 40-game strength match not run. |
| 10. Hygiene/final package | 90 Windows tests (1 skipped); full one-file build; packaged smoke test with Python removed from PATH; documentation link check | Passed locally; final branch CI is recorded in the PR checks after this commit. |

Local command logs and package JSON are under ignored `test-output/`.
Historical reports in [validation](validation/README.md) describe earlier source
revisions and must not be read as current compatibility or strength guarantees.
Ollama's recorded recognition failure remains a limitation; no fresh model test
or real-browser-theme compatibility claim is made here.

The refresh workflow was tested on `validation/refresh-exe`; generated
[PR #2](https://github.com/afkterminal/Automatic_ChessPlayer/pull/2) passed both CI
jobs and was closed without merging because it was an isolated validation PR.

Clarifications/approvals requested: the truncated original task list (replaced
by the user's attachment), confirmation of $0 Git LFS/Actions limits, and
permission to enable Actions-created PRs. The latter two were explicitly approved.
No approval was requested for history migration because none was performed.
Release assets remain optional; no paid service, budget increase or model download
was requested as part of this maintenance work.
