"""Unicode representation, diagnostic and default-entry regression coverage."""
import json
import unittest
from unittest.mock import patch
import warnings

import cjson5


class UnicodeCallTests(unittest.TestCase):
    def test_unicode_representations_and_escape_compaction(self):
        values = ['café', '測試', 'π😀', '\ud800', '\udfff', '\ud800\udfff', '\0π😀\n"']
        for value in values:
            graph = {value: [value, 10, 1.25]}
            for ascii in (False, True):
                text = json.dumps(graph, ensure_ascii=ascii)
                expected = json.loads(text)
                decoded_value = next(iter(expected.values()))[0]
                for strict in (False, True):
                    with self.subTest(value=repr(value), ascii=ascii, strict=strict):
                        if strict and any(0xd800 <= ord(c) <= 0xdfff for c in decoded_value):
                            with self.assertRaises(cjson5.JSON5DecodeError):
                                cjson5.loads(text, strict_json=True)
                            if not any(0xd800 <= ord(c) <= 0xdfff for c in text):
                                with self.assertRaises(cjson5.JSON5DecodeError):
                                    cjson5.loads(text.encode(), strict_json=True)
                            continue
                        self.assertEqual(cjson5.loads(text, strict_json=strict), expected)
                        if not any(0xd800 <= ord(c) <= 0xdfff for c in text):
                            self.assertEqual(cjson5.loads(text.encode(), strict_json=strict), expected)
        self.assertEqual(cjson5.loads('"\\uD800\\uDFFF"'), '\U000103ff')
        self.assertEqual(cjson5.loads('"\\uD800\udfff"'), '\ud800\udfff')
        self.assertEqual(cjson5.loads('"\ud800\\uDFFF"'), '\ud800\udfff')
        self.assertEqual(cjson5.loads('{π:1, café:2, \\u540d字:3, 𐐀:4}'),
                         {'π': 1, 'café': 2, '名字': 3, '𐐀': 4})

    def test_mixed_width_retries_and_value_cache_collisions(self):
        values = ['prefix' * 100, '測試', 'π😀', r'literal \uD83D', '\ud800']
        values += ['unique-測試-' + str(i) for i in range(200)]
        values += ['repeated-π😀'] * 200
        for items in (values, list(reversed(values))):
            for ascii in (False, True):
                text = json.dumps(items, ensure_ascii=ascii)
                self.assertEqual(cjson5.loads(text), json.loads(text))
        # A representation hint inside an escaped literal cannot change grammar.
        text = json.dumps([r'\uD83D', '測試', 'π😀'])
        self.assertEqual(cjson5.loads(text), json.loads(text))

    def test_character_positions_match_general_decoder(self):
        for prefix in ('café', '測試', 'π😀', '\ud800'):
            for tail in ('"\\π"', '"\\u12π4"', 'NaN', '[1,]', '"bad\nline"', '/*'):
                text = '["' + prefix + '",\n ' + tail + ']'
                sources = [text]
                if not any(0xd800 <= ord(c) <= 0xdfff for c in text):
                    sources.append(text.encode())
                for source in sources:
                    for strict in (False, True):
                        with self.subTest(text=repr(text), binary=type(source), strict=strict):
                            def outcome(**options):
                                try:
                                    with warnings.catch_warnings():
                                        warnings.simplefilter('ignore')
                                        return repr(cjson5.loads(source, strict_json=strict, **options))
                                except cjson5.JSON5DecodeError as error:
                                    return (error.doc, error.pos, error.lineno, error.colno)
                            self.assertEqual(outcome(), outcome(parse_int=int))
            text = '["' + prefix + '", [[0]]]'
            with self.assertRaises(cjson5.JSON5LimitError) as cm:
                cjson5.loads(text, max_depth=2)
            self.assertEqual(cm.exception.pos, text.index('[[0]]') + 1)

    def test_utf8_errors_match_python_before_syntax_or_depth_errors(self):
        invalid = [b'\x80', b'\xc0\xaf', b'\xe0\x80\x80', b'\xed\xa0\x80',
                   b'\xf4\x90\x80\x80', b'\xf5\x80\x80\x80', b'\xc2', b'\xe2\x82',
                   b'\xf0\x9f\x98', b'\xc2x', b'\xe2x\x80']
        for bad in invalid:
            for source in (bad, b'not valid syntax ' + bad, b'[' * 513 + bad):
                with self.subTest(source=source[:30]):
                    try:
                        source.decode(json.detect_encoding(source), 'strict')
                    except UnicodeDecodeError as expected:
                        with self.assertRaises(cjson5.JSON5DecodeError) as cm:
                            cjson5.loads(source)
                        actual = cm.exception.__cause__
                        self.assertEqual((actual.encoding, actual.object, actual.start, actual.end, actual.reason),
                                         (expected.encoding, expected.object, expected.start, expected.end, expected.reason))

    def test_binary_encoding_detection(self):
        text = '{"測試":"π😀"}'
        for encoding in ('utf-8', 'utf-8-sig', 'utf-16', 'utf-16-le', 'utf-16-be',
                         'utf-32', 'utf-32-le', 'utf-32-be'):
            with self.subTest(encoding=encoding):
                self.assertEqual(cjson5.loads(text.encode(encoding)), {'測試': 'π😀'})
        for source in (b'\xff\xfe\x00', b'\x00\x00\xfe\xff\x00', b'\xef\xbb\xbf\xff'):
            with self.assertRaises(cjson5.JSON5DecodeError):
                cjson5.loads(source)

    def test_lazy_policy_and_unicode_warning_coordinates(self):
        original = cjson5._decode_policy
        with patch.object(cjson5, '_decode_policy', wraps=original) as factory:
            self.assertEqual(cjson5.loads('{"測試":"π😀","n":1.25}'.encode()), {'測試': 'π😀', 'n': 1.25})
            factory.assert_not_called()
            value = cjson5.loads('["π😀", NaN, Infinity]'.encode())
            self.assertEqual(value[0], 'π😀')
            self.assertEqual(factory.call_count, 1)
            self.assertIsInstance(factory.call_args.args[0], str)
        for source in ('["π😀", "x\u2028y\u2029"]', '["π😀", "x\u2028y\u2029"]'.encode()):
            events = []
            def factory(text):
                def policy(kind, payload, pos):
                    events.append((kind, text, pos))
                    return None
                return policy
            with patch.object(cjson5, '_decode_policy', factory):
                self.assertEqual(cjson5.loads(source), ['π😀', 'x\u2028y\u2029'])
                self.assertEqual(events, [('warning', '["π😀", "x\u2028y\u2029"]', 9)])
                events.clear()
                cjson5.loads(source, strict_json=True)
                self.assertEqual(events, [])

    def test_private_fast_entries_validate_arguments_and_recover(self):
        for args in ((), (None,), (1, 2, 3, 4, 5), ('[]', None, ValueError, ValueError, True)):
            with self.assertRaises(TypeError):
                cjson5._core.decode_default(*args)
        for args in ((), ([], None, False), ([], ValueError, 1)):
            with self.assertRaises(TypeError):
                cjson5._core.encode_default(*args)
        self.assertEqual(cjson5.loads(cjson5.dumps({'ok': True})), {'ok': True})


if __name__ == '__main__':
    unittest.main()
