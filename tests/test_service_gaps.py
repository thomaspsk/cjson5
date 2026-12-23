"""Original service findings that needed a second implementation pass."""
import asyncio
from dataclasses import dataclass, field, InitVar
from datetime import date, datetime, timezone, tzinfo, timedelta
import inspect
from functools import partial
import json
from typing import ClassVar
import unittest
from unittest.mock import patch
from uuid import UUID

import cjson5


class RemainingServiceTests(unittest.TestCase):
    def test_unused_native_options_keep_callback_free_traversal(self):
        options = dict(ensure_ascii=False, allow_nan=False, separators=(',', ':'))
        shared = {'long': 'π😀' * 40, 'values': [None, True, -0.0, 123]}
        value = [shared, shared, {'short': 'text'}]
        for encode in (cjson5.dumps, cjson5.dumps_bytes):
            expected = encode(value, **options)
            for flags in ({'native_types': True}, {'non_str_keys': True},
                          {'native_types': True, 'non_str_keys': True}):
                # The conversion configuration is unnecessary for a graph
                # whose values and keys are all exact builtins.
                with patch('cjson5._encoder._native_config', side_effect=AssertionError('conversion')):
                    self.assertEqual(expected, encode(value, default=self.fail, **options, **flags))

    def test_late_native_fallback_preserves_callbacks_and_parent_snapshots(self):
        sentinel = object()
        uid = UUID(int=123)
        for encode in (cjson5.dumps, cjson5.dumps_bytes):
            value = [{'prefix': 'π😀' * 40}] * 20 + [sentinel, {uid: uid}]
            calls = []
            def default(obj):
                self.assertIs(obj, sentinel)
                calls.append(obj)
                value.clear()
                return 'replacement'
            output = encode(value, native_types=True, non_str_keys=True, default=default)
            expected = [{'prefix': 'π😀' * 40}] * 20 + ['replacement', {str(uid): str(uid)}]
            self.assertEqual(expected, json.loads(output))
            self.assertEqual([sentinel], calls)

    def test_configured_calls_bypass_python_snapshot(self):
        options=dict(ensure_ascii=False,allow_nan=False,separators=(',',':'))
        for encode in (cjson5.dumps,cjson5.dumps_bytes):
            with patch('cjson5._encoder._snapshot', side_effect=AssertionError('Python snapshot')):
                expected=encode({'ok':True,'id':123},**options)
                self.assertEqual(expected,encode({'ok':True,'id':123},default=self.fail,**options))
                self.assertEqual(encode([object()],default=lambda x:1,**options),
                                 b'[1]' if encode is cjson5.dumps_bytes else '[1]')
                with self.assertRaises(ValueError):
                    encode([float('nan')],**options)
        for name, value in [('non_str_keys',1),('native_types',1),('ensure_ascii',0),
                            ('allow_nan',1),('check_circular',1),('max_depth',True)]:
            with self.assertRaises(TypeError):
                cjson5.dumps({},**dict(options,**{name:value}))
        async def default(value):
            return 1
        with self.assertRaises(TypeError):
            cjson5.dumps({},default=default,**options)

    def test_coroutine_markers_and_wrapped_defaults_stay_rejected(self):
        async def async_default(value): return 1
        def sync_default(value): return 1
        sync_default.arbitrary_attribute = True
        for default in (async_default, partial(async_default)):
            with self.assertRaises(TypeError):
                cjson5.dumps({}, default=default, ensure_ascii=False, separators=(',', ':'))
        if hasattr(inspect, 'markcoroutinefunction'):
            inspect.markcoroutinefunction(sync_default)
            with self.assertRaises(TypeError):
                cjson5.dumps({}, default=sync_default, ensure_ascii=False, separators=(',', ':'))

    def test_dataclasses_use_native_field_traversal(self):
        @dataclass(slots=True)
        class Parent:
            id: UUID
            ignored: ClassVar[int]=3
            init_only: InitVar[int]=0
        @dataclass(slots=True)
        class Item(Parent):
            values: list=field(default_factory=list)
        row=Item(UUID(int=123),values=[1,2])
        with patch('cjson5._encoder._native_value',side_effect=AssertionError('Python conversion')):
            actual=cjson5.dumps([row,row],native_types=True)
        self.assertEqual([{'id':str(row.id),'values':[1,2]}]*2,json.loads(actual))
        with self.assertRaises(TypeError):
            cjson5.dumps(Item,native_types=True)
        row.values.append(row)
        with self.assertRaisesRegex(ValueError,'Circular'):
            cjson5.dumps(row,native_types=True)
        with self.assertRaises(cjson5.JSON5LimitError):
            cjson5.dumps(row,native_types=True,check_circular=False,max_depth=8)

    def test_dataclass_descriptors_reentry_mutation_and_error_cleanup(self):
        @dataclass
        class Item:
            first: int
            second: int
        calls=[]
        def first(value):
            calls.append(1)
            # Nested calls and GC may run while partial native state is owned.
            self.assertEqual('[1]',cjson5.dumps([1]))
            return 7
        Item.first=property(first)
        item=object.__new__(Item)
        item.second=8
        self.assertEqual('{"first": 7, "second": 8}',cjson5.dumps(item,native_types=True))
        self.assertEqual([1],calls)
        error=LookupError('descriptor failed')
        def broken(value):
            raise error
        Item.first=property(broken)
        with self.assertRaises(LookupError) as caught:
            cjson5.dumps([item],native_types=True)
        self.assertIs(error,caught.exception)
        self.assertEqual('[1]',cjson5.dumps([1]))

    def test_dataclass_field_definitions_snapshot_once_per_call(self):
        @dataclass
        class Row:
            a: int
        first, second = Row(1), Row(2)
        second.b = 3
        sentinel = object()
        def replace(value):
            Row.__dataclass_fields__['a'].name = 'b'
            return 0
        graph = [first, sentinel, second]
        for encode in (cjson5.dumps, lambda obj, **kw: asyncio.run(cjson5.adumps(obj, **kw))):
            Row.__dataclass_fields__['a'].name = 'a'
            output = encode(graph, native_types=True, default=replace)
            self.assertEqual([{'a': 1}, 0, {'a': 2}], json.loads(output))
            self.assertEqual({'b': 3}, json.loads(encode(second, native_types=True)))

    def test_extended_keys_are_opt_in_and_share_formatting(self):
        stamp=datetime(2026,1,2,3,4,5,123456,timezone.utc)
        uid=UUID(int=123)
        graph={uid:1,date(2026,1,2):2,stamp:3,None:4,5:6}
        with self.assertRaises(TypeError):
            cjson5.dumps(graph,native_types=True)
        options=dict(non_str_keys=True,utc_z=True,omit_microseconds=True)
        expected={str(uid):1,'2026-01-02':2,'2026-01-02T03:04:05Z':3,'null':4,'5':6}
        for extra in ({},{'max_size':1000},{'skipkeys':True},{'allow_duplicate_keys':False}):
            actual=cjson5.dumps(graph,**options,**extra)
            self.assertEqual(expected,json.loads(actual))
        self.assertEqual('{}',cjson5.dumps({object():1},skipkeys=True,non_str_keys=True))
        with self.assertRaises(TypeError):
            cjson5.dumps({uid:uid},non_str_keys=True)
        self.assertEqual({str(uid):str(uid)},json.loads(cjson5.dumps({uid:uid},non_str_keys=True,native_types=True)))
        with self.assertRaisesRegex(ValueError,'Duplicate'):
            cjson5.dumps({uid:1,str(uid):2},non_str_keys=True,allow_duplicate_keys=False)

    def test_native_key_callback_snapshots_parent_before_mutation(self):
        graph={}
        calls=[]
        class Zone(tzinfo):
            def utcoffset(self,value):
                calls.append(1)
                graph.clear()
                return timedelta(0)
        stamp=datetime(2026,1,2,tzinfo=Zone())
        graph[stamp]=1  # hashing calls tzinfo too
        calls.clear()
        graph['sibling']=2
        self.assertEqual({'2026-01-02T00:00:00+00:00':1,'sibling':2},
                         json.loads(cjson5.dumps(graph,non_str_keys=True)))
        self.assertEqual([1],calls)

    def test_ascii_escapes_narrow_storage_and_unicode_retry(self):
        docs=['{"\\u0061":"\\u0000\\n\\t\\\"\\\\"}',
              '{"a":"\\uD83D\\uDE00"}', '{"a":"\\ud800\\udc00"}',
              '["\\u007f", "\\u0080", "\\u2028"]']
        for doc in docs:
            for value in (doc,doc.encode(),bytearray(doc.encode())):
                self.assertEqual(json.loads(doc),cjson5.loads(value,strict_json=True))
        for doc in ('{\\u0061:"\\x41\\0\\v"}', '{\\u03c0:"\\x80"}'):
            self.assertEqual(cjson5.loads(doc,parse_int=int),cjson5.loads(doc.encode()))
        for doc in ('["\\uD83D\\uDE00",]', '["\\u0080",bad]', '"\\u00G0"',
                    '["\\n",]', '["\\x41"]'):
            for value in (doc,doc.encode()):
                with self.assertRaises(cjson5.JSON5DecodeError) as direct:
                    cjson5.loads(value,strict_json=True)
                with self.assertRaises(cjson5.JSON5DecodeError) as general:
                    cjson5.loads(value,strict_json=True,parse_int=int)
                self.assertEqual((general.exception.doc,general.exception.pos),
                                 (direct.exception.doc,direct.exception.pos))


class RemainingServiceAsyncTests(unittest.IsolatedAsyncioTestCase):
    async def test_extended_keys_parity_and_cooperative_dataclasses(self):
        @dataclass
        class Item:
            stamp: datetime
        stamp=datetime(2026,1,2,3,4,5,123456,timezone.utc)
        graph={UUID(int=123):[Item(stamp)]}
        options=dict(non_str_keys=True,native_types=True,utc_z=True,omit_microseconds=True)
        self.assertEqual(cjson5.dumps(graph,**options),await cjson5.adumps(graph,**options))
        self.assertEqual(inspect.signature(cjson5.dumps),inspect.signature(cjson5.adumps))
        self.assertEqual(inspect.signature(cjson5.dumps),inspect.signature(cjson5.dumps_bytes))
        class Writer:
            text=''
            async def write(self,text): self.text+=text
        writer=Writer()
        await cjson5.adump(graph,writer,**options)
        self.assertEqual(cjson5.dumps(graph,**options),writer.text)
