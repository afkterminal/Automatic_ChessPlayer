"""Fetch the pinned, generic x64 official build and its exact matching source."""
from pathlib import Path
import hashlib
import json
import shutil
import urllib.request
import zipfile

ROOT = Path(__file__).resolve().parent.parent
TAG = 'sf_17.1'
URL = f'https://github.com/official-stockfish/Stockfish/releases/download/{TAG}/stockfish-windows-x86-64.zip'
SOURCE = f'https://github.com/official-stockfish/Stockfish/archive/refs/tags/{TAG}.zip'


def fetch(url, path):
    print(f'Downloading {url}', flush=True)
    request = urllib.request.Request(url, headers={'User-Agent': 'ChessSparring-build'})
    with urllib.request.urlopen(request, timeout=120) as response, path.open('wb') as out:
        shutil.copyfileobj(response, out)


def main():
    dest = ROOT / 'engine'
    dest.mkdir(exist_ok=True)
    archive = dest / 'stockfish-windows-x86-64.zip'
    fetch(URL, archive)
    with zipfile.ZipFile(archive) as z:
        exe = next(n for n in z.namelist() if n.endswith('.exe'))
        (dest / 'stockfish.exe').write_bytes(z.read(exe))
        license_name = next(n for n in z.namelist() if n.endswith('Copying.txt'))
        (dest / 'Stockfish-COPYING.txt').write_bytes(z.read(license_name))
    fetch(SOURCE, dest / 'Stockfish-source.zip')
    manifest = {'tag': TAG, 'binary_url': URL, 'source_url': SOURCE,
                'archive_sha256': hashlib.sha256(archive.read_bytes()).hexdigest(),
                'exe_sha256': hashlib.sha256((dest / 'stockfish.exe').read_bytes()).hexdigest(),
                'source_sha256': hashlib.sha256((dest / 'Stockfish-source.zip').read_bytes()).hexdigest()}
    (dest / 'manifest.json').write_text(json.dumps(manifest, indent=2) + '\n')
    archive.unlink()
    print('Stockfish, license, matching source, and SHA-256 manifest are ready.')


if __name__ == '__main__':
    main()
