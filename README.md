# Chess Sparring for Windows

Engine assistance in rated games against humans is cheating and violates site
rules. This tool is for bot games, local games and analysis.

Local chess training with Tk, python-chess and Stockfish 17.1. The root
`starter.exe` is a single-file Windows x64 application, including Python and the
engine. Python is not needed to run it. Screen capture starts off on each launch;
the app uploads nothing. Ollama, when enabled, receives images on localhost only.

## Download and verify

Clone with Git LFS installed (`git lfs install`), or download starter.exe from the
GitHub file page or a Release; a clone without LFS gets a small pointer file
instead of the exe. Download `starter.exe.sha256` and `BUILD_INFO.txt` alongside it.

```powershell
Get-FileHash starter.exe -Algorithm SHA256
```

Compare with `starter.exe.sha256` (case does not matter). A checksum detects
changes; it is not a publisher signature. `BUILD_INFO.txt` identifies the source
commit, build date, Python and PyInstaller versions. Local builds with modified
runtime sources also record that fact and the diff hash. The committed exe may
lag behind main; check its build information before reporting a source-only fix.

GitHub currently includes 10 GiB storage and 10 GiB monthly LFS download bandwidth
on Free/Pro, replacing the old 1 GB/1 GB quota. Each roughly 85 MB download uses
bandwidth; each distinct version uses storage. Releases are an optional alternative.
See [current billing](https://docs.github.com/en/billing/concepts/product-billing/git-lfs).
Keep $0 spending limits for LFS and Actions if you require zero-dollar operation.

## Quick start: manual board

1. Double-click `starter.exe` and read the first-run notice.
2. Select your side and click **Move both sides manually**.
3. Drag a piece, or click its source and destination. Enter both sides in turn.
4. The red arrow shows Stockfish's best move; analysis refreshes after each move.
5. Use **Undo last move**, **New game**, or **Sync current game** with a complete FEN.

Illegal moves are rejected; promotions offer a piece chooser. Games are saved
after every accepted move under `%LOCALAPPDATA%\ChessSparring\games`.
See [manual controls](docs/manual-board.md) and [coaching](docs/coaching.md).

## Screen viewing and local sparring

For a fixed flat 2D board, select your game window and click **Start live view**.
Calibrate from the starting position; watching starts automatically. The app
mirrors detected moves and shows your reply arrows. Keep the board visible and
recalibrate after zoom, theme, orientation or size changes. [Live-view guide](docs/live-screen.md).

**Experimental Ollama vision** is retained for moving/3D-board experiments.
gemma3:4b failed recognition checks; its results are not reliable position input.
Ollama/model installation is separate and optional. [Experimental setup](docs/ollama.md).

Automatic key typing requires explicit consent once per app session and a local
game accepting coordinates such as `e2e4` plus Enter. **F8** starts/pauses; **F9**
stops. [Typing and recovery](docs/automatic-play.md). Elo mode supports 1320–3190;
Beginner uses Skill 0–19 and a depth cap without claiming Elo. Full strength is
also available. Analysis Threads/Hash are configurable; sparring uses one thread.

## Safety

SmartScreen or antivirus may warn because this unsigned one-file app uses global hotkeys,
SendInput keyboard injection and screen capture. Verify the checksum before running it;
Windows version information identifies the project but is not a code signature.

## Build from source

On Windows use 64-bit CPython 3.12–3.14 with Tcl/Tk, then run `build_exe.bat`.
It installs `requirements-dev.txt`, runs tests, and builds `dist/starter.exe`
with `--onefile`, version information, and an optional `assets/app.ico` if present.
Copy `starter.exe`, `starter.exe.sha256` and `BUILD_INFO.txt` from `dist` to the
repo root together. Keep the executable committed at the root through Git LFS.
Runtime dependencies are in `requirements.txt`; Pillow is required at runtime.

CI tests portable code on Ubuntu and the desktop code on Windows. It verifies
the committed checksum, smoke-tests committed and new executables separately,
prints the new hash in the job summary, and attests the new build. Artifacts
include the checksum and build information and expire after one day.
Run the workflow with `refresh_exe=true` to open a refresh PR; Actions-created PRs
must be permitted in repository settings. The refresh branch gets validation too.

See [build and validation](docs/build-and-validation.md),
[current maintenance evidence](docs/maintenance-report.md), and
[historical validation](docs/validation/README.md).
The default strength comparison is 40 games at 1 second per move; quick runs
are **smoke tests, not strength estimates**. No absolute Elo is certified.

## Releases and license

After review/merge, verify the exe/checksum and CI, then tag the tested commit
with `git tag -a v0.1.0 -m "v0.1.0"` and `git push origin v0.1.0`.
No tag or Release is created automatically. Optionally attach all three download
files to a GitHub Release. See [CHANGELOG.md](CHANGELOG.md).
GPL-3.0-or-later; see [LICENSE](LICENSE), [third-party notices](THIRD_PARTY_NOTICES.md)
and [Stockfish's license](engine/Stockfish-COPYING.txt). Matching engine source is bundled.
