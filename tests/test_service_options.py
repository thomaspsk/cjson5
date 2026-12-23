"""Service-facing policies, hook fast paths and failure cleanup."""
import asyncio
import contextvars
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta, timezone, tzinfo
import io
import json
import math
import threading
import unittest
from unittest.mock import patch
from uuid import UUID

import cjson5


class ServiceOptionsTests(unittest.TestCase):
    def test_unused_default_stays_native(self):
        # Verify the route without a machine-dependent timing assertion.
        with patch('cjson5._encoder._native_value', side_effect=AssertionError):
            for call in (cjson5.dumps, cjson5.dumps_bytes):
                self.assertEqual(call({'a': [1, True]}, default=self.fail),
                                 call({'a': [1, True]}))
        with patch('cjson5._encoder._core.encode', side_effect=AssertionError):
            self.assertEqual('[1]', cjson5.dumps([1], default=self.fail))
            self.assertEqual('[1]', cjson5.dumps([object()], default=lambda x: 1))

    def test_native_types_opt_in_and_formatting(self):
        stamp = datetime(2026, 1, 2, 3, 4, 5, 123456, timezone.utc)
        values = [stamp, stamp.date(), UUID(int=123)]
        with self.assertRaises(TypeError):
            cjson5.dumps(values)
        self.assertEqual('["custom"]', cjson5.dumps([stamp], default=lambda x: 'custom'))
        for omit in (False, True):
            for z in (False, True):
                options = dict(native_types=True, omit_microseconds=omit, utc_z=z)
                expected = stamp.isoformat(timespec='seconds' if omit else 'auto')
                if z:
                    expected = expected[:-6] + 'Z'
                output = cjson5.dumps(values, default=self.fail, **options)
                self.assertEqual([expected, '2026-01-02', str(values[2])], json.loads(output))
                # Force the cooperative/general snapshot; keep one policy contract.
                self.assertEqual(output, cjson5.dumps(values, max_size=1000, **options))
        for zone in (None, timezone(timedelta(hours=5, minutes=30)), timezone(timedelta(seconds=1))):
            value = stamp.replace(tzinfo=zone)
            self.assertEqual(value.isoformat(), json.loads(cjson5.dumps(value, native_types=True, utc_z=True)))
        class Subdate(date):
            pass
        self.assertEqual('"fallback"', cjson5.dumps(Subdate(2026, 1, 2), native_types=True,
                                                   default=lambda value: 'fallback'))

    def test_uuid_integer_bounds_and_base_value(self):
        class Integer(int):
            def __format__(self, spec):
                raise AssertionError('must use base integer')
        for integer in (0, 2**128 - 1, Integer(123)):
            value = UUID(int=integer)
            self.assertEqual(json.dumps(str(value)), cjson5.dumps(value, native_types=True))
        for invalid in (-1, 2**128, 'bad'):
            value = UUID(int=0)
            object.__setattr__(value, 'int', invalid)
            with self.assertRaises((TypeError, ValueError)):
                cjson5.dumps(value, native_types=True)

    def test_native_datetime_custom_offsets_and_failures(self):
        for offset in (None, timedelta(microseconds=-1), timedelta(hours=-23, seconds=-59),
                       timedelta(hours=5, seconds=12, microseconds=345678)):
            class Zone(tzinfo):
                def utcoffset(self, value):
                    return offset
            for year in (1, 9999):
                value = datetime(year, 12, 31, 23, 59, 59, 999999, tzinfo=Zone())
                for omit in (False, True):
                    options = dict(native_types=True, omit_microseconds=omit, utc_z=True)
                    self.assertEqual(cjson5.dumps(value, max_size=1000, **options),
                                     cjson5.dumps(value, **options))
        for offset in ('invalid', timedelta(days=1)):
            class BadZone(tzinfo):
                def utcoffset(self, value):
                    return offset
            value = datetime(2026, 1, 1, tzinfo=BadZone())
            with self.assertRaises((TypeError, ValueError)):
                cjson5.dumps(value, native_types=True)
        error = LookupError('timezone failure')
        class BrokenZone(tzinfo):
            def utcoffset(self, value):
                raise error
        with self.assertRaises(LookupError) as caught:
            cjson5.dumps(datetime(2026, 1, 1, tzinfo=BrokenZone()), native_types=True)
        self.assertIs(error, caught.exception)

    def test_dataclasses_cycles_and_shared_values(self):
        @dataclass
        class Item:
            id: UUID
            children: list = field(default_factory=list)
        value = Item(UUID(int=123))
        output = cjson5.dumps([value, value], native_types=True)
        self.assertEqual([{'id': str(value.id), 'children': []}] * 2, json.loads(output))
        value.children.append(value)
        with self.assertRaisesRegex(ValueError, 'Circular'):
            cjson5.dumps(value, native_types=True)
        with self.assertRaises(cjson5.JSON5LimitError):
            cjson5.dumps(value, native_types=True, check_circular=False, max_depth=8)
        with self.assertRaises(TypeError):
            cjson5.dumps(Item, native_types=True)

    def test_converted_keys_and_numbers(self):
        graph = {1: 'integer', None: 'none', 2.5: [float('inf'), 10**100]}
        expected = json.dumps(graph)
        self.assertEqual(expected, cjson5.dumps(graph, default=self.fail))
        with self.assertRaises(ValueError):
            cjson5.dumps(graph, allow_nan=False, default=self.fail)
        with self.assertRaises(ValueError):
            cjson5.dumps({1: 0, '1': 1}, allow_duplicate_keys=False, native_types=True)
        self.assertEqual('{}', cjson5.dumps({object(): 1}, skipkeys=True, native_types=True))

    def test_default_mutation_reentry_and_error_identity(self):
        sentinel = object()
        child = [sentinel, 2]
        graph = {'a': child, 'b': 3}
        calls = []
        def default(value):
            self.assertIs(value, sentinel)
            calls.append(value)
            child.clear()
            graph.clear()
            return json.loads(cjson5.dumps({'converted': True}))
        self.assertEqual('{"a": [{"converted": true}, 2], "b": 3}',
                         cjson5.dumps(graph, default=default))
        self.assertEqual([sentinel], calls)
        for error in (ValueError('custom'), StopIteration('custom'), MemoryError('custom')):
            def fail(value):
                raise error
            with self.assertRaises(type(error)) as caught:
                cjson5.dumps([1, sentinel, 3], default=fail)
            self.assertIs(error, caught.exception)
        self.assertEqual('[2]', cjson5.dumps([2]))

    def test_bytes_matches_text_and_character_limit(self):
        for graph in ({'π': '😀\ud800\u2028'}, ['x' * 70000, '😀' * 70000], object()):
            for options in ({}, {'ensure_ascii': False}, {'sort_keys': True},
                            {'quote_style': 'single', 'trailing_commas': True}, {'max_size': 1000000}):
                options = dict(options, default=lambda value: 'π')
                self.assertEqual(cjson5.dumps(graph, **options).encode(),
                                 cjson5.dumps_bytes(graph, **options))
        self.assertEqual(b'"\xcf\x80"', cjson5.dumps_bytes('π', ensure_ascii=False, max_size=3))
        with self.assertRaises(cjson5.JSON5LimitError):
            cjson5.dumps_bytes('π', ensure_ascii=False, max_size=2)

    def test_strict_json_accepted(self):
        documents = ['0', '-0', '1.25e+10', 'true', 'null', '[]', '{}',
                     '{"key":[1,-2,0.3,"a\\n\\uD83D\\uDE00\\/b"]}',
                     ' \t\n\r["π","😀","\u2028","\\ud800\\udc00"]']
        for doc in documents:
            for value in (doc, doc.encode('utf-8'), bytearray(doc.encode('utf-8'))):
                with self.subTest(doc=doc, kind=type(value)):
                    self.assertEqual(json.loads(doc), cjson5.loads(value, strict_json=True))
        for encoding in ('utf-8-sig', 'utf-16', 'utf-32'):
            self.assertEqual({'π': 1}, cjson5.loads('{"π":1}'.encode(encoding), strict_json=True))
        # Strict syntax still uses the shared numeric overflow policy.
        self.assertTrue(math.isinf(cjson5.loads('1e9999', strict_json=True)))
        self.assertEqual({'x': 1}, cjson5.load(io.StringIO('{"x":1}'), strict_json=True))

    def test_strict_json_rejected_before_hooks(self):
        invalid = ["{'a':1}", '{a:1}', '{"a":1,}', '[1,]', '//hi\n1', '/*hi*/1',
                   'NaN', '-NaN', '+NaN', 'Infinity', '-Infinity', '+1', '0x10', '-0x1',
                   '.1', '-.1', '1.', '01', '\ufeff1', '\v1', '\f1', '\u00a01',
                   '"\\x41"', '"\\v"', '"\\0"', '"\\q"', '"\\\n"', '"\\\u2028"',
                   '"a\0b"', '"\x01"', '"\t"', '"\n"', 'true false', '', '[,]', '{"a" 1}']
        for doc in invalid:
            values = (doc,) if doc.startswith('\ufeff') else (doc, doc.encode(), bytearray(doc.encode()))
            for value in values:
                with self.subTest(doc=doc, kind=type(value)):
                    with self.assertRaises(cjson5.JSON5DecodeError):
                        cjson5.loads(value, strict_json=True)
                    with self.assertRaises(cjson5.JSON5DecodeError) as caught:
                        cjson5.loads(value, strict_json=True, object_hook=self.fail, parse_int=self.fail,
                                     parse_constant=self.fail)
                    self.assertEqual(doc, caught.exception.doc)
                    self.assertGreaterEqual(caught.exception.pos, 0)
                    self.assertLessEqual(caught.exception.pos, len(doc))
        for option in ('strict_json',):
            for value in (1, None, 'yes'):
                with self.assertRaises(TypeError):
                    cjson5.loads('1', **{option: value})
        for option in ('native_types', 'omit_microseconds', 'utc_z'):
            with self.assertRaises(TypeError):
                cjson5.dumps(1, **{option: 1})


