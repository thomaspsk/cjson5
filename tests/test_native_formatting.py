"""ENC-10/SAFE-01: native formatting, byte order, callbacks and cleanup."""
import asyncio
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timedelta, timezone, tzinfo
import gc
import json
import random
import sys
import unittest
from unittest.mock import patch
from uuid import UUID

import cjson5
from cjson5 import _encoder


class NativeFormattingTests(unittest.TestCase):
    def test_fixed_timezone_cache_is_per_call_and_keeps_format_flags(self):
        def encode(index):
            offset = timedelta(seconds=(index - 16) * 1000)
            zone = timezone(offset, f'zone{index}')
            values = [datetime(2026, 1, 2, 3, 4, 5, 123456, tzinfo=zone, fold=fold)
                      for fold in (0, 1)] * 100
            omit, z = bool(index % 2), bool(index % 3)
            expected = [v.isoformat(timespec='seconds' if omit else 'auto') for v in values]
            if z:
                expected = [v[:-6] + 'Z' if v.endswith('+00:00') else v for v in expected]
            return expected, json.loads(cjson5.dumps(values, native_types=True,
                                                    omit_microseconds=omit, utc_z=z))
        with ThreadPoolExecutor(max_workers=4) as executor:
            for expected, actual in executor.map(encode, range(32)):
                self.assertEqual(expected, actual)

    def test_timestamp_fields_offsets_and_format_flags(self):
        rng = random.Random(20261221)
        zones = [None, timezone.utc, timezone(timedelta(microseconds=-1)),
                 timezone(timedelta(hours=23, minutes=59, seconds=59, microseconds=999999)),
                 timezone(-timedelta(hours=23, minutes=59, seconds=59, microseconds=999999))]
        values = [datetime(1, 1, 1), datetime(9999, 12, 31, 23, 59, 59, 999999),
                  datetime(2000, 2, 29, 0, 0, 0, 1)]
        values += [datetime(rng.randrange(1, 10000), rng.randrange(1, 13), rng.randrange(1, 29),
                            rng.randrange(24), rng.randrange(60), rng.randrange(60),
                            rng.choice([0, 1, 9, 10, 99, 100, 999999]), tzinfo=zones[i % len(zones)])
                   for i in range(300)]
        for omit in (False, True):
            for z in (False, True):
                expected = [v.isoformat(timespec='seconds' if omit else 'auto') for v in values]
                if z:
                    expected = [s[:-6] + 'Z' if s.endswith('+00:00') else s for s in expected]
                options = dict(native_types=True, omit_microseconds=omit, utc_z=z)
                text = json.dumps(expected)
                self.assertEqual(text, cjson5.dumps(values, **options))
                self.assertEqual(text.encode(), cjson5.dumps_bytes(values, **options))
                self.assertEqual(text, cjson5.dumps(values, max_size=sys.maxsize, **options))
                self.assertEqual(text, asyncio.run(cjson5.adumps(values, **options)))

    def test_pickle_state_fields_keep_minimum_width_spelling(self):
        # CPython's public pickle-state constructors accept fields outside
        # ordinary constructor ranges. isoformat uses minimum digit widths.
        values = [date(bytes([255, 255, 1, 255])), date(bytes([0, 0, 1, 0])),
                  datetime(bytes([255, 255, 1, 255, 255, 255, 255, 255, 255, 255])),
                  datetime(bytes([0, 0, 1, 0, 0, 0, 0, 0, 0, 1]))]
        for omit in (False, True):
            expected = [v.isoformat(timespec='seconds' if omit else 'auto')
                        if type(v) is datetime else v.isoformat() for v in values]
            options = dict(native_types=True, omit_microseconds=omit)
            self.assertEqual(json.dumps(expected), cjson5.dumps(values, **options))
            self.assertEqual(json.dumps(expected).encode(), cjson5.dumps_bytes(values, **options))

    def test_uuid_bit_boundaries_and_base_integer_semantics(self):
        rng = random.Random(20261221)
        integers = {0, 1, (1 << 128) - 1}
        for bit in range(128):
            integers.update((1 << bit, (1 << bit) - 1, ((1 << bit) + 1) % (1 << 128)))
        integers.update(rng.getrandbits(128) for _ in range(300))
        values = [UUID(int=n) for n in sorted(integers)]
        expected = json.dumps([str(value) for value in values])
        self.assertEqual(expected, cjson5.dumps(values, native_types=True))
        self.assertEqual(expected.encode(), cjson5.dumps_bytes(values, native_types=True))
        self.assertEqual(expected, asyncio.run(cjson5.adumps(values, native_types=True)))
        class Integer(int):
            def forbidden(self, *args):
                raise AssertionError('integer subclass method')
            __format__ = __index__ = __int__ = __rshift__ = forbidden
        for integer in (True, Integer(0), Integer(1 << 64), Integer((1 << 128) - 1)):
            value = UUID(int=0)
            object.__setattr__(value, 'int', integer)
            # Base conversion bypasses all overrides, just as the old path did.
            number = int.__int__(integer)
            expected = json.dumps(str(UUID(int=number)))
            self.assertEqual(expected, cjson5.dumps(value, native_types=True))
        keys = {values[0]: 1, values[-1]: 2}
        self.assertEqual({str(k): v for k, v in keys.items()},
                         json.loads(cjson5.dumps(keys, non_str_keys=True)))

    def test_invalid_uuid_values_and_recovery(self):
        class IndexOnly:
            def __index__(self):
                raise AssertionError('unsupported UUID integer conversion')
        for integer in (-1, -(1 << 200), 1 << 128, 1 << 4096, 'bad', None, IndexOnly()):
            value = UUID(int=0)
            object.__setattr__(value, 'int', integer)
            error = ValueError if isinstance(integer, int) else TypeError
            for encode in (cjson5.dumps, cjson5.dumps_bytes):
                with self.subTest(integer_type=type(integer), encode=encode.__name__):
                    with self.assertRaises(error):
                        encode(['prefix', value], native_types=True)
                    self.assertEqual(b'[1]' if encode is cjson5.dumps_bytes else '[1]', encode([1]))

    def test_native_tokens_follow_general_formatting_and_limits(self):
        value = {UUID(int=(1 << 128) - 1): datetime(1, 1, 1, 0, 0, 0, 999999,
                 tzinfo=timezone(timedelta(microseconds=-1))), 'safe_name': date(9999, 12, 31)}
        for extra in ({}, {'quote_style': 'single', 'quote_keys': False},
                      {'indent': 2, 'trailing_commas': True}):
            options = dict(native_types=True, non_str_keys=True, **extra)
            expected = cjson5.dumps(value, max_size=sys.maxsize, **options)
            self.assertEqual(expected, cjson5.dumps(value, **options))
            self.assertEqual(expected.encode(), cjson5.dumps_bytes(value, **options))
            self.assertEqual(expected, asyncio.run(cjson5.adumps(value, **options)))
            self.assertEqual(expected, cjson5.dumps(value, max_size=len(expected), **options))
            with self.assertRaises(cjson5.JSON5LimitError):
                cjson5.dumps(value, max_size=len(expected)-1, **options)

    def test_timezone_callbacks_stay_per_value_and_own_parents(self):
        for encode in (cjson5.dumps, cjson5.dumps_bytes):
            graph, calls = [], []
            class Zone(tzinfo):
                def utcoffset(self, value):
                    calls.append(value.fold)
                    graph.clear()
                    gc.collect()
                    self_test.assertEqual('[1]', cjson5.dumps([1]))
                    return timedelta(seconds=1, microseconds=1) if len(calls) == 1 else timedelta(microseconds=-1)
            self_test = self
            value = datetime(2026, 1, 2, 3, 4, 5, 123456, tzinfo=Zone(), fold=1)
            graph.extend([value, value])
            actual = encode(graph, native_types=True, omit_microseconds=True, utc_z=True)
            self.assertEqual(['2026-01-02T03:04:05+00:00:01.000001',
                              '2026-01-02T03:04:05-00:00:00.000001'], json.loads(actual))
            self.assertEqual([1, 1], calls)

    def test_uuid_getter_callbacks_and_exception_identity(self):
        original = UUID.__dict__['int']
        value = UUID(int=123)
        expected = [str(UUID(int=124)), str(UUID(int=125))]
        for encode in (cjson5.dumps, cjson5.dumps_bytes):
            graph, calls = [value, value], []
            def integer(obj):
                calls.append(obj)
                graph.clear()
                gc.collect()
                return original.__get__(obj, UUID) + len(calls)
            with patch.object(UUID, 'int', property(integer)):
                self.assertEqual(expected, json.loads(encode(graph, native_types=True)))
            self.assertEqual([value, value], calls)
            error = LookupError('UUID integer access failed')
            def broken(obj):
                raise error
            with patch.object(UUID, 'int', property(broken)):
                with self.assertRaises(LookupError) as caught:
                    encode(['prefix', value], native_types=True)
                self.assertIs(error, caught.exception)
            self.assertEqual(json.dumps(str(value)), cjson5.dumps(value, native_types=True))

    def test_private_native_attribute_names_are_validated(self):
        valid = _encoder._native_config(True, False, False, False)
        value = datetime(2026, 1, 2, tzinfo=timezone(timedelta(hours=1)))
        for index, name in ((5, '__sizeof__'), (10, 'timestamp'), (10, None)):
            changed = list(valid)
            changed[index] = name
            with patch.object(_encoder, '_native_config', return_value=tuple(changed)):
                with self.assertRaisesRegex(TypeError, 'Invalid internal native types'):
                    cjson5.dumps(value, native_types=True)
