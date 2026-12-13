"""Verify the committed download without comparing non-reproducible builds."""
import argparse
import hashlib
from pathlib import Path
import re


def verify(folder: Path) -> str:
    if not (folder / 'BUILD_INFO.txt').is_file():
        raise ValueError('BUILD_INFO.txt is missing')
    line = (folder / 'starter.exe.sha256').read_text(encoding='ascii').strip()
    match = re.fullmatch(r'([0-9a-fA-F]{64}) [ *]starter\.exe', line)
    if match is None:
        raise ValueError('Invalid sha256sum file')
    actual = hashlib.sha256((folder / 'starter.exe').read_bytes()).hexdigest()
    if actual != match[1].lower():
        raise ValueError('starter.exe checksum mismatch (or an unexpanded LFS pointer)')
    return actual


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('folder', type=Path, nargs='?', default=Path('.'))
    print(verify(parser.parse_args().folder))
