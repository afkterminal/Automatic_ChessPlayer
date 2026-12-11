"""Check an installed local Ollama server/model; optionally test a saved game image.

Run from the repository root: python -m tools.check_vision --image game.png
No image is sent unless --image is supplied. No screenshot is taken by this tool.
"""
import argparse
import json
from pathlib import Path
from urllib import error, request

from PIL import Image

from sparring.vision import NoRedirect, VisionError, VisionSettings, read_position


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--endpoint', default='http://127.0.0.1:11434')
    parser.add_argument('--model', default='gemma3:4b')
    parser.add_argument('--image', type=Path)
    args = parser.parse_args()
    settings = VisionSettings(endpoint=args.endpoint, model=args.model)
    opener = request.build_opener(request.ProxyHandler({}), NoRedirect())
    try:
        with opener.open(settings.endpoint.rstrip('/') + '/api/tags', timeout=5) as response:
            models = json.load(response).get('models', [])
        names = [model.get('name', '') for model in models]
        if settings.model not in names:
            print(f'Model {settings.model!r} is not installed. Run: ollama pull {settings.model}')
            print('Installed models:', ', '.join(names) or '(none)')
            return 1
        req = request.Request(settings.endpoint.rstrip('/') + '/api/show',
                              data=json.dumps({'model': settings.model}).encode(),
                              headers={'Content-Type': 'application/json'})
        with opener.open(req, timeout=10) as response:
            details = json.load(response)
        capabilities = details.get('capabilities', [])
        if 'vision' not in capabilities:
            print(f'{settings.model} does not advertise vision support: {capabilities}')
            return 1
        print(f'Local Ollama ready: {settings.model}; capabilities: {capabilities}')
        if args.image:
            with Image.open(args.image) as image:
                print('Observed piece placement:', read_position(image, settings))
        return 0
    except VisionError as exc:
        print(f'Vision read rejected: {exc}')
        return 1
    except (ValueError, OSError, error.URLError) as exc:
        print(f'Vision check failed: {exc}. Start Ollama and install the selected vision model.')
        return 1


if __name__ == '__main__':
    raise SystemExit(main())
