# Build and validation

Run commands below from the repository root. The desktop app and packaged exe
are Windows-only; chess/image modules and their tests also run on Linux/macOS.

## Dependencies and one-file builds

Use native 64-bit Windows CPython 3.12–3.14 with Tcl/Tk (not MSYS2). Run
`build_exe.bat`; an optional directory argument such as `dist\review` separates
the output from an existing executable. The batch file installs
`requirements-dev.txt`, which includes runtime requirements. Pillow is a runtime
dependency for capture, recognition and preview, not merely a build dependency.

The build fetches pinned Stockfish 17.1 and its matching source if needed,
embeds the engine/license/source/manifest, verifies Tk, runs all tests, and
packages with `--onefile --windowed`. Python, Tk and the engine are included.
Startup extracts bundled resources into a temporary directory; allow time and
disk space. Do not change the distribution to an installer or onedir layout.

Copy all three generated download files to the root together: `starter.exe`,
`starter.exe.sha256`, `BUILD_INFO.txt`. The latter records a base source commit;
modified runtime sources are explicitly marked with a diff hash. CI builds from
a checked-out commit without runtime modifications. Checksum verification does
not establish publisher identity or reproduce a PyInstaller build byte for byte.

The version resource is `windows_version_info.txt`. If an `assets/app.ico` is
provided, the batch file embeds it; no custom icon is currently present.

## Automated checks

```powershell
python -m pip install -r requirements-dev.txt
python -m unittest discover -s tests -v
python tools/verify_executable.py
dist\starter.exe --smoke-test test-output\package
```

Read `test-output\package\smoke-test.json` for the last command's result (the
windowed exe has no console output). It checks bundled Tk/Pillow, legal engine
moves, coaching and the labeled 2D fixture. It does not measure Ollama accuracy
or validate a user's browser theme. Only run executables on machines you control.

Windows controller/capture/gesture tests use `skipUnless(os.name == 'nt')`.
Without a Stockfish binary, native-engine tests skip rather than pretending to
execute it. On Linux/macOS set `STOCKFISH_PATH` or install `stockfish`; the
platform interface reports unsupported operations for native desktop control.
Ubuntu CI runs portable tests; Windows CI runs desktop tests and package checks.

An opt-in isolated keyboard integration fixture remains available:

```powershell
dist\starter.exe --verify-package test-output\packaged-white white
dist\starter.exe --verify-package test-output\packaged-black black
```

Run these sequentially: they focus their own fixture windows and use the same
global hotkeys. Read their `verification.json` output. This maintenance pass did
not rerun those full-game keyboard fixtures and makes no new success claim for them.

## CI integrity and refresh PRs

Every push and PR checks the committed exe against `starter.exe.sha256`, requires
`BUILD_INFO.txt`, and runs its smoke test. A separate Windows job builds/tests
the source, smoke-tests `dist/starter.exe`, attests it and publishes its SHA-256
in the job summary. The one-day artifact contains exe/checksum/build information.
Fork PRs cannot publish provenance with a read-only token; trusted builds do.

Dispatch `Build Windows executable` with `refresh_exe=true` to copy the newly
built download files to the root and open a PR against the dispatched branch.
The repository must permit Actions-created PRs. A follow-up dispatch validates
the refresh branch because PR events created using `GITHUB_TOKEN` do not normally
start additional workflows. No direct commit to main is made.

Keep Git LFS and Actions spending caps at $0. Reaching included allowances may
block runs/downloads; do not increase limits to complete a build. Future-only
LFS tracking leaves history unchanged; history migration needs separate approval.

## Strength comparisons

```powershell
python strength_test.py
python strength_test.py --games 2 --move-time 0.05
python strength_test.py --clock-control --clock 120 --increment 1
```

The default is 40 paired games at 1 s per move, matching the app's default.
Quick/incomplete runs are **smoke tests, not strength estimates**, and their new
reports omit relative Elo estimates. Capped games stay `*`, are excluded from
completed-game scores and cause the functional check to fail. Even complete
matches compare only these settings/opponents; they cannot certify absolute Elo.
The archived 20-game/50 ms result is historical smoke evidence:
[JSON](../validation/match_20261210_212148.json),
[PGN](../validation/match_20261210_212148.pgn).

## Source and licensing

`core.py` owns rules, settings, PGNs and the engine manager; `analysis.py` handles
coaching. `windows.py` and `capture.py` expose platform interfaces backed by
`_windows.py` and `_capture_windows.py` on Windows. Board templates and the
experimental Ollama protocol remain separate. See [third-party notices](../THIRD_PARTY_NOTICES.md)
and [GPL license](../LICENSE) when redistributing source or executable.
