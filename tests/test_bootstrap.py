"""M0 safety/build checks; these do not establish JSON5 conformance."""

import json
from pathlib import Path
import random
import subprocess
import sys
import unittest

import cjson5
from cjson5 import _core


class BootstrapTests(unittest.TestCase):
    def test_dist_03_imports_local_facade_and_extension(self):
        source = Path(__file__).resolve().parents[1] / 'src' / 'cjson5'
        self.assertEqual(source, Path(cjson5.__file__).resolve().parent)
        self.assertEqual(source, Path(_core.__file__).resolve().parent)

    def test_dec_01_containers_and_quoted_keys(self):
        self.assertEqual(
            {'first': [{}, []], 'second': {}},
            cjson5.loads("{'first': [{}, [],], \"second\": {},}"),
        )
        self.assertEqual({'': []}, cjson5.loads('{"": []}'))

    def test_dec_04_duplicate_order(self):
        result = cjson5.loads('{"a": [], "b": [], "a": {}}')
        self.assertEqual(['a', 'b'], list(result))
        self.assertEqual({}, result['a'])

    def test_safe_01_unicode_and_embedded_nul_lengths(self):
        for key in ('é', '😀', '\ud800', 'a\0b'):
            with self.subTest(key=repr(key)):
                self.assertEqual({key: []}, cjson5.loads('{"' + key + '": []}'))
        with self.assertRaises(ValueError):
            cjson5.loads('[]\0{}')

    def test_syn_06_comments_at_token_boundaries(self):
        for text in ('// lead\r[]// tail', '/* lead */[/**/{},]/**/',
                     '// lead\u2028[]', '// lead\u2029[]'):
            with self.subTest(text=text):
                self.assertIsInstance(cjson5.loads(text), list)

    def test_dec_02_rejected_structure_and_eof(self):
        for text in ('', ' ', '// only', '/*', '/*/', '[]/*', '[', '{', '[}',
                     '{]', '[,]', '[[],,]', '{,}', '[[] []]',
                     '{"a" []}', '{"a":}', '{"a": [],,}',
                     '{"a": [] "b": {}}', '[] {}', '[]/', '{"a',
                     '{"a\nb": []}', '/* outer /* inner */ */ []'):
            with self.subTest(text=text), self.assertRaises(ValueError):
                cjson5.loads(text)

    def test_safe_02_depth_boundary(self):
        self.assertIsInstance(cjson5.loads('[' * 512 + ']' * 512), list)
        with self.assertRaises(RecursionError):
            cjson5.loads('[' * 513 + ']' * 513)

    def test_arguments_and_explicit_unimplemented_features(self):
        self.assertEqual([], cjson5.loads(s='[]'))
        for args, kwargs in (((), {}), (('[]', '[]'), {}),
                             ((None,), {}), (('[]',), {'unknown': True})):
            with self.subTest(args=args, kwargs=kwargs), self.assertRaises(TypeError):
                cjson5.loads(*args, **kwargs)
        for text in ('true', '[1]', '{key: []}', '{"a\\u0062": []}'):
            with self.subTest(text=text), self.assertRaises(NotImplementedError):
                cjson5.loads(text)
        with self.assertRaises(NotImplementedError):
            cjson5.dumps(obj={})
        with self.assertRaises(TypeError):
            cjson5.dumps()

    def test_safe_01_generated_container_subset(self):
        rng = random.Random(20261214)

        def value(depth):
            if depth == 0:
                return {} if rng.randrange(2) else []
            children = [value(depth - 1) for _ in range(rng.randrange(4))]
            return children if rng.randrange(2) else dict(enumerate(children))

        for _ in range(100):
            # JSON supplies quoted string keys; generated values are containers.
            text = json.dumps(value(4))
            self.assertEqual(json.loads(text), cjson5.loads(text))

    def test_safe_01_calls_are_silent_and_recover_after_errors(self):
        result = subprocess.run(
            [sys.executable, '-c',
             'import cjson5\n'
             'for _ in range(1000):\n'
             '    try: cjson5.loads(\'{"a": [[],}\')\n'
             '    except ValueError: pass\n'
             '    assert cjson5.loads(\'{"a": [[], {}]}\') == {"a": [[], {}]}\n'
             '    try: cjson5.dumps({})\n'
             '    except NotImplementedError: pass\n'],
            capture_output=True, text=True, check=True,
        )
        self.assertEqual('', result.stdout)
        self.assertEqual('', result.stderr)