class ServiceAsyncTests(unittest.IsolatedAsyncioTestCase):
    async def test_policy_parity_and_hook_context(self):
        stamp = datetime(2026, 1, 2, 3, 4, 5, 123456, timezone.utc)
        graph = {1: [stamp, UUID(int=123)]}
        options = dict(native_types=True, utc_z=True, omit_microseconds=True)
        self.assertEqual(cjson5.dumps(graph, **options), await cjson5.adumps(graph, **options))
        class Writer:
            text = ''
            async def write(self, text):
                self.text += text
        writer = Writer()
        await cjson5.adump(graph, writer, **options)
        self.assertEqual(cjson5.dumps(graph, **options), writer.text)
        context = contextvars.ContextVar('service_hook', default=0)
        context.set(42)
        thread = threading.get_ident()
        def hook(value):
            self.assertEqual(thread, threading.get_ident())
            self.assertEqual(42, context.get())
            return value
        self.assertEqual({'a': 1}, await cjson5.aloads('{"a":1}', object_hook=hook, strict_json=True))
        class Reader:
            done = False
            async def read(self, size):
                if self.done:
                    return ''
                self.done = True
                return '{"x":1}'
        self.assertEqual({'x': 1}, await cjson5.aload(Reader(), strict_json=True))
        for doc in ('{a:1}', '{"a":1,}', 'NaN', '"\\x41"'):
            with self.assertRaises(cjson5.JSON5DecodeError):
                await cjson5.aloads(doc, strict_json=True, parse_int=self.fail)

    async def test_native_conversion_cancellation_and_concurrency(self):
        @dataclass
        class Item:
            id: UUID
        values = [Item(UUID(int=i)) for i in range(2000)]
        task = asyncio.create_task(cjson5.adumps(values, native_types=True))
        await asyncio.sleep(0)
        task.cancel()
        with self.assertRaises(asyncio.CancelledError):
            await task
        async def roundtrip(i):
            output = await cjson5.adumps(values[i:i+2], native_types=True)
            return await cjson5.aloads(output, strict_json=True)
        results = await asyncio.gather(*(roundtrip(i) for i in range(8)))
        for i, result in enumerate(results):
            self.assertEqual([{'id': str(values[j].id)} for j in (i, i+1)], result)
