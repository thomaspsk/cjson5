"""Native-width text transport, shared spelling, limits and callback ownership."""
from dataclasses import dataclass
from datetime import datetime, timezone
import gc
import json
import sys
import unittest
from unittest.mock import patch
from uuid import UUID

import cjson5


def reference(value, ensure_ascii=False):
    text = json.dumps(value, ensure_ascii=ensure_ascii, allow_nan=False, separators=(',', ':'))
    return ''.join(f'\\u{ord(c):04x}' if 0xd800 <= ord(c) <= 0xdfff or ord(c) in (0x2028, 0x2029)
                   else c for c in text)


class UnicodeEncodingTests(unittest.TestCase):
    common = dict(ensure_ascii=False, allow_nan=False, separators=(',', ':'))

    def test_all_widths_and_growth_boundaries_match_json(self):
        glyphs = ('\x80', 'é', 'ÿ', 'Ā', '\u07ff', '\u0800', '\ud7ff', '\ue000', '\uffff',
                  '\U00010000', '\U0010ffff', '\ud800', '\udfff', '\u2028', '\u2029')
        for glyph in glyphs:
            for length in (0, 1, 6, 7, 14, 15, 16, 31, 32, 33, 63, 64, 65, 255, 256, 257,
                           4095, 4096, 4097, 65535, 65536, 65537):
                value = {glyph + 'clé': ['x' * length + glyph, '', glyph + '"\\\0\n\t' + glyph]}
                expected = reference(value)
                self.assertEqual(expected, cjson5.dumps(value, **self.common), (ord(glyph), length))
                self.assertEqual(expected.encode(), cjson5.dumps_bytes(value, **self.common))

    def test_mixed_widths_early_late_and_escaped_only(self):
        for glyph in ('é', '中文', '😀', '\ud800', '\u2028'):
            for index in (0, 15, 29):
                values = [{'name': 'ascii', 'text': 'x' * 650} for _ in range(30)]
                values[index]['name'] = glyph
                expected = reference(values)
                self.assertEqual(expected, cjson5.dumps(values, **self.common))
                self.assertEqual(expected.encode(), cjson5.dumps_bytes(values, **self.common))
                self.assertEqual(reference(values, True), cjson5.dumps(values, **dict(self.common, ensure_ascii=True)))

    def test_formats_and_character_caps_match_general_renderer(self):
        for glyph in ('é', '中文', '😀'):
            value = {glyph: [glyph + '"\\\0\u2028', 'x' * 5000, '', glyph]}
            for quote in ('single', 'double'):
                for bare in (False, True):
                    for indent in (None, 2):
                        opts = dict(self.common, quote_style=quote, quote_keys=bare, indent=indent,
                                    trailing_commas=True)
                        expected = cjson5.dumps(value, max_size=sys.maxsize, **opts)
                        self.assertEqual(expected, cjson5.dumps(value, **opts))
                        self.assertEqual(expected.encode(), cjson5.dumps_bytes(value, **opts))
                        for cap in (len(expected), len(expected) + 1):
                            self.assertEqual(expected, cjson5.dumps(value, max_size=cap, **opts))
                        with self.assertRaises(cjson5.JSON5LimitError):
                            cjson5.dumps(value, max_size=len(expected) - 1, **opts)

    def test_unicode_subclass_uses_base_data(self):
        class Text(str):
            def __str__(self):
                raise AssertionError('str override must not run')
            def encode(self, *args, **kwargs):
                raise AssertionError('encode override must not run')
        for text in ('café', '中文', '😀'):
            value = {Text(text): [Text(text), Text('x' * 10000 + text)]}
            expected = reference({text: [text, 'x' * 10000 + text]})
            self.assertEqual(expected, cjson5.dumps(value, **self.common))
            self.assertEqual(expected.encode(), cjson5.dumps_bytes(value, **self.common))

    def test_default_callback_mutation_reentry_and_error_cleanup(self):
        class Custom:
            pass
        error = RuntimeError('unicode callback sentinel')
        for glyph in ('é', '中文', '😀'):
            for fail in (False, True):
                root = [{'prefix': glyph * 10000}, Custom(), {'tail': glyph}]
                expected = reference([{'prefix': glyph * 10000}, {'replacement': glyph}, {'tail': glyph}])
                calls = []
                def default(value):
                    calls.append(type(value))
                    root.clear()
                    gc.collect()
                    self.assertEqual(reference({'nested': '😀é中'}), cjson5.dumps({'nested': '😀é中'}, **self.common))
                    if fail:
                        raise error
                    return {'replacement': glyph}
                if fail:
                    with self.assertRaises(RuntimeError) as caught:
                        cjson5.dumps(root, default=default, **self.common)
                    self.assertIs(error, caught.exception)
                else:
                    self.assertEqual(expected, cjson5.dumps(root, default=default, **self.common))
                self.assertEqual([Custom], calls)
                self.assertEqual(reference({'recovered': glyph}), cjson5.dumps({'recovered': glyph}, **self.common))

    def test_native_callbacks_and_dataclass_unicode_fields(self):
        uid = UUID(int=123)
        original = UUID.int
        @dataclass
        class Entity:
            café: str
            title: str
            stamp: datetime
        stamp = datetime(2026, 1, 2, tzinfo=timezone.utc)
        for glyph in ('é', '中文', '😀'):
            root = [Entity(glyph, glyph, stamp), uid, {'tail': glyph}]
            expected = reference([{'café': glyph, 'title': glyph, 'stamp': stamp.isoformat()}, str(uid), {'tail': glyph}])
            calls = []
            def getter(value):
                calls.append(value)
                root.clear()
                gc.collect()
                self.assertEqual(reference({'nested': glyph}), cjson5.dumps({'nested': glyph}, **self.common))
                return original.__get__(value, UUID)
            with patch.object(UUID, 'int', property(getter)):
                self.assertEqual(expected, cjson5.dumps(root, native_types=True, **self.common))
            self.assertEqual([uid], calls)


class UnicodeAsyncEncodingTests(unittest.IsolatedAsyncioTestCase):
    async def test_sync_async_spelling_and_limits_agree(self):
        for glyph in ('é', '中文', '😀', '\ud800', '\u2028'):
            value = [{'clé': glyph + 'x' * 650, 'escaped': glyph + '"\\\n'} for _ in range(100)]
            options = dict(ensure_ascii=False, allow_nan=False, separators=(',', ':'))
            expected = reference(value)
            self.assertEqual(expected, cjson5.dumps(value, **options))
            self.assertEqual(expected, await cjson5.adumps(value, **options))
            self.assertEqual(expected, await cjson5.adumps(value, max_size=len(expected), **options))
            with self.assertRaises(cjson5.JSON5LimitError):
                await cjson5.adumps(value, max_size=len(expected) - 1, **options)
