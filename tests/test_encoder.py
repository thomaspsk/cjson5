"""ENC-01–09, applicable SAFE/ERR and QA-01 acceptance and failure checks."""
import asyncio
import contextvars
import gc
import io
import itertools
import json
import math
import random
import sys
import threading
import unittest
import weakref
from concurrent.futures import ThreadPoolExecutor

import cjson5
from cjson5 import _core


class EncoderTests(unittest.TestCase):
    def test_compact_storage_boundaries_and_mixed_fields(self):
        values = [-2**63, 2**63 - 1, 8388607.125, -8388608.5, -0.0, 1e200]
        for sign in (-1, 1):
            values.extend(sign * (2**23 + delta) for delta in (-1, 0, 1))
        row = {'a' * 32: values, 'b' * 33: 'c' * 32, 'π': 'a\0b', 'd': '😀' * 256}
        for count in (255, 256):
            graph = [row] * count
            for options in ({}, {'ensure_ascii': False, 'quote_keys': False,
                                 'quote_style': 'single', 'trailing_commas': True}):
                with self.subTest(count=count, options=options):
                    expected = cjson5.dumps(graph, default=self.fail, max_size=sys.maxsize, **options)
                    self.assertEqual(expected, cjson5.dumps(graph, **options))

    def test_builtin_ascii_and_integer_boundaries(self):
        values = [0, -2**63, 2**63 - 1]
        for power in range(19):
            for delta in (-1, 0, 1):
                n = 10**power + delta
                values.extend((n, -n))
        fields = ['a' * n + suffix for n in (0, 30, 31, 32, 33)
                  for suffix in ('', '"', "'", '\\', '\0', '\x1f', '\x7f', '\x80', '😀')]
        graph = [values, {key: key for key in fields}]
        for options in ({}, {'ensure_ascii': False, 'quote_style': 'single'},
                        {'quote_keys': False, 'separators': (',\t ', ':\n ')}):
            with self.subTest(options=options):
                expected = cjson5.dumps(graph, default=self.fail, max_size=sys.maxsize, **options)
                self.assertEqual(expected, cjson5.dumps(graph, **options))

    def test_long_ascii_fields_match_general_and_async_rendering(self):
        for length in (31, 32, 33, 255, 65535, 65536, 65537):
            # Escapes straddle the bulk-scan boundary; include all ASCII
            # controls, DEL, both quote styles, and valid/invalid bare keys.
            field = 'a' * length + ''.join(map(chr, range(32))) + '\x7f"\'\\'
            graph = {'valid_' + 'k' * length: field, field: 'x' * length, 'π': '😀\ud800'}
            for options in ({}, {'ensure_ascii': False, 'separators': (',', ':')},
                            {'quote_style': 'single', 'quote_keys': False},
                            {'indent': 1, 'trailing_commas': True}):
                with self.subTest(length=length, options=options):
                    expected = cjson5.dumps(graph, max_size=sys.maxsize, **options)
                    self.assertEqual(expected, cjson5.dumps(graph, **options))
                    self.assertEqual(expected.encode(), cjson5.dumps_bytes(graph, **options))
                    self.assertEqual(expected, asyncio.run(cjson5.adumps(graph, **options)))

    def test_long_ascii_native_output_caps(self):
        value = 'a' * 65535 + '\n' + 'b' * 33
        expected = json.dumps(value)
        def render(cap):
            return _core.try_encode(value, 512, True, True, False, False, None,
                                    ', ', ': ', cap, cjson5.JSON5LimitError)
        self.assertEqual(expected, render(len(expected)))
        for cap in (0, 1, 65535, 65536, len(expected) - 1):
            with self.subTest(cap=cap), self.assertRaises(cjson5.JSON5LimitError):
                render(cap)
        self.assertEqual(expected, render(len(expected)))

    def test_builtin_deep_shared_children_and_cycles(self):
        nodes = [[] for _ in range(40)]
        for parent, child in zip(nodes, nodes[1:]):
            parent.append(child)
        shared = [1, 2]
        nodes[-1].extend([shared, shared])
        for ancestor in (0, 15, 16, 17, 39):
            with self.subTest(ancestor=ancestor):
                nodes[-1].append(nodes[ancestor])
                with self.assertRaisesRegex(ValueError, 'Circular'):
                    cjson5.dumps(nodes[0])
                nodes[-1].pop()
                direct = _core.try_encode(nodes[0], 512, True, True, False, False, None,
                                          ', ', ': ', sys.maxsize, cjson5.JSON5LimitError)
                self.assertEqual(json.dumps(nodes[0]), direct)

    def test_builtin_boundary_validates_separators_and_output_cap(self):
        graph = {'x': ['😀', -2**63, True]}

        def render(cap, item=',', key=':'):
            return _core.try_encode(graph, 512, False, True, False, False, None,
                                    item, key, cap, cjson5.JSON5LimitError)

        expected = json.dumps(graph, ensure_ascii=False, separators=(',', ':'))
        self.assertEqual(expected, render(len(expected)))
        with self.assertRaises(cjson5.JSON5LimitError):
            render(len(expected) - 1)
        for item, key in (('', ':'), (',x', ':'), (',', ''), (',', ':\0')):
            with self.subTest(item=item, key=key), self.assertRaises(ValueError):
                render(sys.maxsize, item, key)

    def test_builtin_graph_matches_cooperative_snapshot(self):
        # Exercise vector growth, shared siblings, sparse dict iteration, tuple
        # children and numeric boundaries. An output cap forces the general
        # snapshot path; this graph must never invoke the default callback.
        shared = (None, True, False, -2**63, 2**63 - 1, -0.0, 5e-324, 1e200)
        row = {'removed': 0, 'π': shared, 'a\0b': '\ud800\u2028😀', 'nested': [(), {}]}
        del row['removed']
        graph = [row, shared, row] * 64
        for options in ({}, {'ensure_ascii': False, 'separators': (',', ':')},
                        {'quote_keys': False, 'quote_style': 'single',
                         'indent': '\t', 'trailing_commas': True}):
            with self.subTest(options=options):
                expected = cjson5.dumps(graph, default=self.fail, max_size=sys.maxsize, **options)
                self.assertEqual(expected, cjson5.dumps(graph, **options))
                self.assertEqual(expected, asyncio.run(cjson5.adumps(graph, **options)))

    def test_builtin_snapshot_miss_and_cleanup(self):
        def attempt(obj, depth=512):
            return _core.try_encode(obj, depth, True, True, False, False, None,
                                    ', ', ': ', sys.maxsize, cjson5.JSON5LimitError)

        prefix = [{'key': [i, True, None]} for i in range(100)]
        self.assertEqual(json.dumps(prefix), attempt(prefix, 3))
        self.assertIsNone(attempt(prefix, 2))
        with self.assertRaises(TypeError):
            attempt(prefix, -1)
        cycle = []
        cycle.append(cycle)
        for tail in (2**63, -2**63 - 1, float('inf'), float('nan'), {1: 'key'}, cycle):
            with self.subTest(tail=tail):
                self.assertIsNone(attempt([prefix, tail]))
                if tail is not cycle:
                    self.assertEqual(cjson5.dumps([prefix, tail], default=self.fail, max_size=sys.maxsize),
                                     cjson5.dumps([prefix, tail]))
        class Unsupported:
            def __repr__(self):
                raise AssertionError('must not invoke user repr')
        obj = Unsupported()
        ref = weakref.ref(obj)
        for _ in range(10):
            with self.assertRaises(TypeError):
                cjson5.dumps([prefix, obj])
        del obj
        gc.collect()
        self.assertIsNone(ref())
        self.assertEqual(json.dumps(prefix), attempt(prefix))

    def roundtrip(self, value, **options):
        text = cjson5.dumps(value, **options)
        self.assertIs(type(text), str)
        return cjson5.loads(text)

    def test_types_defaults_and_base_subclass_semantics(self):
        value = {'none': None, 'bool': [True, False], 'int': 10**100,
                 'float': [1.0, -0.0, 1e200, 5e-324], 'str': 'é😀\0\ud800', 'tuple': (1, 2)}
        actual = self.roundtrip(value)
        self.assertEqual(actual, {**value, 'tuple': [1, 2]})
        self.assertEqual(-1, math.copysign(1, actual['float'][1]))
        self.assertEqual(json.dumps(value), cjson5.dumps(value))

        class Integer(int):
            def __str__(self): raise AssertionError
            def __repr__(self): raise AssertionError
            def __int__(self): raise AssertionError
        class Float(float):
            def __repr__(self): raise AssertionError
            def __float__(self): raise AssertionError
        class String(str):
            def __str__(self): raise AssertionError
        class List(list):
            def __iter__(self): raise AssertionError
        class Dict(dict):
            def items(self): raise AssertionError
        class Tuple(tuple):
            def __iter__(self): raise AssertionError
        self.assertEqual({'x': [42, 1.5, ['a']]}, self.roundtrip(
            Dict({String('x'): List([Integer(42), Float(1.5), Tuple([String('a')])])})))
        for obj in (b'x', bytearray(b'x'), set(), range(3), object()):
            with self.assertRaises(TypeError): cjson5.dumps(obj)

    def test_every_format_combination_and_unicode_identifiers(self):
        value = {'é': ['\0\b\f\n\r\t\\\'"\x1f\ud800x\udfff\u2028\u2029', {}],
                 '𐀀': 1, 'for': 2, '$': 3, 'a\u200c': 4, '0key': 5, 'a-b': 6, '': 7}
        for ascii_, bare, quote, trailing, indent, separators in itertools.product(
                (True, False), (True, False), ('single', 'double'), (True, False),
                (None, 0, -1, 2, '\t', '\r\n'), (None, (',\t', ':'))):
            options = dict(ensure_ascii=ascii_, quote_keys=bare, quote_style=quote,
                           trailing_commas=trailing, indent=indent, separators=separators)
            with self.subTest(options=options):
                self.assertEqual(value, self.roundtrip(value, **options))
                text = cjson5.dumps(value, **options)
                self.assertNotIn('\u2028', text)
                self.assertNotIn('\u2029', text)
                if ascii_: self.assertTrue(text.isascii())
        self.assertEqual('{\\u00e9: 1, "\\ud800\\udc00": 2}',
                         cjson5.dumps({'é': 1, '𐀀': 2}, quote_keys=False))
        self.assertEqual('{𐀀: 2}', cjson5.dumps({'𐀀': 2}, quote_keys=False, ensure_ascii=False))
        self.assertEqual('[\n  1,\n  2,\n]', cjson5.dumps([1, 2], indent=2, trailing_commas=True))

    def test_keys_sorting_skipping_and_collisions(self):
        self.assertEqual({'true': 1, 'false': 2, 'null': 3, '1.5': 4, '4': 5},
                         self.roundtrip({True: 1, False: 2, None: 3, 1.5: 4, 4: 5}))
        self.assertEqual('{"1": "a", "1": "b"}', cjson5.dumps({1: 'a', '1': 'b'}))
        for value in ({1: 2, '1': 3}, {None: 2, 'null': 3}, {float('nan'): 2, 'NaN': 3}):
            with self.assertRaises(ValueError): cjson5.dumps(value, allow_duplicate_keys=False)
        # Distinct Python spellings collide after escaped surrogate pairing.
        for ascii_ in (True, False):
            value = {'\ud800\udc00': 1, '𐀀': 2}
            self.assertEqual({'𐀀': 2}, self.roundtrip(value, ensure_ascii=ascii_))
            with self.assertRaises(ValueError):
                cjson5.dumps(value, ensure_ascii=ascii_, allow_duplicate_keys=False)
        self.assertEqual({'1': 2}, self.roundtrip({(): object(), 1: 2}, skipkeys=True))
        with self.assertRaises(TypeError): cjson5.dumps({(): 2})
        with self.assertRaises(TypeError): cjson5.dumps({1: 2, 'x': 3}, sort_keys=True)
        self.assertEqual('{"2": 1, "10": 2}', cjson5.dumps({10: 2, 2: 1}, sort_keys=True))
        self.assertEqual('{"a": 2, "b": 1}', cjson5.dumps({'b': 1, 'a': 2}, sort_keys=True))

    def test_builtin_float_spellings_match_python_across_binary_exponents(self):
        rng = random.Random(20261218)
        # Both edges of the fixed-decimal range, adjacent values at powers
        # of two, and random mantissas throughout the supported range.
        for exponent in range(-9, 55):
            power = math.ldexp(1.0, exponent)
            values = [math.nextafter(power, 0.0), power, math.nextafter(power, math.inf)]
            values.extend(math.ldexp(1 + rng.random(), exponent) for _ in range(64))
            values += [-x for x in values]
            with self.subTest(exponent=exponent):
                expected = '[' + ', '.join(map(repr, values)) + ']'
                self.assertEqual(expected, cjson5.dumps(values, allow_nan=False))

    def test_builtin_float_rounding_and_text_fallback(self):
        # Includes two halfway cases rounding in opposite directions, a
        # 19-place decimal, and text tokens interleaved with numeric tokens.
        values = [-0.0, 0.0, 'before', 0.1, 1e-5, 2**49 + .25, 2**49 + .75,
                  -0.0039062500000000035, 1e16, 5e-324, 3.0, sys.float_info.max, 'after']
        for graph in (values, {'π' * 65536: values}):
            expected = json.dumps(graph, ensure_ascii=False)
            self.assertEqual(expected, cjson5.dumps(graph, ensure_ascii=False))
            self.assertEqual(expected, cjson5.dumps(graph, ensure_ascii=False, default=self.fail, max_size=sys.maxsize))
            self.assertEqual(expected, asyncio.run(cjson5.adumps(graph, ensure_ascii=False)))

    def test_floats_nonfinite_keys_and_finite_roundtrips(self):
        rng = random.Random(20261214)
        for _ in range(1000):
            value = rng.uniform(-1, 1) * 10.0 ** rng.randrange(-300, 300)
            text = cjson5.dumps(value, allow_nan=False)
            self.assertEqual(value, json.loads(text))
            self.assertEqual(value, cjson5.loads(text))
        for value, token in ((float('inf'), 'Infinity'), (-float('inf'), '-Infinity'), (float('nan'), 'NaN')):
            self.assertEqual(token, cjson5.dumps(value))
            result = cjson5.loads(cjson5.dumps(value))
            self.assertTrue(math.isnan(result) if math.isnan(value) else result == value)
            self.assertEqual({token: 1}, self.roundtrip({value: 1}))
            for obj in (value, {value: 1}):
                with self.assertRaises(ValueError): cjson5.dumps(obj, allow_nan=False)

    def test_cycles_shared_graphs_and_default_chains(self):
        direct = []; direct.append(direct)
        indirect = {}; indirect['x'] = [indirect]
        for obj in (direct, indirect):
            with self.assertRaises(ValueError): cjson5.dumps(obj)
            with self.assertRaises(cjson5.JSON5LimitError):
                cjson5.dumps(obj, check_circular=False, max_depth=20)
        shared = [1, 2]
        self.assertEqual([shared, shared], self.roundtrip([shared, shared]))
        obj = object()
        with self.assertRaises(ValueError): cjson5.dumps(obj, default=lambda x: x)
        with self.assertRaises(RecursionError): cjson5.dumps(obj, default=lambda x: x, check_circular=False)
        with self.assertRaises(RecursionError): cjson5.dumps(obj, default=lambda x: object())
        with self.assertRaises(ValueError): cjson5.dumps(obj, default=lambda x: [obj])
        with self.assertRaises(cjson5.JSON5LimitError):
            cjson5.dumps(obj, default=lambda x: [obj], check_circular=False, max_depth=20)
        self.assertEqual([{'x': 3}], self.roundtrip([obj], default=lambda x: {'x': 3}))
        self.assertEqual('[1]', cjson5.dumps([obj], default=lambda x: 1, max_depth=1))

    def test_size_cap_during_expansion_and_exact_boundaries(self):
        leaf = object()
        shared = [leaf, leaf]
        calls = []
        for graph in ([shared, shared], {'key': leaf}, ['long text', leaf]):
            with self.assertRaises(cjson5.JSON5LimitError) as caught:
                cjson5.dumps(graph, max_size=7, default=lambda obj: calls.append(obj) or 0)
            self.assertEqual(('max_size', 7, 8), (caught.exception.limit_name,
                             caught.exception.limit, caught.exception.observed))
        self.assertEqual([], calls)

        value = {(): leaf, 'é': [shared, shared], '': ('😀', None), 0: {}}
        for quote_keys, ensure_ascii, indent in itertools.product(
                (False, True), (False, True), (None, 2)):
            options = dict(skipkeys=True, quote_keys=quote_keys, ensure_ascii=ensure_ascii,
                           indent=indent, separators=(',', ':'), default=lambda obj: 0)
            text = cjson5.dumps(value, **options)
            self.assertEqual(text, cjson5.dumps(value, max_size=len(text), **options))
            with self.assertRaises(cjson5.JSON5LimitError):
                cjson5.dumps(value, max_size=len(text) - 1, **options)

    def test_limit_and_separator_subclasses_use_base_values(self):
        class Limit(int):
            def __lt__(self, other): raise AssertionError
            def __le__(self, other): raise AssertionError
            def __int__(self): raise AssertionError
        class Separators(tuple):
            def __len__(self): raise AssertionError
            def __iter__(self): raise AssertionError
        self.assertEqual('[1,2]', cjson5.dumps([1, 2], max_size=Limit(5),
                         separators=Separators((',', ':')), max_depth=Limit(1)))
        for obj, options in (([1], dict(max_depth=Limit(0))), (10, dict(max_int_digits=Limit(1)))):
            with self.assertRaises(cjson5.JSON5LimitError):
                cjson5.dumps(obj, **options)

    def test_limits_size_growth_and_deep_explicit_stack(self):
        for value in (None, [1], {'é': '😀'}, [[], [1]]):
            for options in ({}, {'indent': '\t', 'trailing_commas': True}, {'ensure_ascii': False}):
                size = len(cjson5.dumps(value, **options))
                self.assertEqual(value, self.roundtrip(value, max_size=size, **options))
                with self.assertRaises(cjson5.JSON5LimitError) as caught:
                    cjson5.dumps(value, max_size=size-1, **options)
                self.assertEqual('max_size', caught.exception.limit_name)
                self.assertEqual(size, caught.exception.observed)
        with self.assertRaises(cjson5.JSON5LimitError): cjson5.dumps([1], indent=10**100, max_size=20)
        self.assertEqual('[]', cjson5.dumps([], indent=10**100))
        self.assertEqual('1', cjson5.dumps(1, max_depth=0))
        with self.assertRaises(cjson5.JSON5LimitError): cjson5.dumps([], max_depth=0)
        deep = 1
        for _ in range(2500): deep = [deep]
        self.assertEqual('['*2500+'1'+']'*2500, cjson5.dumps(deep, max_depth=2500))
        with self.assertRaises(cjson5.JSON5LimitError): cjson5.dumps(deep, max_depth=2499)
        for value in (999, -999, {999: 1}):
            self.roundtrip(value, max_int_digits=3)
            with self.assertRaises(cjson5.JSON5LimitError) as caught: cjson5.dumps(value, max_int_digits=2)
            self.assertEqual('max_int_digits', caught.exception.limit_name)
        cap = sys.get_int_max_str_digits()
        if cap:
            for value in (10**cap, {10**cap: 1}):
                with self.assertRaises(cjson5.JSON5LimitError) as caught: cjson5.dumps(value)
                self.assertEqual('interpreter_int_digits', caught.exception.limit_name)
            with self.assertRaises(cjson5.JSON5LimitError) as caught:
                cjson5.dumps(10**cap, max_int_digits=cap-1)
            self.assertEqual('max_int_digits', caught.exception.limit_name)
        self.assertEqual(cap, sys.get_int_max_str_digits())

    def test_integer_cap_precedence_boundaries_and_callback_changes(self):
        # SAFE-03 / M4: the strictest cap wins, with project precedence on
        # ties. Cover values, dictionary keys, signs and a disabled interpreter
        # limit; never cache interpreter-global state across callback steps.
        original = sys.get_int_max_str_digits()
        try:
            for interpreter, project, cap, name in (
                    (0, None, None, None), (0, 3, 3, 'max_int_digits'),
                    (0, 640, 640, 'max_int_digits'), (0, 641, 641, 'max_int_digits'),
                    (0, 10**100, 10**100, 'max_int_digits'),
                    (640, None, 640, 'interpreter_int_digits'),
                    (640, 3, 3, 'max_int_digits'), (640, 640, 640, 'max_int_digits'),
                    (640, 641, 640, 'interpreter_int_digits'),
                    (640, 10**100, 640, 'interpreter_int_digits')):
                sys.set_int_max_str_digits(interpreter)
                for digits in (3, 4, 640, 641):
                    for value in (10**(digits-1), -10**(digits-1)):
                        for obj in (value, {value: 0}):
                            with self.subTest(interpreter=interpreter, project=project, digits=digits):
                                if cap is not None and digits > cap:
                                    with self.assertRaises(cjson5.JSON5LimitError) as caught:
                                        cjson5.dumps(obj, max_int_digits=project)
                                    self.assertEqual(name, caught.exception.limit_name)
                                    self.assertEqual(cap + 1, caught.exception.observed)
                                else:
                                    self.assertIsInstance(cjson5.dumps(obj, max_int_digits=project), str)
            for encode in (cjson5.dumps, lambda obj, **kw: asyncio.run(cjson5.adumps(obj, **kw))):
                sys.set_int_max_str_digits(0)
                def restrict(value):
                    sys.set_int_max_str_digits(640)
                    return 1
                with self.assertRaises(cjson5.JSON5LimitError) as caught:
                    encode([object(), 10**640], default=restrict)
                self.assertEqual('interpreter_int_digits', caught.exception.limit_name)
                def relax(value):
                    sys.set_int_max_str_digits(0)
                    return 1
                self.assertTrue(encode([object(), 10**640], default=relax).startswith('[1, 1'))
        finally:
            sys.set_int_max_str_digits(original)

    def test_option_validation_before_callbacks(self):
        invalid = [('skipkeys', 1, TypeError), ('ensure_ascii', None, TypeError),
                   ('check_circular', 0, TypeError), ('allow_nan', 1, TypeError),
                   ('sort_keys', 'yes', TypeError), ('quote_keys', 1, TypeError),
                   ('trailing_commas', 1, TypeError), ('allow_duplicate_keys', 1, TypeError),
                   ('indent', True, TypeError), ('indent', 1.5, TypeError),
                   ('indent', 'x', ValueError), ('separators', [',', ':'], TypeError),
                   ('separators', (',',), TypeError), ('separators', (',', 1), TypeError),
                   ('separators', ('', ':'), ValueError), ('separators', (',x', ':'), ValueError),
                   ('separators', (',', '::'), ValueError), ('quote_style', 1, TypeError),
                   ('quote_style', 'auto', ValueError), ('default', 1, TypeError),
                   ('max_depth', None, TypeError), ('max_depth', -1, ValueError),
                   ('max_size', True, TypeError), ('max_size', -1, ValueError),
                   ('max_int_digits', 0, ValueError), ('max_int_digits', 1.2, TypeError)]
        called = []
        for name, value, error in invalid:
            options = {'default': lambda x: called.append(x)}
            options[name] = value
            with self.subTest(name=name, value=value), self.assertRaises(error):
                cjson5.dumps(object(), **options)
        self.assertEqual([], called)
        with self.assertRaises(TypeError): cjson5.dumps([], unknown=True)

    def test_callback_exception_identity_awaitables_reentrancy_cleanup(self):
        class Marker(Exception): pass
        error = Marker('callback')
        class Value: pass
        obj = Value(); ref = weakref.ref(obj)
        def fail(value): raise error
        for _ in range(50):
            with self.assertRaises(Marker) as caught: cjson5.dumps([obj], default=fail)
            self.assertIs(error, caught.exception)
            error.__traceback__ = None
        async def async_default(value): return 1
        for default in (async_default, lambda value: async_default(value)):
            with self.assertRaises(TypeError): cjson5.dumps(obj, default=default)
        self.assertEqual('[1]', cjson5.dumps([obj], default=lambda x: cjson5.loads(cjson5.dumps(1))))
        del obj, caught
        gc.collect()
        self.assertIsNone(ref())

    def test_concurrent_calls_callback_thread_and_context(self):
        context = contextvars.ContextVar('encoder_test', default=None)
        def task(i):
            context.set(i)
            thread = threading.get_ident()
            def default(obj):
                self.assertEqual(thread, threading.get_ident())
                self.assertEqual(i, context.get())
                return {'i': i}
            return self.roundtrip([object()], default=default)
        with ThreadPoolExecutor(max_workers=4) as executor:
            self.assertEqual([[{'i': i}] for i in range(100)], list(executor.map(task, range(100))))

    def test_native_boundary_rejects_malformed_snapshots(self):
        for nodes in ([], [('a', '', [0], [])], [('a', '', [1], [])],
                      [('s', '', [], []), ('s', '', [], [])], [('o', '', [], ['x'])],
                      [('n', '1//', [], [])], [('n', '"x"', [], [])],
                      [('n', '[]', [], [])], [('n', '1 ', [], [])]):
            with self.assertRaises(ValueError):
                _core.encode(nodes, True, True, False, False, None, ', ', ': ', 100, cjson5.JSON5LimitError)
        with self.assertRaises(TypeError):
            _core.encode([('a', '', [object()], [])], True, True, False, False, None,
                         ', ', ': ', 100, cjson5.JSON5LimitError)

    def test_gil_released_during_native_render(self):
        nodes = [('s', 'x' * 4_000_000, [], [])]
        start, ran = threading.Event(), threading.Event()
        helper = threading.Thread(target=lambda: (start.wait(), ran.set()))
        helper.start()
        interval = sys.getswitchinterval()
        try:
            sys.setswitchinterval(10)
            start.set()
            output = _core.encode(nodes, True, True, False, False, None, ', ', ': ',
                                  sys.maxsize, cjson5.JSON5LimitError)
            self.assertTrue(ran.is_set())
            self.assertEqual(4_000_002, len(output))
        finally:
            sys.setswitchinterval(interval)
            start.set()
            helper.join()

    def test_gil_released_during_default_encode(self):
        # PR #70 review: large default encodes keep the two-stage route, so a
        # helper thread runs while the main thread encodes through dumps().
        value = 'x' * 16_000_000
        start, ran = threading.Event(), threading.Event()
        helper = threading.Thread(target=lambda: (start.wait(), ran.set()))
        helper.start()
        interval = sys.getswitchinterval()
        try:
            sys.setswitchinterval(10)
            start.set()
            output = cjson5.dumps(value)
            self.assertTrue(ran.is_set())
            self.assertEqual(16_000_002, len(output))
        finally:
            sys.setswitchinterval(interval)
            start.set()
            helper.join()

    def test_seeded_strict_json_differential(self):
        rng = random.Random(20261214)
        def tree(depth):
            if not depth: return rng.choice([None, True, False, 0, 1.0, -2, 'é😀\n\0'])
            children = [tree(depth-1) for _ in range(rng.randrange(4))]
            return children if rng.randrange(2) else {str(i): x for i, x in enumerate(children)}
        for _ in range(500):
            value = tree(4)
            for options in ({}, {'indent': 2}, {'separators': (',', ':'), 'ensure_ascii': False}):
                text = cjson5.dumps(value, allow_nan=False, **options)
                self.assertEqual(json.dumps(value, allow_nan=False, **options), text)
                self.assertEqual(value, json.loads(text))
                self.assertEqual(value, cjson5.loads(text))
