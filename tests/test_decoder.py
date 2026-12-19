"""M1 acceptance matrix: SYN-01–08, DEC-01–10, ERR-01/02, SAFE-01–04, QA-01."""
import concurrent.futures
import contextvars
from decimal import Decimal
import gc
import inspect
import json
import math
import pickle
import random
import sys
import threading
import unittest
import warnings
import weakref

import cjson5


class DecoderTests(unittest.TestCase):
    def test_large_compact_objects_preserve_values_and_duplicate_order(self):
        for marker in ('ascii', 'é', 'π', '😀'):
            expected = {'marker': marker}
            expected.update((f'key{i}', [i, marker, {}, []]) for i in range(5000))
            plain_expected = expected.copy()
            plain = json.dumps(expected, ensure_ascii=False)
            # The escaped duplicate replaces the first value without moving it.
            text = plain[:-1] + r',"\u006bey0":{"replacement":true}}'
            expected['key0'] = {'replacement': True}
            for document, reference in ((plain, plain_expected), (text, expected),
                                        (json.dumps(expected), expected)):
                for source in (document, document.encode(), bytearray(document.encode())):
                    for strict in (False, True):
                        with self.subTest(marker=marker, binary=not isinstance(source, str), strict=strict):
                            decoded = cjson5.loads(source, strict_json=strict)
                            self.assertEqual(decoded, reference)
                            self.assertEqual(list(decoded), list(reference))
                            self.assertIsNot(decoded['key1'][2], decoded['key2'][2])
                            self.assertEqual(source, document if isinstance(source, str) else document.encode())

    def test_large_compact_object_failure_cleanup(self):
        prefix = '{' + ','.join(f'"key{i}":[{i},"repeat"]' for i in range(10000))
        invalid = prefix + ',"broken":}'
        with self.assertRaises(cjson5.JSON5DecodeError) as caught:
            cjson5.loads(invalid)
        self.assertEqual(caught.exception.pos, len(invalid) - 1)
        previous = sys.get_int_max_str_digits()
        try:
            sys.set_int_max_str_digits(640)
            # Fail during conversion after a large prefix has been constructed.
            with self.assertRaises(cjson5.JSON5LimitError):
                cjson5.loads(prefix + ',"large":' + '9' * 641 + '}')
        finally:
            sys.set_int_max_str_digits(previous)
        self.assertEqual({'ok': [1, 2]}, cjson5.loads('{ok:[1,2]}'))

    def test_compact_arrays_keep_only_their_required_slots(self):
        # Compare against exact-length lists on this interpreter, without
        # assuming a particular pointer width or CPython list header size.
        lengths = (0, 1, 2, 3, 4, 5, 8, 9, 16, 17, 1000)
        expected = [list(range(n)) for n in lengths]
        text = json.dumps(expected)
        for source in (text, text.encode(), '/*π*/' + text):
            decoded = cjson5.loads(source)
            self.assertEqual(decoded, expected)
            for items in [decoded, *decoded]:
                self.assertEqual(sys.getsizeof(items), sys.getsizeof([None] * len(items)))

    def test_compact_number_boundaries_and_fallback(self):
        rng = random.Random(20261218)
        decimals = ['.0', '-.0', '+0.', '-0.000', '999999999999999.',
                    '.000000000000001', '1234567890123456.', '1.e-320', '1e400']
        for _ in range(500):
            digits = str(rng.randrange(10**14, 10**15))
            point = rng.randrange(16)
            decimals.append(rng.choice(['+', '-', '']) + digits[:point] + '.' + digits[point:])
        integers = ['9' * n for n in (17, 18, 19, 64, 65)]
        integers += ['-' + token for token in integers] + ['-0XFF', '+0x123', '0']
        text = '[' + ','.join(decimals + integers) + ']'
        for prefix in ('', '/*π*/', r'/*\*/'):
            values = cjson5.loads((prefix + text).encode())
            self.assertEqual([float(x).hex() for x in decimals],
                             [x.hex() for x in values[:len(decimals)]])
            self.assertEqual([int(x, 0) for x in integers], values[len(decimals):])
            self.assertTrue(all(type(x) is int for x in values[len(decimals):]))

    def test_compact_key_collisions_nested_containers_and_cleanup(self):
        # Same length and first/last characters deliberately share a cache slot.
        row = "{abc:[1,{},[]],axc:{abc:true},abc:null,'':0,'a\0b':1}"
        for variant in (row, row.replace('abc:null', r'\u0061bc:null'),
                        row.replace('axc', 'aπc')):
            text = '[' + ','.join([variant] * 300) + ']'
            expected = cjson5.loads(text, object_hook=lambda obj: obj)
            result = cjson5.loads(text.encode())
            self.assertEqual(expected, result)
            self.assertEqual(list(expected[0]), list(result[0]))
            self.assertIsNot(result[0], result[1])
        for invalid in ('{abc:[1,{}],axc:}', "{'π': [1, 2, 3}"):
            with self.assertRaises(cjson5.JSON5DecodeError) as direct:
                cjson5.loads(invalid)
            with self.assertRaises(cjson5.JSON5DecodeError) as general:
                cjson5.loads(invalid, object_hook=self.fail)
            self.assertEqual(general.exception.pos, direct.exception.pos)
            self.assertEqual(general.exception.msg, direct.exception.msg)
        self.assertEqual({'abc': []}, cjson5.loads('{abc:[]}'))

    def test_syn_01_02_dec_01_mixed_values(self):
        self.assertEqual(
            {'a': [True, False, None, 'text', 1, .5, {}, []]},
            cjson5.loads("/*lead*/{a:[true,false,null,'text',1,.5,{},[],],}//tail"))
        for text, value in [('true', True), ('false', False), ('null', None),
                            ('"x"', 'x'), ('[]', []), ('{}', {})]:
            with self.subTest(text=text):
                self.assertEqual(value, cjson5.loads(text))

    def test_syn_03_identifier_names_and_categories(self):
        keys = ['$', '_', 'null', 'true', 'class', 'π', '中文', 'a\u0301',
                'a\u203f', 'a\u200c', 'a\u200d', 'Ⅳ', 'a١', '𐐀']
        for key in keys:
            with self.subTest(key=key):
                self.assertEqual({key: 0}, cjson5.loads('{' + key + ':0}'))
        self.assertEqual({'ab': 1, 'π': 2}, cjson5.loads(r'{\u0061\u0062:1,\u03c0:2}'))
        for key in ['1a', 'a-b', '\u0301a', '\u200ca', '\u200da', '℘x', 'a\u00b7',
                    r'\u0030', r'a\u002d', r'\x61', r'\uD800', '😀']:
            with self.subTest(key=key), self.assertRaises(cjson5.JSON5DecodeError):
                cjson5.loads('{' + key + ':0}')

    def test_syn_04_string_escapes_and_literal_controls(self):
        self.assertEqual('\b\f\n\r\t\v\0Aπ', cjson5.loads(r'"\b\f\n\r\t\v\0\x41\u03c0"'))
        self.assertEqual("'\"/\\qz", cjson5.loads(r'''"\'\"\/\\\q\z"'''))
        self.assertEqual('a"b', cjson5.loads("'a\"b'"))
        for cp in range(32):
            if cp in (10, 13):
                continue
            with self.subTest(cp=cp):
                self.assertEqual(chr(cp), cjson5.loads('"' + chr(cp) + '"'))
        for ending in ('\n', '\r', '\r\n', '\u2028', '\u2029'):
            with self.subTest(ending=repr(ending)):
                self.assertEqual('ab', cjson5.loads('"a\\' + ending + 'b"'))
        for text in [r'"\1"', r'"\8"', r'"\9"', r'"\01"', r'"\09"', r'"\x0"',
                     r'"\xGG"', r'"\u0"', r'"\uGGGG"', '"a\nb"', '"a\rb"',
                     '"a\\', "'a", '"\\u{41}"']:
            with self.subTest(text=text), self.assertRaises(cjson5.JSON5DecodeError):
                cjson5.loads(text)

    def test_syn_08_dec_09_surrogates_and_no_normalization(self):
        for text, value in [(r'"\uD83D\uDE00"', '😀'), (r'"\uD800"', '\ud800'),
                            (r'"\uDC00"', '\udc00'), (r'"\uD800x\uDC00"', '\ud800x\udc00'),
                            (r'"\uD800\x61"', '\ud800a')]:
            with self.subTest(text=text):
                self.assertEqual(value, cjson5.loads(text))
        self.assertEqual(2, len(cjson5.loads('{"é":0,"e\\u0301":1}')))

    def test_syn_05_dec_05_06_numbers(self):
        integers = {'0': 0, '-0': 0, '+0': 0, '+12': 12, '-123': -123,
                    '0xFf': 255, '-0XFF': -255, '+0x10': 16, '9' * 100: int('9' * 100)}
        for token, value in integers.items():
            with self.subTest(token=token):
                actual = cjson5.loads(token)
                self.assertIs(type(actual), int)
                self.assertEqual(value, actual)
        floats = {'.5': .5, '-.5': -.5, '+.5': .5, '1.': 1., '1.e2': 100.,
                  '1E+2': 100., '1e-2': .01, '-0.0': -0., '-0e0': -0.,
                  '1e10000': math.inf, '-1e10000': -math.inf, '1e-10000': 0.}
        for token, value in floats.items():
            with self.subTest(token=token):
                actual = cjson5.loads(token)
                self.assertIs(type(actual), float)
                self.assertEqual(value, actual)
                self.assertEqual(math.copysign(1, value), math.copysign(1, actual))
        for token in ('NaN', '-NaN', '+NaN'):
            self.assertTrue(math.isnan(cjson5.loads(token)))
        for token, value in [('Infinity', math.inf), ('+Infinity', math.inf), ('-Infinity', -math.inf)]:
            self.assertEqual(value, cjson5.loads(token))

    def test_dec_04_05_06_default_conversion_matches_hook_path(self):
        for length in (63, 64, 65):
            decimal = '-' + '9' * (length - 1)
            hex_token = '+0X' + 'f' * (length - 3)
            text = (r'{a:{old:1}, b:[], "\u0061":[' + decimal + ',' + hex_token +
                    ', -.0, 1.e-2, +Infinity, {flag:false, other:null}]}')
            with self.subTest(length=length):
                expected = cjson5.loads(text, object_hook=lambda obj: obj)
                actual = cjson5.loads(text.encode())
                self.assertEqual(list(expected.items()), list(actual.items()))
                self.assertIs(type(actual['a'][0]), int)
                self.assertIs(type(actual['a'][1]), int)
                self.assertEqual(-1, math.copysign(1, actual['a'][2]))

    def test_dec_02_03_reject_extensions_and_incomplete_tokens(self):
        texts = ['', '/*only*/', '//only', 'undefined', 'True', 'None', 'nan', 'inf',
                 '0b1', '0o7', '01', '-01', '00.1', '1_000', '1n', '0x', '0xG',
                 '1e', '1e+', '+', '-', '.', '+.', '.e2', '1..0', '1 2', '1+2',
                 '(1)', '`x`', '/x/', 'function(){}', '{1:2}', '[,]', '[1,,]', '{,}',
                 '[1 2]', '{a 1}', '{a:}', '[truefalse]', '[1true]', '[NaNx]',
                 'tr ue', 'tru/*c*/e', '1/*c*/e2', '{a/*c*/b:1}',
                 '/*outer /*inner*/ */ 0', '0/*', '"x"\0', '[]\0', '\0', '1／2']
        for text in texts:
            with self.subTest(text=text), self.assertRaises(cjson5.JSON5DecodeError):
                cjson5.loads(text)

    def test_syn_06_07_comments_and_whitespace(self):
        spaces = '\t\v\f \u00a0\u1680' + ''.join(map(chr, range(0x2000, 0x200b))) + '\u202f\u205f\u3000\ufeff\n\r\u2028\u2029'
        self.assertEqual([1, 2], cjson5.loads(spaces + '[1,/*x*/2,]' + spaces))
        self.assertEqual('/*x*/ //x', cjson5.loads('"/*x*/ //x"'))
        for end in ('', '\n', '\r', '\r\n', '\u2028', '\u2029'):
            self.assertEqual(0, cjson5.loads('0//tail' + end))
        for char in ('\u0085', '\u180e', '\u200b', '\u2060'):
            with self.subTest(char=repr(char)), self.assertRaises(cjson5.JSON5DecodeError):
                cjson5.loads(char + '0')

    def test_dec_08_binary_encodings_bom_detection_and_snapshot(self):
        text = '{"π":["😀",1]}'
        for encoding in ('utf-8', 'utf-8-sig', 'utf-16', 'utf-16-le', 'utf-16-be',
                         'utf-32', 'utf-32-le', 'utf-32-be'):
            for factory in (bytes, bytearray):
                with self.subTest(encoding=encoding, factory=factory):
                    data = factory(text.encode(encoding))
                    self.assertEqual({'π': ['😀', 1]}, cjson5.loads(data))
        for data in (b'\xff', b'"\xc0\x80"', b'\xff\xfe\x00', b'\xff\xfe\x00\xd8',
                     b'\x00\x00\xfe\xff\x00\x11\x00\x00', b'"\xed\xa0\x80"'):
            with self.subTest(data=data), self.assertRaises(UnicodeDecodeError):
                cjson5.loads(data)
        data = bytearray(b'[1,2]')
        def mutate(token):
            data[:] = b'invalid'
            return int(token)
        self.assertEqual([1, 2], cjson5.loads(data, parse_int=mutate))
        self.assertEqual('a\0b', cjson5.loads(b'"a\0b"'))
        with self.assertRaises(cjson5.JSON5DecodeError):
            cjson5.loads(b'[]\0garbage')

    def test_dec_08_plain_bytes_and_repeated_strings(self):
        # Keys and values with the same length and end characters share a slot.
        values = ['abc', 'axc', 'a\0c', 'abc', '', 'x' * 64, 'y' * 65]
        row = "{abc:['" + "','".join(values) + "'],axc:'abc',flag:true}"
        text = '[' + ','.join([row] * 200) + ']'
        expected = [{'abc': values, 'axc': 'abc', 'flag': True}] * 200
        for source in (text, text.encode(), bytearray(text, 'ascii')):
            result = cjson5.loads(source)
            self.assertEqual(expected, result)
            result[0]['abc'].clear()
            self.assertEqual(values, result[1]['abc'])
        # BOM-less UTF-16/32 can consist entirely of bytes below 128.
        for encoding in ('utf-16-le', 'utf-16-be', 'utf-32-le', 'utf-32-be'):
            self.assertEqual(['abc'], cjson5.loads("['abc']".encode(encoding)))
        self.assertEqual(['π', 'abc'], cjson5.loads(br"['\u03c0','abc']"))

    def test_err_01_plain_byte_diagnostics_match_text(self):
        cases = [("// comment\r\n{abc: [1, }", {}, cjson5.JSON5DecodeError),
                 ("[true,\n[false]]", {'max_depth': 1}, cjson5.JSON5LimitError)]
        cap = sys.get_int_max_str_digits()
        if cap:
            cases.append(("[{k:'abc'},\n-" + '9' * (cap + 1) + ']', {}, cjson5.JSON5LimitError))
        for text, options, error_type in cases:
            with self.assertRaises(error_type) as reference:
                cjson5.loads(text, **options)
            data = bytearray(text, 'ascii')
            for source in (bytes(data), data):
                with self.assertRaises(error_type) as caught:
                    cjson5.loads(source, **options)
                self.assertIs(type(caught.exception.doc), str)
                self.assertEqual(vars(reference.exception), vars(caught.exception))
                self.assertEqual(str(reference.exception), str(caught.exception))
            data.clear()
            self.assertEqual(text, caught.exception.doc)
        self.assertEqual([False], cjson5.loads(b'[false]'))

    def test_dec_04_duplicate_policy_and_positions(self):
        text = '{a:1,b:2,"\\u0061":3}'
        self.assertEqual([('a', 3), ('b', 2)], list(cjson5.loads(text).items()))
        self.assertEqual([('a', 1), ('b', 2), ('a', 3)],
                         cjson5.loads(text, object_pairs_hook=lambda x: x))
        calls = []
        for option in ('object_hook', 'object_pairs_hook'):
            with self.assertRaises(cjson5.JSON5DecodeError) as caught:
                cjson5.loads(text, allow_duplicate_keys=False, **{option: calls.append})
            self.assertEqual(text.index('"'), caught.exception.pos)
        self.assertEqual([], calls)
        self.assertEqual({'😀': 2}, cjson5.loads('{"😀":1,"\\uD83D\\uDE00":2}'))
        with self.assertRaises(cjson5.JSON5DecodeError):
            cjson5.loads('{"😀":1,"\\uD83D\\uDE00":2}', allow_duplicate_keys=False)

    def test_dec_07_numeric_tokens_constants_and_uncoerced_results(self):
        tokens = []
        def token(value):
            tokens.append(value)
            return ('token', value)
        result = cjson5.loads('[+12,-0xFF,.5,1.,1e2,+Infinity,-Infinity,-NaN,true,null]',
                             parse_int=token, parse_float=token, parse_constant=token)
        self.assertEqual(['+12', '-0xFF', '.5', '1.', '1e2', 'Infinity', '-Infinity', 'NaN'], tokens)
        self.assertEqual(('token', '.5'), result[2])
        self.assertIs(result[-2], True)
        self.assertIsNone(result[-1])
        self.assertEqual(Decimal('0.1234567890123456789'),
                         cjson5.loads('.1234567890123456789', parse_float=Decimal))
        calls = []
        self.assertEqual(math.inf, cjson5.loads('1e9999', parse_constant=calls.append))
        self.assertEqual([], calls)

    def test_dec_07_hooks_source_order_precedence_and_reentrancy(self):
        calls = []
        def hook(obj):
            calls.append(obj)
            return obj
        self.assertEqual({'a': {}, 'b': {}}, cjson5.loads('{a:{},b:{}}', object_hook=hook))
        self.assertEqual([{}, {}, {'a': {}, 'b': {}}], calls)
        calls.clear()
        self.assertEqual([('a', [('b', 1)])], cjson5.loads('{a:{b:1}}',
                         object_pairs_hook=lambda x: x, object_hook=calls.append))
        self.assertEqual([], calls)
        events = []
        def ordered(obj):
            events.append(obj.get('id', 'root'))
            return obj
        cjson5.loads('[{id:1},{id:2}]', object_hook=ordered)
        self.assertEqual([1, 2], events)
        with self.assertRaises(cjson5.JSON5DecodeError):
            cjson5.loads('[1,invalid]', parse_int=calls.append)
        self.assertEqual([], calls)
        self.assertEqual({'a': 3}, cjson5.loads('{a:2}', parse_int=lambda x: cjson5.loads(x) + 1))
        # Completed child hooks can precede a duplicate rejection in their parent.
        with self.assertRaises(cjson5.JSON5DecodeError):
            cjson5.loads('{a:{},a:{}}', allow_duplicate_keys=False, object_hook=calls.append)
        self.assertEqual([{}, {}], calls)

    def test_dec_07_err_02_callback_exception_identity(self):
        class HookFailure(Exception):
            pass
        error = HookFailure('sentinel')
        def fail(value):
            raise error
        for text, name in [('1', 'parse_int'), ('1.', 'parse_float'), ('NaN', 'parse_constant'),
                           ('{}', 'object_hook'), ('{}', 'object_pairs_hook')]:
            with self.subTest(name=name), self.assertRaises(HookFailure) as caught:
                cjson5.loads(text, **{name: fail})
            self.assertIs(error, caught.exception)

    def test_dec_07_callback_awaitables_rejected_and_coroutines_closed(self):
        async def async_hook(value):
            return value
        class AsyncCallable:
            async def __call__(self, value):
                return value
        for hook in (async_hook, AsyncCallable()):
            with self.assertRaises(TypeError):
                cjson5.loads('{}', object_hook=hook)
        coroutines = []
        def disguised(value):
            result = async_hook(value)
            coroutines.append(result)
            return result
        with self.assertRaises(TypeError):
            cjson5.loads('{}', object_hook=disguised)
        self.assertEqual(inspect.CORO_CLOSED, inspect.getcoroutinestate(coroutines[0]))
        class Awaitable:
            def __await__(self):
                yield
        with self.assertRaises(TypeError):
            cjson5.loads('1', parse_int=lambda _: Awaitable())

    def test_err_01_error_subclass_alias_and_coordinates(self):
        self.assertIs(cjson5.JSONDecodeError, cjson5.JSON5DecodeError)
        self.assertTrue(issubclass(cjson5.JSON5DecodeError, json.JSONDecodeError))
        for prefix, line, col in [('"😀" ', 1, 5), ('0\r\n ', 2, 2), ('0\r ', 2, 2),
                                   ('0\n ', 2, 2), ('0\u2028 ', 2, 2), ('0\u2029 ', 2, 2),
                                   ('\ufeff0 ', 1, 4)]:
            text = prefix + '?'
            with self.subTest(text=text), self.assertRaises(cjson5.JSON5DecodeError) as caught:
                cjson5.loads(text)
            error = caught.exception
            self.assertEqual((text, len(prefix), line, col),
                             (error.doc, error.pos, error.lineno, error.colno))
            self.assertEqual(error.args, pickle.loads(pickle.dumps(error)).args)
        for text in ('[', '{a:', '"abc', '/*x', '[1,', '1e+', '"\\u00', 'tru', 'fals', 'nul', '+Infinit', '-Na'):
            with self.subTest(text=text), self.assertRaises(cjson5.JSON5DecodeError) as caught:
                cjson5.loads(text)
            self.assertEqual(len(text), caught.exception.pos)
        with self.assertRaises(cjson5.JSON5DecodeError) as caught:
            cjson5.loads(b'\xef\xbb\xbf[1,')
        self.assertEqual('[1,', caught.exception.doc)
        self.assertEqual(3, caught.exception.pos)

    def test_dec_10_single_warning_location_filters(self):
        text = '{"a\u2028b":"x\u2029y"}'
        with warnings.catch_warnings(record=True) as caught:
            warnings.simplefilter('always')
            self.assertEqual({'a\u2028b': 'x\u2029y'}, cjson5.loads(text))
        self.assertEqual(1, len(caught))
        warning = caught[0].message
        self.assertIs(type(warning), cjson5.JSON5Warning)
        self.assertEqual((3, 1, 4), (warning.pos, warning.lineno, warning.colno))
        with warnings.catch_warnings():
            warnings.simplefilter('error', cjson5.JSON5Warning)
            with self.assertRaises(cjson5.JSON5Warning):
                cjson5.loads(text)
        with warnings.catch_warnings(record=True) as caught:
            warnings.simplefilter('always')
            cjson5.loads(r'"\u2028\u2029"')
            cjson5.loads('"a\\\u2028b"')
        self.assertEqual([], caught)

    def test_safe_02_depth_size_boundaries(self):
        self.assertEqual(1, cjson5.loads('1', max_depth=0))
        self.assertEqual([[]], cjson5.loads('[[]]', max_depth=2))
        for text, cap, observed, pos in [('[]', 0, 1, 0), ('[[]]', 1, 2, 1)]:
            with self.assertRaises(cjson5.JSON5LimitError) as caught:
                cjson5.loads(text, max_depth=cap)
            error = caught.exception
            self.assertEqual(('max_depth', cap, observed, pos),
                             (error.limit_name, error.limit, error.observed, error.pos))
        # Configurable limits above the default never recurse in native parsing.
        value = cjson5.loads('[' * 2000 + '0' + ']' * 2000, max_depth=2000)
        for _ in range(2000):
            value = value[0]
        self.assertEqual(0, value)
        for data in ('"π"', '"π"'.encode(), bytearray('"π"', 'utf-8')):
            self.assertEqual('π', cjson5.loads(data, max_size=len(data)))
            with self.assertRaises(cjson5.JSON5LimitError) as caught:
                cjson5.loads(data, max_size=len(data) - 1)
            self.assertEqual('max_size', caught.exception.limit_name)
        mutable = bytearray(b'123')
        with self.assertRaises(cjson5.JSON5LimitError) as caught:
            cjson5.loads(mutable, max_size=2)
        # A retained error traceback must not pin an exported mutable buffer.
        mutable.extend(b'4')
        self.assertEqual(bytearray(b'1234'), mutable)
        with self.assertRaises(cjson5.JSON5LimitError):
            cjson5.loads('0 /* padding */', max_size=1)
        self.assertEqual(1, cjson5.loads('1', max_depth=10**100, max_size=10**100))

    def test_safe_03_integer_caps_before_hooks(self):
        self.assertEqual(255, cjson5.loads('0xff', max_int_digits=2))
        self.assertEqual(-12, cjson5.loads('-12', max_int_digits=2))
        calls = []
        for text in ('123', '+123', '-123', '0x001', '-0X001'):
            with self.subTest(text=text), self.assertRaises(cjson5.JSON5LimitError) as caught:
                cjson5.loads(text, max_int_digits=2, parse_int=calls.append)
            self.assertEqual(('max_int_digits', 2, 3),
                             (caught.exception.limit_name, caught.exception.limit, caught.exception.observed))
        cap = sys.get_int_max_str_digits()
        if cap:
            for project in (None, cap + 1):
                with self.assertRaises(cjson5.JSON5LimitError) as caught:
                    cjson5.loads('9' * (cap + 1), max_int_digits=project, parse_int=calls.append)
                self.assertEqual('interpreter_int_digits', caught.exception.limit_name)
            self.assertIsInstance(cjson5.loads('0x' + 'f' * (cap + 1)), int)
        self.assertEqual([], calls)
        self.assertEqual(cap, sys.get_int_max_str_digits())

    def test_safe_03_default_conversion_limit_after_completed_object(self):
        prefix = '[{a:[1,2.5], b:true},'
        cap = sys.get_int_max_str_digits()
        limits = [('max_int_digits', 2, {'max_int_digits': 2})]
        if cap:
            limits.append(('interpreter_int_digits', cap, {}))
        for name, limit, options in limits:
            text = prefix + '-' + '9' * (limit + 1) + ']'
            with self.subTest(name=name), self.assertRaises(cjson5.JSON5LimitError) as caught:
                cjson5.loads(text, **options)
            error = caught.exception
            self.assertEqual((name, limit, limit + 1, len(prefix)),
                             (error.limit_name, error.limit, error.observed, error.pos))
        self.assertEqual([{'a': 1}], cjson5.loads('[{a:1}]'))

    def test_dec_08_input_subclasses_use_base_data(self):
        class Text(str):
            def __str__(self):
                raise AssertionError('overridden str')
            def __len__(self):
                raise AssertionError('overridden len')
        class Binary(bytes):
            def __bytes__(self):
                raise AssertionError('overridden bytes')
            def __len__(self):
                raise AssertionError('overridden len')
        for source in (Text('1'), Binary(b'1')):
            self.assertEqual(1, cjson5.loads(source, max_size=1))

    def test_err_02_argument_validation(self):
        for input_value in (1, None, memoryview(b'0'), ['0']):
            with self.subTest(input=input_value), self.assertRaises(TypeError):
                cjson5.loads(input_value)
        for option in ('object_hook', 'object_pairs_hook', 'parse_int', 'parse_float', 'parse_constant'):
            with self.subTest(option=option), self.assertRaises(TypeError):
                cjson5.loads('0', **{option: 1})
        for option in ('max_depth', 'max_size', 'max_int_digits'):
            for value in (True, 1., '1'):
                with self.subTest(option=option, value=value), self.assertRaises(TypeError):
                    cjson5.loads('0', **{option: value})
            with self.assertRaises(ValueError):
                cjson5.loads('0', **{option: -1})
        with self.assertRaises(TypeError):
            cjson5.loads('0', max_depth=None)
        with self.assertRaises(ValueError):
            cjson5.loads('0', max_int_digits=0)
        for value in (1, None, 'yes'):
            with self.assertRaises(TypeError):
                cjson5.loads('0', allow_duplicate_keys=value)
        with self.assertRaises(TypeError):
            cjson5.loads('0', None)

    def test_safe_01_cleanup_partial_results_and_hook_failures(self):
        class Marker:
            pass
        refs = []
        def hook(value):
            marker = Marker()
            refs.append(weakref.ref(marker))
            if value == 2:
                raise RuntimeError('failed after previous child')
            return marker
        for _ in range(100):
            try:
                cjson5.loads('[1,2]', parse_int=hook)
            except RuntimeError:
                pass
        gc.collect()
        self.assertTrue(all(ref() is None for ref in refs))
        def fail_parent(obj):
            if obj:
                raise RuntimeError('failed during parent object assembly')
            marker = Marker()
            refs.append(weakref.ref(marker))
            return marker
        for _ in range(100):
            try:
                cjson5.loads('{a:{},b:{}}', object_hook=fail_parent)
            except RuntimeError:
                pass
        gc.collect()
        self.assertTrue(all(ref() is None for ref in refs))
        marker = Marker()
        before = sys.getrefcount(marker)
        for _ in range(100):
            result = cjson5.loads('{a:[1,2]}', parse_int=lambda _: marker)
            del result
        gc.collect()
        self.assertEqual(before, sys.getrefcount(marker))
        self.assertEqual([1, 2], cjson5.loads('[1,2]'))

    def test_safe_01_concurrent_calls_hook_thread_and_context(self):
        context = contextvars.ContextVar('test', default=None)
        def task(i):
            context.set(i)
            caller = threading.get_ident()
            def hook(value):
                self.assertEqual(caller, threading.get_ident())
                self.assertEqual(i, context.get())
                return int(value) + i
            return cjson5.loads('[1,{x:2}]', parse_int=hook)
        with concurrent.futures.ThreadPoolExecutor(max_workers=4) as executor:
            self.assertEqual([[1 + i, {'x': 2 + i}] for i in range(100)],
                             list(executor.map(task, range(100))))

    def test_safe_01_gil_released_only_during_native_parse(self):
        from cjson5 import _core
        # A long switch interval prevents facade bytecode from giving the helper
        # thread a turn. Its progress must occur during the detached native phase.
        source = '/*' + 'x' * 16_000_000 + '*/0'
        start, ran = threading.Event(), threading.Event()
        helper = threading.Thread(target=lambda: (start.wait(), ran.set()))
        helper.start()
        interval = sys.getswitchinterval()
        try:
            sys.setswitchinterval(10)
            start.set()
            def policy(kind, token, pos):
                self.assertTrue(ran.is_set())
                return int(token)
            self.assertEqual(0, _core.decode(source, 512, policy,
                             cjson5.JSON5DecodeError, cjson5.JSON5LimitError))
        finally:
            sys.setswitchinterval(interval)
            start.set()
            helper.join()

    def test_safe_01_seeded_binary_unicode_failure_recovery(self):
        rng = random.Random(20261214)
        for _ in range(3000):
            data = bytes(rng.randrange(256) for _ in range(rng.randrange(64)))
            text = ''.join(chr(rng.randrange(0x110000)) for _ in range(rng.randrange(32)))
            for source in (data, text):
                try:
                    cjson5.loads(source)
                except (cjson5.JSON5DecodeError, UnicodeDecodeError):
                    pass
        self.assertEqual({'a': 1}, cjson5.loads('{a:1}'))

    def test_qa_01_strict_json_differential(self):
        rng = random.Random(20261214)
        scalars = [None, True, False, 0, -1, 2**100, .125, -0., 'π😀\0\n', '\ud800']
        def value(depth):
            if not depth or rng.randrange(3) == 0:
                return rng.choice(scalars)
            children = [value(depth - 1) for _ in range(rng.randrange(5))]
            return children if rng.randrange(2) else {str(i): child for i, child in enumerate(children)}
        for _ in range(500):
            text = json.dumps(value(4))
            self.assertEqual(json.loads(text), cjson5.loads(text))
        for text in ['[true,null,"😀",-1.25e2]', '{"a":[1,2]}']:
            for n in range(len(text)):
                with self.subTest(text=text, n=n), self.assertRaises(cjson5.JSON5DecodeError):
                    cjson5.loads(text[:n])
