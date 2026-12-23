"""Binary error classification and strict Unicode input acceptance."""
import asyncio
import gc
import io
import json
import unittest
from unittest.mock import patch

import cjson5


class Reader:
    def __init__(self, source):
        self.stream = io.BytesIO(source) if isinstance(source, bytes) else io.StringIO(source)

    async def read(self, size):
        return self.stream.read(min(size, 7))


class DecodeCorrectnessTests(unittest.TestCase):
    def test_binary_errors_are_json_errors_with_original_cause_and_coordinates(self):
        prefix = '{"é":"🙂",\r\n"x":"'
        for encoding in ('utf-8', 'utf-8-sig', 'utf-16', 'utf-16-le', 'utf-16-be',
                         'utf-32', 'utf-32-le', 'utf-32-be'):
            invalid = b'\xff' if encoding.startswith('utf-8') else '\ud800'.encode(encoding.replace('-sig', ''), 'surrogatepass')
            if encoding in ('utf-16', 'utf-32'):
                invalid = invalid[2 if encoding == 'utf-16' else 4:]
            source = prefix.encode(encoding) + invalid
            for strict in (False, True):
                for call in (lambda: cjson5.loads(source, strict_json=strict),
                             lambda: cjson5.loads(bytearray(source), strict_json=strict, object_hook=dict),
                             lambda: cjson5.load(io.BytesIO(source), strict_json=strict),
                             lambda: asyncio.run(cjson5.aloads(source, strict_json=strict)),
                             lambda: asyncio.run(cjson5.aload(Reader(source), strict_json=strict))):
                    with self.subTest(encoding=encoding, strict=strict):
                        with self.assertRaises(json.JSONDecodeError) as caught:
                            call()
                        error = caught.exception
                        self.assertIs(type(error), cjson5.JSON5DecodeError)
                        self.assertIsInstance(error.__cause__, UnicodeDecodeError)
                        try:
                            source.decode(json.detect_encoding(source))
                        except UnicodeDecodeError as expected:
                            fields = ('encoding', 'object', 'start', 'end', 'reason')
                            self.assertEqual(tuple(getattr(error.__cause__, x) for x in fields),
                                             tuple(getattr(expected, x) for x in fields))
                        self.assertEqual(error.doc[:error.pos], prefix)
                        self.assertEqual(error.pos, len(prefix))
                        self.assertEqual((error.lineno, error.colno), (2, 6))

    def test_binary_error_after_incremental_chunk_boundary(self):
        sources = [b'{"x":"' + b'a' * 65529 + invalid + b'"}'
                   for invalid in (b'\xff', b'\xe2', b'\xed\xa0\x80')]
        sources += [b'\xef\xbb\xbf' + source for source in sources]
        sources += [('"' + 'a' * 32765).encode('utf-16') + b'\x00\xd8',
                    ('"' + 'a' * 16382).encode('utf-32') + b'\x00\xd8\x00\x00']
        for source in sources:
            with self.assertRaises(cjson5.JSON5DecodeError) as sync:
                cjson5.loads(source)
            with self.assertRaises(cjson5.JSON5DecodeError) as asynchronous:
                asyncio.run(cjson5.aloads(source))
            a, b = sync.exception, asynchronous.exception
            self.assertEqual((a.doc, a.pos, a.lineno, a.colno), (b.doc, b.pos, b.lineno, b.colno))
            self.assertEqual((a.__cause__.start, a.__cause__.end), (b.__cause__.start, b.__cause__.end))

    def test_strict_rejects_surrogates_in_keys_and_values_before_hooks(self):
        values = (r'\ud800', r'\udbff', r'\udc00', r'\udfff',
                  r'\ud800x\udc00', r'\udc00\ud800', r'\ud800\u0041',
                  '\ud800', '\udfff', '\ud800\udc00', r'\ud800' + '\udc00', '\ud800' + r'\udc00')
        for value in values:
            for prefix, suffix in (('"', '"'), ('{"', '":1}'), ('[1,{"x":"', '"}]')):
                source = prefix + value + suffix
                expected_pos = len(prefix)
                for lead in ('', 'é', '🙂', 'x' * 70000):
                    text = '["' + lead + '",' + source + ']'
                    position = len(lead) + 4 + expected_pos
                    events = []
                    def hook(value):
                        events.append(value)
                        return value
                    for call in (lambda: cjson5.loads(text, strict_json=True),
                                 lambda: cjson5.loads(text, strict_json=True, object_hook=hook, parse_int=hook),
                                 lambda: asyncio.run(cjson5.aloads(text, strict_json=True, parse_int=hook)),
                                 lambda: cjson5.load(io.StringIO(text), strict_json=True),
                                 lambda: asyncio.run(cjson5.aload(Reader(text), strict_json=True))):
                        with self.subTest(value=ascii(value), prefix=prefix, lead=len(lead)):
                            with self.assertRaises(cjson5.JSON5DecodeError) as caught:
                                call()
                            self.assertEqual((caught.exception.doc, caught.exception.pos), (text, position))
                            self.assertEqual(events, [])
                    if not lead and not any(0xd800 <= ord(c) <= 0xdfff for c in text):
                        wire = text.encode()
                        for call in (lambda: cjson5.loads(wire, strict_json=True),
                                     lambda: cjson5.loads(bytearray(wire), strict_json=True, parse_int=hook),
                                     lambda: cjson5.load(io.BytesIO(wire), strict_json=True),
                                     lambda: asyncio.run(cjson5.aload(Reader(wire), strict_json=True))):
                            with self.assertRaises(cjson5.JSON5DecodeError) as caught:
                                call()
                            self.assertEqual((caught.exception.doc, caught.exception.pos), (text, position))
                            self.assertEqual(events, [])
                    # Default JSON5 still supports the documented code points.
                    self.assertEqual(cjson5.loads(text), json.loads(text))

    def test_strict_accepts_scalar_boundaries_and_adjacent_escaped_pairs(self):
        expected = ['\ud7ff', '\ue000', '\U00010000', '\U0010ffff', '🙂']
        for text in (json.dumps(expected), json.dumps(expected, ensure_ascii=False)):
            for encoding in ('utf-8', 'utf-16', 'utf-32'):
                source = text.encode(encoding)
                self.assertEqual(cjson5.loads(source, strict_json=True), expected)
                self.assertEqual(asyncio.run(cjson5.aloads(source, strict_json=True)), expected)
        for text in (r'"\ud800\udc00"', r'"\udbff\udfff"'):
            self.assertEqual(cjson5.loads(text, strict_json=True), json.loads(text))
        integers = [2**100, -2**200]
        self.assertEqual(cjson5.loads(json.dumps(integers), strict_json=True), integers)

    def test_callback_and_io_unicode_errors_propagate_unchanged(self):
        marker = UnicodeDecodeError('utf-8', b'\xff', 0, 1, 'callback marker')
        def fail(*args):
            raise marker
        class FailingReader:
            read = staticmethod(fail)
        class AsyncFailingReader:
            async def read(self, size):
                raise marker
        for call in (lambda: cjson5.loads('{"x":1}', parse_int=fail),
                     lambda: cjson5.loads('{"x":1}', object_hook=fail),
                     lambda: asyncio.run(cjson5.aloads('{"x":1}', parse_int=fail)),
                     lambda: cjson5.load(FailingReader()),
                     lambda: asyncio.run(cjson5.aload(AsyncFailingReader()))):
            with self.assertRaises(UnicodeDecodeError) as caught:
                call()
            self.assertIs(caught.exception, marker)
        # Input validation must not constrain deliberate hook replacement values.
        self.assertEqual(cjson5.loads('1', strict_json=True, parse_int=lambda _: '\ud800'), '\ud800')

    def test_invalid_binary_size_limit_precedes_encoding_error(self):
        for call in (lambda: cjson5.loads(b'\xff', max_size=0),
                     lambda: asyncio.run(cjson5.aloads(b'\xff', max_size=0))):
            with self.assertRaises(cjson5.JSON5LimitError):
                call()

    def test_encoding_error_factory_reentry_and_failure_cleanup(self):
        original = cjson5.JSON5DecodeError._from_encoding_error
        calls = (lambda: cjson5.loads(b'"\xff"'),
                 lambda: cjson5.loads(b'"\xff"', parse_int=int),
                 lambda: asyncio.run(cjson5.aloads(b'"\xff"')))
        def reenter(source, error):
            gc.collect()
            self.assertEqual(cjson5.loads('{"nested":[1,2]}'), {'nested': [1, 2]})
            return original(source, error)
        with patch.object(cjson5.JSON5DecodeError, '_from_encoding_error', side_effect=reenter):
            for call in calls:
                with self.assertRaises(cjson5.JSON5DecodeError) as caught:
                    call()
                self.assertIsInstance(caught.exception.__cause__, UnicodeDecodeError)
        marker = MemoryError('error construction marker')
        with patch.object(cjson5.JSON5DecodeError, '_from_encoding_error', side_effect=marker):
            for call in calls:
                with self.assertRaises(MemoryError) as caught:
                    call()
                self.assertIs(caught.exception, marker)
        self.assertEqual(cjson5.loads('[1,2]'), [1, 2])
