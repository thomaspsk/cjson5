"""0.1.9 semantic regressions; no timing assertions."""
import asyncio
import gc
import json
import unittest
from unittest.mock import patch

import cjson5


class DecodingPerformanceTests(unittest.TestCase):
    def test_ascii_spans_keys_cache_collisions_and_boundaries(self):
        sizes = (0, 1, 2, 3, 7, 8, 15, 16, 31, 32, 63, 64, 65, 255, 4095, 4096, 65537)
        expected = [{'abc': 'x' * n, 'axc': ['y' * n, {}, []], '': 'z'} for n in sizes]
        text = json.dumps(expected, separators=(',', ':'))
        for source in (text, text.encode(), bytearray(text.encode())):
            for strict in (False, True):
                with self.subTest(binary=not isinstance(source, str), strict=strict):
                    result = cjson5.loads(source, strict_json=strict)
                    self.assertEqual(result, expected)
                    self.assertEqual(list(result[0]), ['abc', 'axc', ''])
                    self.assertIsNot(result[0]['axc'][1], result[1]['axc'][1])

    def test_ascii_proof_excludes_escaped_and_non_ascii_source(self):
        for value in ('é', '世界', '🙂', '\ud800', '\u2028', '\0', '\\', '"'):
            for ensure_ascii in (False, True):
                graph = {'prefix': 'x' * 10000, value: ['y' * 10000, value]}
                text = json.dumps(graph, ensure_ascii=ensure_ascii)
                sources = [text]
                if '\ud800' not in text:
                    sources += [text.encode(), bytearray(text.encode())]
                for source in sources:
                    for strict in (False, True):
                        with self.subTest(value=repr(value), escaped=ensure_ascii, strict=strict):
                            if strict and value == '\ud800':
                                with self.assertRaises(cjson5.JSON5DecodeError):
                                    cjson5.loads(source, strict_json=True)
                                continue
                            self.assertEqual(cjson5.loads(source, strict_json=strict), graph)
        for text, expected in [(r'{"x":"\xff"}', {'x': 'ÿ'}),
                               (r'{"x":"\u0100"}', {'x': 'Ā'}),
                               (r'{"x":"\ud83d\ude42"}', {'x': '🙂'})]:
            self.assertEqual(cjson5.loads(text.encode()), expected)

    def test_object_member_trivia_and_eof_positions(self):
        text = '/*lead*/{a/*key*/:/*colon*/[1,{b:2,},],a:3,empty:{},}//tail'
        self.assertEqual(cjson5.loads(text), {'a': 3, 'empty': {}})
        for text, position in [('{"a"', 4), ('{"a":', 5), ('{"a" /*x*/', 10),
                               ('{"a": /*x*/', 11), ('{"a" 1}', 5), ('{"a":}', 5),
                               ('{"a":[],}', 8), ('{"a":1 "b":2}', 7)]:
            events = []
            with self.subTest(text=text):
                with self.assertRaises(cjson5.JSON5DecodeError) as caught:
                    cjson5.loads(text, strict_json=True, object_hook=lambda value: events.append(value))
                # Comments are rejected at '/', before the JSON5 EOF boundary.
                expected = text.index('/') if '/' in text else position
                self.assertEqual(caught.exception.pos, expected)
                self.assertEqual(events, [])
            if '/' in text:
                with self.assertRaises(cjson5.JSON5DecodeError) as caught:
                    cjson5.loads(text)
                self.assertEqual(caught.exception.pos, len(text))

    def test_compact_callback_reentry_mutable_snapshot_and_exception_identity(self):
        original = cjson5._decode_policy
        source = bytearray(b'{"ascii":"value","array":[1,NaN,2],"last":"tail"}')
        events = []
        def factory(text):
            policy = original(text)
            def callback(kind, payload, pos):
                events.append(kind)
                gc.collect()
                self.assertEqual(cjson5.loads('{"inside":["ascii",{}]}'), {'inside': ['ascii', {}]})
                source[:] = b'changed'
                return policy(kind, payload, pos)
            return callback
        with patch.object(cjson5, '_decode_policy', factory):
            value = cjson5.loads(source)
        self.assertEqual(value['ascii'], 'value')
        self.assertEqual(value['array'][::2], [1, 2])
        self.assertEqual(value['last'], 'tail')
        self.assertEqual(events, ['constant'])
        failure = RuntimeError('callback marker')
        def fail_factory(text):
            def fail(*args):
                gc.collect()
                raise failure
            return fail
        with patch.object(cjson5, '_decode_policy', fail_factory):
            with self.assertRaises(RuntimeError) as caught:
                cjson5.loads('[{"key":["ascii",NaN]},"tail"]')
            self.assertIs(caught.exception, failure)
        self.assertEqual(cjson5.loads('{"after":["ok",{}]}'), {'after': ['ok', {}]})

    def test_limits_hooks_and_async_member_parity(self):
        text = '{"a":[{"b":1.5}],"a":[2],"c":"ascii"}'
        for strict in (False, True):
            expected = {'a': [2], 'c': 'ascii'}
            self.assertEqual(cjson5.loads(text, max_size=len(text), max_depth=3, strict_json=strict), expected)
            with self.assertRaises(cjson5.JSON5LimitError):
                cjson5.loads(text, max_size=len(text)-1, strict_json=strict)
            with self.assertRaises(cjson5.JSON5LimitError):
                cjson5.loads(text, max_depth=2, strict_json=strict)
            with self.assertRaises(cjson5.JSON5DecodeError):
                cjson5.loads(text, allow_duplicate_keys=False, strict_json=strict)
            events = []
            def hook(value):
                gc.collect()
                events.append(tuple(value))
                return value
            self.assertEqual(cjson5.loads(text, object_hook=hook, strict_json=strict), expected)
            self.assertEqual(events, [('b',), ('a', 'c')])
            self.assertEqual(asyncio.run(cjson5.aloads(text, strict_json=strict)), expected)
