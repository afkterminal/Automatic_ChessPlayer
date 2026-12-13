"""Write sidecar metadata for a single-file Windows executable."""
import argparse
from datetime import datetime, timezone
import hashlib
from pathlib import Path
import platform
import subprocess

import PyInstaller


def record(executable: Path, source_commit: str | None = None):
    commit = source_commit or subprocess.check_output(
        ['git', 'rev-parse', 'HEAD'], text=True).strip()
    digest = hashlib.sha256(executable.read_bytes()).hexdigest()
    diff = b'' if source_commit else subprocess.check_output(
        ['git', 'diff', 'HEAD', '--', 'sparring', 'main.py'])
    source_state = ('Source worktree: modified runtime source\nSource diff SHA-256: '
                    + hashlib.sha256(diff).hexdigest() + '\n' if diff else 'Source worktree: clean runtime source\n')
    executable.with_suffix('.exe.sha256').write_text(
        f'{digest}  {executable.name}\n', encoding='ascii')
    built = datetime.fromtimestamp(executable.stat().st_mtime, timezone.utc).isoformat()
    (executable.parent / 'BUILD_INFO.txt').write_text(
        f'Source commit: {commit}\nBuild date (UTC, executable timestamp): {built}\n'
        + source_state +
        f'Python: {platform.python_version()}\nPyInstaller: {PyInstaller.__version__}\n'
        f'SHA-256: {digest}\nFormat: Windows x64 single-file executable\n', encoding='utf-8')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('executable', type=Path)
    parser.add_argument('--source-commit')
    args = parser.parse_args()
    record(args.executable, args.source_commit)
