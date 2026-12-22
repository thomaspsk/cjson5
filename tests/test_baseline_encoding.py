"""Renderer growth, tentative ASCII writes and character-limit equivalence."""
from datetime import datetime, timezone
import gc
import json
import random
import sys
import unittest
from unittest.mock import patch
from uuid import UUID

import cjson5


class BaselineEncodingTests(unittest.TestCase):
    common = dict(ensure_ascii=False, allow_nan=False, separators=(',', ':'))

    def test_ascii_escaping_at_growth_boundaries(self):
        for length in (0, 1, 14, 15, 16, 21, 22, 23, 31, 32, 33, 63, 64, 65,
                       127, 128, 129, 255, 256, 257, 4095, 4096, 65535, 65536, 65537):
            for special in ('"', "'", '\\', '\0', '\n', '\t', '\x1f', '\x7f'):
                for position in {0, length // 2, length}:
                    text = 'a' * position + special + 'b' * (length - position)
                    value = [text, '', {'same': text, 'tail': 'done'}]
                    expected = json.dumps(value, **self.common)
                    self.assertEqual(expected, cjson5.dumps(value, **self.common))
                    self.assertEqual(expected.encode(), cjson5.dumps_bytes(value, **self.common))

    def test_tentative_ascii_misses_do_not_change_later_output(self):
        value = ['a' * 650, 'bad"' + 'b' * 650, '', '\0', 'tail', {'x': '\\' * 5000}]
        for single in ('double', 'single'):
            for separators in ((',', ':'), (', ', ': '), (',\t', ':\n'), (', \n\t', ': \t')):
                for quote_keys in (False, True):
                    options = dict(self.common, quote_style=single, separators=separators, quote_keys=quote_keys)
                    expected = cjson5.dumps(value, max_size=sys.maxsize, **options)
                    self.assertEqual(expected, cjson5.dumps(value, **options))
                    self.assertEqual(expected.encode(), cjson5.dumps_bytes(value, **options))

    def test_unicode_and_character_caps_match_checked_renderer(self):
        value = [{'clé': 'éπ😀\ud800\u2028\u2029' * 40, 'ascii': 'x' * 650}] * 30
        for ascii in (False, True):
            for quote in ('single', 'double'):
                options = dict(self.common, ensure_ascii=ascii, quote_style=quote)
                expected = cjson5.dumps(value, max_size=sys.maxsize, **options)
                self.assertEqual(expected, cjson5.dumps(value, **options))
                self.assertEqual(expected.encode(), cjson5.dumps_bytes(value, **options))
                for cap in (len(expected) - 1, len(expected), len(expected) + 1):
                    if cap < len(expected):
                        with self.assertRaises(cjson5.JSON5LimitError):
                            cjson5.dumps(value, max_size=cap, **options)
                    else:
                        self.assertEqual(expected, cjson5.dumps(value, max_size=cap, **options))

    def test_seeded_graphs_match_checked_path_across_formats(self):
        rng = random.Random(20261222)
        alphabet = 'ab "\'\\\0\b\f\n\r\téπ😀\u2028\ud800'
        for _ in range(250):
            value = [{'key': ''.join(rng.choice(alphabet) for _ in range(rng.randrange(80))),
                      'index': i, 'float': rng.choice((-0.0, 12.5, 1e30)), 'ok': i % 2 == 0}
                     for i in range(rng.randrange(1, 15))]
            options = dict(self.common, ensure_ascii=bool(rng.getrandbits(1)),
                           quote_style=rng.choice(('single', 'double')),
                           trailing_commas=bool(rng.getrandbits(1)))
            expected = cjson5.dumps(value, max_size=sys.maxsize, **options)
            self.assertEqual(expected, cjson5.dumps(value, **options))
            self.assertEqual(expected.encode(), cjson5.dumps_bytes(value, **options))

    def test_large_native_callback_mutation_and_failure_cleanup(self):
        uid = UUID(int=123)
        stamp = datetime(2026, 1, 2, tzinfo=timezone.utc)
        for fail in (False, True):
            original = UUID.int
            error = RuntimeError('callback sentinel')
            root = [{'prefix': 'x' * 200000}, uid, {'tail': stamp}]
            expected = [{'prefix': 'x' * 200000}, str(uid), {'tail': stamp.isoformat()}]
            calls = []
            def getter(value):
                calls.append(value)
                root.clear()
                gc.collect()
                self.assertEqual('{"ok": true}', cjson5.dumps({'ok': True}))
                if fail:
                    raise error
                return original.__get__(value, UUID)
            with patch.object(UUID, 'int', property(getter)):
                if fail:
                    with self.assertRaises(RuntimeError) as caught:
                        cjson5.dumps(root, native_types=True, **self.common)
                    self.assertIs(error, caught.exception)
                else:
                    self.assertEqual(expected, json.loads(cjson5.dumps(root, native_types=True, **self.common)))
            self.assertEqual([uid], calls)
            self.assertEqual('[1,2]', cjson5.dumps([1, 2], **self.common))
