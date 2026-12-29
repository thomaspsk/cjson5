"""Plain-run boundaries, in-place compaction and reentrant decoder policies."""
import asyncio
import gc
import json
import unittest
from unittest.mock import patch
import warnings

import cjson5


class DecodingStringTests(unittest.TestCase):
    def test_compact_escaped_callback_reentry_gc_and_mutable_snapshot(self):
        original = cjson5._decode_policy
        for width in ('a', '界', '🙂'):
            value = '\n' + width * 100
            text = json.dumps([value, float('nan'), value], ensure_ascii=False)
            source = bytearray(text.encode())
            events = []
            def factory(text):
                policy = original(text)
                def callback(kind, payload, pos):
                    events.append(kind)
                    gc.collect()
                    self.assertEqual(cjson5.loads('["nested\\n"]'), ['nested\n'])
                    source[:] = b'changed'
                    return policy(kind, payload, pos)
                return callback
            with patch.object(cjson5, '_decode_policy', factory):
                result = cjson5.loads(source)
            self.assertEqual(result[::2], [value, value])
            self.assertEqual(events, ['constant'])
        sentinel = UnicodeDecodeError('utf-8', b'\xff', 0, 1, 'callback error')
        def fail_factory(text):
            def fail(*args):
                gc.collect()
                raise sentinel
            return fail
        with patch.object(cjson5, '_decode_policy', fail_factory):
            with self.assertRaises(UnicodeDecodeError) as caught:
                cjson5.loads('["\\n' + 'x' * 100 + '",NaN,"tail"]')
        self.assertIs(caught.exception, sentinel)
        self.assertEqual(cjson5.loads('["after\\n"]'), ['after\n'])

    def test_ascii_escape_proof_covers_values_and_both_key_forms(self):
        for spelling in (r'\u007f', r'\u0080', r'\u00e9', r'\u0100', r'\ud83d\ude42'):
            for text in ('["' + spelling + '","plain"]', '{"' + spelling + '":"plain"}'):
                for strict in (False, True):
                    for source in (text, text.encode()):
                        self.assertEqual(cjson5.loads(source, strict_json=strict), json.loads(text))
        for text in (r'{\u0061: "plain"}', r'{\u00e9: "plain"}', r'{\u0100: "plain"}'):
            self.assertEqual(cjson5.loads(text), {json.loads('"' + text[1:text.index(':')] + '"'): 'plain'})
        # Ordinary controls stay ASCII; non-ASCII comments do not prove spans ASCII.
        self.assertEqual(cjson5.loads(r'["\n\t\u0000"]', strict_json=True), ['\n\t\0'])
        self.assertEqual(cjson5.loads('/*é*/["é","\\n"]'), ['é', '\n'])

    def test_block_boundaries_and_overlapping_compaction(self):
        for width in ('a', 'é', '界', '🙂'):
            for length in (0, 1, 30, 31, 32, 33, 63, 64, 65, 127, 128, 129, 65537):
                value = width * length
                graph = {value: ['\n' + value, value + '\n', value + '"\\\0' + value]}
                for escaped in (False, True):
                    text = json.dumps(graph, ensure_ascii=escaped)
                    for source in (text, text.encode()):
                        for strict in (False, True):
                            with self.subTest(width=width, length=length, escaped=escaped,
                                              binary=isinstance(source, bytes), strict=strict):
                                self.assertEqual(cjson5.loads(source, strict_json=strict), graph)
        # Backslashes/quotes in every block must not trigger overlapping rescans.
        value = '\n"\\🙂' * 1000
        text = json.dumps([value, value], ensure_ascii=False)
        self.assertEqual(cjson5.loads(text, strict_json=True), [value, value])
        self.assertEqual(asyncio.run(cjson5.aloads(text, strict_json=True)), [value, value])

    def test_flagged_blocks_report_first_invalid_character_before_hooks(self):
        for width in ('a', 'é', '界', '🙂'):
            for length in (30, 31, 32, 33, 63, 64, 65):
                for bad in ('\0', '\n', '\r', '\ud800', '\udfff', r'\ud800', r'\u12xz'):
                    text = '[1,"' + width * length + bad + '","late\\n"]'
                    events = []
                    with self.subTest(width=width, length=length, bad=ascii(bad)):
                        with self.assertRaises(cjson5.JSON5DecodeError) as caught:
                            cjson5.loads(text, strict_json=True,
                                         parse_int=lambda token: events.append(token))
                        self.assertEqual(caught.exception.pos,
                                         4 + length + (4 if bad == r'\u12xz' else 0))
                        self.assertEqual(events, [])
                        with self.assertRaises(cjson5.JSON5DecodeError) as direct:
                            cjson5.loads(text, strict_json=True)
                        self.assertEqual((direct.exception.doc, direct.exception.pos),
                                         (text, caught.exception.pos))

    def test_json5_continuations_separators_and_reentrant_failure(self):
        for width in ('a', 'é', '界', '🙂'):
            text = '["' + width * 65 + '\\\r\n' + width * 65 + '","x\u2028y\u2029"]'
            with warnings.catch_warnings(record=True) as seen:
                warnings.simplefilter('always')
                self.assertEqual(cjson5.loads(text), [width * 130, 'x\u2028y\u2029'])
            self.assertEqual(len(seen), 1)
            self.assertIn(f'column {text.index(chr(0x2028)) - text.index(chr(10))}', str(seen[0].message))
        text = json.dumps({'x': ['界' * 100 + '\n', '🙂' * 100]})
        sentinel = RuntimeError('hook failure')
        def hook(value):
            self.assertEqual(cjson5.loads(text), json.loads(text))
            raise sentinel
        for _ in range(10):
            with self.assertRaises(RuntimeError) as caught:
                cjson5.loads(text, object_hook=hook)
            self.assertIs(caught.exception, sentinel)
            self.assertEqual(cjson5.loads(text, strict_json=True), json.loads(text))


if __name__ == '__main__':
    unittest.main()
