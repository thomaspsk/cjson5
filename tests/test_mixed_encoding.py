"""Continuation, shallow snapshots and callback safety in mixed native graphs."""
import gc
import json
import unittest
from datetime import datetime, timezone, tzinfo, timedelta
from unittest.mock import patch
from uuid import UUID

import cjson5
from cjson5 import _encoder


class MixedEncodingTests(unittest.TestCase):
    options = dict(native_types=True, non_str_keys=True, ensure_ascii=False,
                   allow_nan=False, separators=(',', ':'))

    def test_native_positions_use_one_traversal_and_one_lazy_policy(self):
        stamp = datetime(2026, 1, 2, tzinfo=timezone.utc)
        for position in (0, 99):
            for encode in (cjson5.dumps, cjson5.dumps_bytes):
                for extra in ({}, {'indent': 2}, {'quote_style': 'single'}):
                    rows = [{'id': str(UUID(int=123)), 'text': 'é😀' * 30} for _ in range(100)]
                    rows[position]['id'] = UUID(int=123)
                    value = {'rows': rows, 'stamp': stamp}
                    expected = {'rows': [dict(row, id=str(row['id'])) for row in rows],
                                'stamp': stamp.isoformat()}
                    with patch.object(cjson5._core, 'try_encode', wraps=cjson5._core.try_encode) as traversal, \
                         patch.object(_encoder, '_fast_setup', wraps=_encoder._fast_setup) as setup:
                        result = encode(value, **self.options, **extra)
                    self.assertEqual(1, traversal.call_count)
                    self.assertEqual(1, setup.call_count)
                    self.assertEqual(expected, cjson5.loads(result))

    def test_setup_gc_owns_pending_slots_before_python_allocations(self):
        original = _encoder._fast_setup
        value = [{'prefix': 'done'}, UUID(int=1), {'future': [1, 2]}]
        def setup(arguments):
            value.clear()
            gc.collect()
            return original(arguments)
        with patch.object(_encoder, '_fast_setup', setup):
            self.assertEqual([{'prefix': 'done'}, str(UUID(int=1)), {'future': [1, 2]}],
                             json.loads(cjson5.dumps(value, **self.options)))

    def test_uuid_callback_protects_active_parents_but_future_children_stay_live(self):
        uid = UUID(int=9)
        for encode in (cjson5.dumps, cjson5.dumps_bytes):
            future = ['before']
            row = {'id': uid, 'remaining': 'kept'}
            root = [{'prefix': 'kept'}, row, future]
            calls = []
            original = UUID.int
            def getter(value):
                calls.append(value)
                row.clear()
                root.clear()
                future[:] = ['after']
                gc.collect()
                self.assertEqual('[1]', cjson5.dumps([1]))
                return original.__get__(value, UUID)
            with patch.object(UUID, 'int', property(getter)):
                output = encode(root, **self.options)
            self.assertEqual([{'prefix': 'kept'}, {'id': str(uid), 'remaining': 'kept'}, ['after']],
                             json.loads(output))
            self.assertEqual([uid], calls)

    def test_sparse_dict_cursor_is_preserved_when_snapshotting(self):
        for position in (0, 40, 79):
            root = {f'deleted{i}': i for i in range(200)}
            root.update({str(i): i for i in range(80)})
            for i in range(200):
                del root[f'deleted{i}']
            expected = dict(root)
            marker = object()
            root[str(position)] = marker
            def default(value):
                self.assertIs(marker, value)
                root.clear()
                gc.collect()
                return position
            self.assertEqual(expected, json.loads(cjson5.dumps(root, default=default, **self.options)))

    def test_all_keys_are_checked_before_native_child_callbacks(self):
        uid = UUID(int=123)
        with patch.object(UUID, 'int', property(lambda value: self.fail('child callback before bad key'))):
            with self.assertRaisesRegex(TypeError, 'key'):
                cjson5.dumps({'native': uid, object(): 'invalid'}, **self.options)

    def test_native_key_callbacks_snapshot_before_converting_any_children(self):
        calls = []
        root = {}
        class Zone(tzinfo):
            def utcoffset(self, value):
                calls.append('key')
                root.clear()
                gc.collect()
                return timedelta(hours=1)
        key = datetime(2026, 1, 2, tzinfo=Zone())
        # Hashing also calls utcoffset, so install the graph and reset the log.
        root[key] = object()
        root['tail'] = [1, 2]
        calls.clear()
        def default(value):
            calls.append('value')
            return 'converted'
        self.assertEqual({'2026-01-02T00:00:00+01:00': 'converted', 'tail': [1, 2]},
                         json.loads(cjson5.dumps(root, default=default, **self.options)))
        self.assertEqual(['key', 'value'], calls)

    def test_callback_error_identity_cleanup_and_recovery(self):
        error = RuntimeError('sentinel')
        original = UUID.int
        root = [{'prefix': i} for i in range(30)] + [UUID(int=4), {'tail': [1]}]
        def fail(value):
            root.clear()
            gc.collect()
            raise error
        with patch.object(UUID, 'int', property(fail)):
            with self.assertRaises(RuntimeError) as caught:
                cjson5.dumps(root, **self.options)
            self.assertIs(error, caught.exception)
        self.assertEqual('["00000000-0000-0000-0000-000000000004"]',
                         cjson5.dumps([UUID(int=4)], **self.options))
        self.assertIs(UUID.int, original)

    def test_callback_free_native_then_callback_protects_new_ancestors(self):
        uid = UUID(int=2)
        stamp = datetime(2026, 1, 2, tzinfo=timezone.utc)
        later = {'items': [stamp, uid, {'tail': 'kept'}]}
        root = [uid, later]
        calls = []
        original = UUID.int
        def getter(value):
            calls.append(value)
            if len(calls) == 2:
                root.clear()
                later.clear()
                gc.collect()
            return original.__get__(value, UUID)
        expected = [str(uid), {'items': [stamp.isoformat(), str(uid), {'tail': 'kept'}]}]
        with patch.object(UUID, 'int', property(getter)):
            self.assertEqual(expected, json.loads(cjson5.dumps(root, **self.options)))
        self.assertEqual([uid, uid], calls)

    def test_cycles_depth_and_replacements_remain_bounded_after_native(self):
        uid = UUID(int=1)
        cyclic = [uid]
        cyclic.append(cyclic)
        with self.assertRaises(ValueError):
            cjson5.dumps(cyclic, **self.options)
        with self.assertRaises(cjson5.JSON5LimitError):
            cjson5.dumps(cyclic, check_circular=False, **self.options)
        marker = object()
        with self.assertRaises(ValueError):
            cjson5.dumps([uid, marker], default=lambda value: value, **self.options)
        with self.assertRaises(RecursionError):
            cjson5.dumps([uid, marker], default=lambda value: object(), check_circular=False, **self.options)
        for depth in (16, 17, 40):
            root = [uid]
            for _ in range(depth):
                root = [root]
            cjson5.dumps([root, root], **self.options)
            with self.assertRaises(cjson5.JSON5LimitError):
                cjson5.dumps(root, max_depth=depth, **self.options)

    def test_number_policies_continue_without_replaying_default(self):
        calls = []
        marker = object()
        def default(value):
            calls.append(value)
            return 'replacement'
        graph = [UUID(int=123), marker, 2 ** 100, float('inf')]
        with self.assertRaises(ValueError):
            cjson5.dumps(graph, default=default, **self.options)
        self.assertEqual([marker], calls)
        self.assertEqual([str(UUID(int=123)), 'replacement', 2 ** 100, float('inf')],
                         cjson5.loads(cjson5.dumps(graph, default=default,
                             **dict(self.options, allow_nan=True))))

    def test_lazy_native_configuration_is_validated_before_field_access(self):
        for result in (None, (None, None), (lambda *args: None, (object,) * 11)):
            with patch.object(_encoder, '_fast_setup', return_value=result):
                with self.assertRaises(TypeError):
                    cjson5.dumps([UUID(int=1)], **self.options)

    def test_uuid_attribute_dispatch_is_rechecked_after_callbacks(self):
        uid = UUID(int=8)
        marker = object()
        later = {'id': uid, 'tail': 'kept'}
        root = [uid, marker, later]
        expected = [str(uid), 'replacement', {'id': str(uid), 'tail': 'kept'}]
        calls = []
        patches = []
        def getter(value, name):
            if name == 'int':
                calls.append(value)
                root.clear()
                later.clear()
                gc.collect()
            return object.__getattribute__(value, name)
        def default(value):
            self.assertIs(value, marker)
            change = patch.object(UUID, '__getattribute__', getter)
            change.start()
            patches.append(change)
            return 'replacement'
        try:
            self.assertEqual(expected, json.loads(cjson5.dumps(root, default=default, **self.options)))
        finally:
            for change in reversed(patches):
                change.stop()
        self.assertEqual([uid], calls)

    def test_owned_values_are_not_finalized_while_later_frames_are_borrowed(self):
        calls = []
        later = {'values': [1, 2, 3]}
        root = []
        class Marker:
            def __del__(self):
                calls.append('finalize')
                later.clear()
                root.clear()
                gc.collect()
        root[:] = [UUID(int=1), Marker(), later]
        def default(value):
            calls.append('default')
            root.clear()
            return 'replacement'
        output = cjson5.dumps(root, default=default, **self.options)
        self.assertEqual([str(UUID(int=1)), 'replacement', {'values': [1, 2, 3]}], json.loads(output))
        self.assertEqual(['default', 'finalize'], calls)

    def test_plain_skipped_key_configuration_retains_its_existing_fast_path(self):
        value = [{'key': ['plain', 1, None]}] * 20
        for encode in (cjson5.dumps, cjson5.dumps_bytes):
            with patch.object(cjson5._core, 'encode', side_effect=AssertionError('general renderer')):
                self.assertEqual(value, json.loads(encode(value, skipkeys=True, **self.options)))
