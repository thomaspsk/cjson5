"""Run from a fresh installed environment, including with Python -I.

Uses only stdlib; distribution and runtime assertions are separate from checkout
import checks. CI runs the semantic suite against a copied tests directory too.
"""
from importlib import metadata
from pathlib import Path
import asyncio
import io
import json

import cjson5
from cjson5 import _core


def main(expected_version=None):
    package = Path(cjson5.__file__).resolve().parent
    assert package == Path(_core.__file__).resolve().parent
    assert package.parent.name in ('site-packages', 'dist-packages'), package
    assert (package / 'py.typed').is_file()
    assert (package / '__init__.pyi').is_file()
    dist = metadata.distribution('cjson5')
    if expected_version is not None:
        assert dist.version == expected_version, (dist.version, expected_version)
    assert not dist.requires, dist.requires
    files = [str(file).replace('\\', '/') for file in dist.files]
    for name in ('LICENSE', 'UNICODE-LICENSE.txt'):
        assert any(file.endswith('/' + name) for file in files), (name, files)
    assert dist.metadata['Requires-Python'] == '>=3.11'
    assert dist.metadata['License-Expression'] == 'CC0-1.0 AND Unicode-3.0'
    settings = {'name': 'é😀', 'items': [1, 2.5, True, None]}
    text = cjson5.dumps(settings, quote_keys=False, quote_style='single', trailing_commas=True)
    assert cjson5.loads(text) == settings
    assert json.loads(cjson5.dumps(settings, allow_nan=False)) == settings
    stream = io.StringIO()
    assert cjson5.dump(settings, stream, indent=2) is None
    stream.seek(0)
    assert cjson5.load(stream) == settings
    assert not stream.closed
    assert asyncio.run(cjson5.aloads(asyncio.run(cjson5.adumps(settings)))) == settings
    print(f'Installed cjson5 {dist.version}: {package}; native: {_core.__file__}')


if __name__ == '__main__':
    main()
