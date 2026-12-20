"""ASY-01–08: parity, loop-thread policies, cancellation and bounded progress."""
import asyncio
import contextvars
import gc
import inspect
import threading
import unittest
import warnings
import weakref
from unittest.mock import patch

import cjson5
from cjson5 import _async as impl, _core


class Reader:
    def __init__(self, parts):
        self.parts = iter(parts)
        self.calls = 0
        self.closed = False

    async def read(self, size):
        self.calls += 1
        if size != 65536:
            raise AssertionError(size)
        return next(self.parts)


class Writer:
    def __init__(self, short=False):
        self.parts, self.events = [], []
        self.short = short
        self.closed = False

    async def write(self, text):
        self.events.append('write')
        await asyncio.sleep(0)
        count = min(7, len(text)) if self.short else len(text)
        self.parts.append(text[:count])
        return count if self.short else None

    async def drain(self):
        self.events.append('drain')
        await asyncio.sleep(0)


class AsyncTests(unittest.IsolatedAsyncioTestCase):
    async def test_sync_utf8_render_matches_async_unicode_and_character_caps(self):
        boundaries = ''.join(map(chr, (0, 0x7f, 0x80, 0x7ff, 0x800, 0xd7ff,
                                       0xd800, 0xdfff, 0xe000, 0xffff, 0x10000, 0x10ffff)))
        for copies in (3, 6000):
            value = {boundaries: [boundaries * copies, '', True, None, -12, .125]}
            for ascii_only in (False, True):
                for pretty in (None, 2):
                    options = dict(ensure_ascii=ascii_only, indent=pretty)
                    expected = await cjson5.adumps(value, **options)
                    actual = cjson5.dumps(value, **options)
                    self.assertEqual(expected, actual)
                    self.assertEqual(actual, cjson5.dumps(value, max_size=len(actual), **options))
                    with self.assertRaises(cjson5.JSON5LimitError):
                        cjson5.dumps(value, max_size=len(actual) - 1, **options)

    async def test_decoded_spans_across_transfer_boundaries(self):
        # Escapes shorten both keys and values. Keep original positions for
        # duplicate diagnostics, even after several 64 Ki transfers.
        prefix = 'x' * 65535
        key = prefix + 'π'
        payload = prefix + '\0' + '😀' * 65537
        text = ("{'" + prefix + r"\u03c0': ['" + prefix + r"\x00" +
                '😀' * 65537 + r"', {a: +0xFF}], " + key + ': {}}')
        expected = [(key, [payload, [('a', '+0xFF')]]), (key, [])]
        options = dict(object_pairs_hook=list, parse_int=str)
        self.assertEqual(expected, cjson5.loads(text, **options))
        self.assertEqual(expected, await cjson5.aloads(text.encode(), **options))
        for decode in (cjson5.loads, cjson5.aloads):
            with self.assertRaises(cjson5.JSON5DecodeError) as caught:
                result = decode(text, allow_duplicate_keys=False)
                if inspect.isawaitable(result):
                    await result
            self.assertEqual(text.rindex(key), caught.exception.pos)
            self.assertEqual(text, caught.exception.doc)

    async def test_size_checks_before_callbacks_and_stream_writes(self):
        class Count(int):
            def __lt__(self, other): raise AssertionError
            def __le__(self, other): raise AssertionError
        callbacks = []
        shared = [object(), object()]
        writer = Writer()
        with self.assertRaises(cjson5.JSON5LimitError):
            await cjson5.adump([shared, shared], writer, max_size=Count(7),
                               default=lambda obj: callbacks.append(obj) or 0)
        self.assertEqual([], callbacks)
        self.assertEqual([], writer.events)
        for chunk in (b'1', '1'):
            reader = Reader([chunk, chunk])
            with self.assertRaises(cjson5.JSON5LimitError) as caught:
                await cjson5.aload(reader, max_size=Count(1), parse_int=callbacks.append)
            self.assertEqual(2, caught.exception.observed)
        self.assertEqual([], callbacks)
        self.assertEqual('[1]', await cjson5.adumps([1], max_size=Count(3)))
        async def write(text):
            return Count(0)
        writer.write = write
        with self.assertRaises(OSError):
            await cjson5.adump(1, writer)
        self.assertEqual([], writer.events)

    async def test_coroutines_lazy_validation_and_sync_import(self):
        for name in ('aloads', 'aload', 'adumps', 'adump'):
            self.assertTrue(inspect.iscoroutinefunction(getattr(cjson5, name)))
        calls = []
        coro = cjson5.adumps(object(), default=lambda x: calls.append(x))
        self.assertEqual(calls, [])
        coro.close()
        with self.assertRaises(TypeError):
            await cjson5.aloads('1', unknown=True)
        with self.assertRaises(TypeError):
            await cjson5.adumps([], ensure_ascii=1)
        # The ordinary module import must not obtain a loop or create threads.
        import subprocess, sys
        subprocess.run([sys.executable, '-c',
                        'import threading, asyncio; '
                        'asyncio.get_event_loop = lambda: (_ for _ in ()).throw(AssertionError()); '
                        'import cjson5; assert cjson5.loads("1") == 1; '
                        'assert len(threading.enumerate()) == 1'], check=True)

    async def test_decode_values_errors_limits_and_warning_parity(self):
        for s in ["{a:[+1,-0xF,.2,1.,1e2,true,null,'🙂'],a:2,}",
                  "'\\ud800'", "'\\ud83d\\ude42'", '[]', '{}', '-0.0']:
            self.assertEqual(await cjson5.aloads(s), cjson5.loads(s))
        for enc in ('utf-8-sig', 'utf-16', 'utf-16-le', 'utf-16-be', 'utf-32', 'utf-32-le', 'utf-32-be'):
            text = '{a:"' + '🙂' * 18000 + '"}'
            binary = text.encode(enc)
            self.assertEqual(await cjson5.aloads(bytearray(binary)), cjson5.loads(binary))
        for s, options in [('/* only */', {}), ('[1,,]', {}), ('{"🙂":1, a:}', {}),
                           ('{a:1,a:2}', {'allow_duplicate_keys': False}),
                           ('[[1]]', {'max_depth': 1}), (' 1 ', {'max_size': 2}),
                           ('123', {'max_int_digits': 2}), ('0xFFF', {'max_int_digits': 2}),
                           (b' ' * 65536 + b'"\xff"', {}), (b'\xff\xfe\x00', {})]:
            with self.subTest(s=repr(s)[:80], options=options):
                try:
                    cjson5.loads(s, **options)
                except Exception as expected:
                    with self.assertRaises(type(expected)) as actual:
                        await cjson5.aloads(s, **options)
                    for name in ('pos', 'lineno', 'colno', 'limit_name', 'start', 'end', 'object'):
                        if hasattr(expected, name):
                            self.assertEqual(getattr(actual.exception, name), getattr(expected, name))
        with warnings.catch_warnings(record=True) as caught:
            warnings.simplefilter('always')
            self.assertEqual(await cjson5.aloads("['a\u2028b','\u2029']"), ['a\u2028b', '\u2029'])
        self.assertEqual(len(caught), 1)
        self.assertEqual(caught[0].message.pos, 3)
        with warnings.catch_warnings():
            warnings.simplefilter('error', cjson5.JSON5Warning)
            with self.assertRaises(cjson5.JSON5Warning):
                await cjson5.aloads("'\u2028'")

    async def test_hooks_context_order_reentrancy_and_identity(self):
        marker = contextvars.ContextVar('marker', default=None)
        marker.set('task')
        thread = threading.get_ident()
        calls = []
        def record(value):
            self.assertEqual(threading.get_ident(), thread)
            self.assertEqual(marker.get(), 'task')
            calls.append(value)
            self.assertEqual(cjson5.loads('1'), 1)
            return value
        result = await cjson5.aloads('{a:[+1,{b:2}],c:3}', parse_int=record,
                                    object_pairs_hook=record,
                                    object_hook=lambda _: self.fail('precedence'))
        self.assertEqual(calls[:2], ['+1', '2'])
        self.assertEqual(result[0][0], 'a')
        self.assertEqual(calls[-2], '3')
        self.assertEqual(await cjson5.aloads('[NaN,+Infinity,-Infinity]', parse_constant=record),
                         ['NaN', 'Infinity', '-Infinity'])
        failure = RuntimeError('callback failure')
        def fail(_):
            raise failure
        for run in (lambda: cjson5.aloads('[1]', parse_int=fail),
                    lambda: cjson5.adumps(object(), default=fail)):
            with self.assertRaises(RuntimeError) as caught:
                await run()
            self.assertIs(caught.exception, failure)
        stopped = StopIteration('callback stopped')
        def stop(_): raise stopped
        for run in (lambda: cjson5.loads('{}', object_hook=stop),
                    lambda: cjson5.dumps(object(), default=stop)):
            with self.assertRaises(StopIteration) as caught:
                run()
            self.assertIs(caught.exception, stopped)
        for run in (cjson5.aloads('{}', object_hook=stop),
                    cjson5.adumps(object(), default=stop)):
            with self.assertRaises(RuntimeError) as caught:
                await run
            self.assertIs(caught.exception.__cause__, stopped)
        async def async_hook(_):
            return 1
        for hook in (async_hook, lambda _: async_hook(None)):
            with self.assertRaises(TypeError):
                await cjson5.aloads('1', parse_int=hook)
            with self.assertRaises(TypeError):
                await cjson5.adumps(object(), default=hook)
        def default(_):
            record('default')
            return {'ok': 1}
        self.assertEqual(cjson5.loads(await cjson5.adumps(object(), default=default)), {'ok': 1})

    async def test_encoder_parity_and_failures(self):
        graph = {'a': ['🙂\ud800\u2028', None, True, -0.0, 1.25], 'class': (1, 2)}
        for quote_style in ('single', 'double'):
            for indent in (None, 0, 2, '\t'):
                for ascii in (True, False):
                    options = dict(indent=indent, quote_style=quote_style, ensure_ascii=ascii,
                                   quote_keys=False, trailing_commas=True)
                    self.assertEqual(await cjson5.adumps(graph, **options), cjson5.dumps(graph, **options))
        cycle = []; cycle.append(cycle)
        for obj, options in [(cycle, {}), (cycle, {'check_circular': False, 'max_depth': 5}),
                             (object(), {}), ({1:1, '1':2}, {'allow_duplicate_keys': False}),
                             (float('inf'), {'allow_nan': False}), ('large', {'max_size': 2}),
                             (1000, {'max_int_digits': 3}), (object(), {'default': lambda x: x})]:
            try:
                cjson5.dumps(obj, **options)
            except Exception as expected:
                with self.assertRaises(type(expected)):
                    await cjson5.adumps(obj, **options)

    async def test_stream_protocols_short_writes_limits_and_ownership(self):
        binary = '{a:"🙂"}'.encode('utf-32')
        reader = Reader([binary[i:i+1] for i in range(len(binary))] + [b''])
        self.assertEqual(await cjson5.aload(reader), {'a': '🙂'})
        self.assertFalse(reader.closed)
        writer = Writer(short=True)
        await cjson5.adump({'a': 'x' * 66000}, writer)
        self.assertEqual(''.join(writer.parts), cjson5.dumps({'a': 'x' * 66000}))
        self.assertEqual(writer.events, ['write', 'drain'] * len(writer.parts))
        self.assertFalse(writer.closed)
        for reader in (Reader(['1', b'']), Reader([bytearray(b'1')])):
            with self.assertRaises(TypeError):
                await cjson5.aload(reader)
        reader = Reader([' ' * 10, '1', ''])
        with self.assertRaises(cjson5.JSON5LimitError):
            await cjson5.aload(reader, max_size=2)
        self.assertEqual(reader.calls, 1)
        class Sync:
            def read(self, size):
                raise AssertionError('called sync read')
            def write(self, text):
                raise AssertionError('called sync write')
        with self.assertRaises(TypeError):
            await cjson5.aload(Sync())
        with self.assertRaises(TypeError):
            await cjson5.adump(1, Sync())
        writer = Writer(); writer.drain = lambda: self.fail('called sync drain')
        with self.assertRaises(TypeError):
            await cjson5.adump(1, writer)
        self.assertEqual(writer.parts, [])
        for result, error in [(0,OSError), (-1,OSError), (999,OSError), (True,TypeError), ('1',TypeError)]:
            writer = Writer()
            async def write(text):
                return result
            writer.write = write
            with self.assertRaises(error):
                await cjson5.adump(1, writer)
        failure = OSError('stream failure')
        async def fail(*_):
            raise failure
        reader = Reader([]); reader.read = fail
        writer = Writer(); writer.write = fail
        for run in (cjson5.aload(reader), cjson5.adump(1, writer)):
            with self.assertRaises(OSError) as caught:
                await run
            self.assertIs(caught.exception, failure)

    async def test_cancel_reads_writes_drain_and_no_further_io(self):
        for phase in ('read', 'write', 'drain'):
            started = asyncio.Event()
            calls = []
            async def block(*args):
                calls.append(phase)
                started.set()
                await asyncio.Event().wait()
            reader, writer = Reader(['1','']), Writer()
            setattr(reader if phase == 'read' else writer, phase, block)
            task = asyncio.create_task(cjson5.aload(reader) if phase == 'read' else cjson5.adump('x' * 70000, writer))
            await started.wait()
            task.cancel()
            with self.assertRaises(asyncio.CancelledError):
                await task
            snapshot = (calls[:], writer.events[:])
            await asyncio.sleep(0)
            self.assertEqual(snapshot, (calls, writer.events))
            self.assertFalse(reader.closed or writer.closed)

    async def test_cancel_hooks_and_snapshot_cleanup(self):
        calls = []
        def cancel(value):
            calls.append(value)
            asyncio.current_task().cancel()
            return value
        for run in (lambda: cjson5.aloads('[1,2,3]', parse_int=cancel),
                    lambda: cjson5.aloads('[{},{}]', object_hook=cancel),
                    lambda: cjson5.adumps([object(),object()], default=cancel)):
            calls.clear()
            with self.assertRaises(asyncio.CancelledError):
                await asyncio.create_task(run())
            self.assertEqual(len(calls), 1)
        class Value: pass
        value = Value(); ref = weakref.ref(value)
        started = asyncio.Event()
        original = impl._Budget.tick
        async def cancel_at_batch(budget, units=1, **kwargs):
            await original(budget, units, **kwargs)
            if budget.work == 0:
                started.set()
                await asyncio.Event().wait()
        with patch.object(impl._Budget, 'tick', cancel_at_batch):
            task = asyncio.create_task(cjson5.adumps([value] * 10000, default=lambda _: 1))
            await started.wait(); task.cancel()
            with self.assertRaises(asyncio.CancelledError): await task
        del task, value
        gc.collect()
        self.assertIsNone(ref())

    async def test_native_worker_survives_cancel_and_discards_failure(self):
        # Hold a real executor operation past task cancellation. Its argument
        # keeps the native capsule alive, and its eventual error is retrieved.
        entered, release, exited = threading.Event(), threading.Event(), threading.Event()
        original = _core.job
        calls, errors = [], []
        loop = asyncio.get_running_loop()
        old = loop.get_exception_handler()
        loop.set_exception_handler(lambda loop, info: errors.append(info))
        def held(operation, *args):
            if operation == 'parse':
                entered.set()
                release.wait(10)
                try:
                    return original(operation, *args)
                finally:
                    exited.set()
            return original(operation, *args)
        try:
            with patch.object(_core, 'job', held):
                task = asyncio.create_task(cjson5.aloads('[1]', parse_int=lambda x: calls.append(x)))
                while not entered.is_set(): await asyncio.sleep(0)
                task.cancel()
                with self.assertRaises(asyncio.CancelledError): await task
                release.set()
                while not exited.is_set(): await asyncio.sleep(0)
                await asyncio.sleep(0); await asyncio.sleep(0)
            self.assertEqual(calls, [])
            self.assertEqual(errors, [])
        finally:
            release.set()
            loop.set_exception_handler(old)

    async def test_cancel_materialization_input_and_native_render(self):
        # Cancel exactly at a cooperative batch in source copying/conversion.
        for phase in ('source', 'conversion'):
            calls = []
            original = impl._Budget.tick
            reached = asyncio.Event()
            armed = phase == 'source'
            original_worker = impl._worker
            async def worker(*args):
                nonlocal armed
                result = await original_worker(*args)
                armed = True
                return result
            async def tick(budget, units=1, **kwargs):
                await original(budget, units, **kwargs)
                if armed and budget.work == 0:
                    reached.set()
                    await asyncio.Event().wait()
            with patch.object(impl, '_worker', worker), patch.object(impl._Budget, 'tick', tick):
                text = '/*' + 'x' * 100000 + '*/[1]' if phase == 'source' else '[' + ','.join(['1'] * 10000) + ']'
                task = asyncio.create_task(cjson5.aloads(text, parse_int=lambda x: calls.append(x)))
                await reached.wait()
                task.cancel()
                with self.assertRaises(asyncio.CancelledError): await task
                count = len(calls)
                await asyncio.sleep(0)
                self.assertEqual(len(calls), count)
        # Signal actual native parse/render workers, then wait for safe unwind.
        for phase in ('parse', 'render'):
            original_job = _core.job
            entered, exited = threading.Event(), threading.Event()
            def observed(operation, *args):
                if operation != phase: return original_job(operation, *args)
                entered.set()
                try: return original_job(operation, *args)
                finally: exited.set()
            job = _core.job('new')
            if phase == 'parse':
                text = '/*' + 'x' * (200 * 65536) + '*/0'
                for at in range(0, len(text), 65536):
                    _core.job('source', job, text[at:at+65536])
                args = (512,)
            else:
                _core.job('node_add', job, 's')
                for _ in range(200): _core.job('text_add', job, 0, -1, '\u2603' * 65536)
                args = (True, True, False, False, None, ', ', ': ', 100000000)
            with patch.object(_core, 'job', observed):
                task = asyncio.create_task(impl._worker(job, phase, *args))
                while not entered.is_set(): await asyncio.sleep(0)
                task.cancel()
                with self.assertRaises(asyncio.CancelledError): await task
                while not exited.is_set(): await asyncio.sleep(0)
            with self.assertRaisesRegex(RuntimeError, 'cancelled'):
                _core.job('summary', job)

    async def test_native_job_gil_release_and_access_isolation(self):
        import sys
        for operation in ('parse', 'render'):
            job = _core.job('new')
            if operation == 'parse':
                source = '/*' + 'x' * 16000000 + '*/1'
                for at in range(0, len(source), 65536):
                    _core.job('source', job, source[at:at+65536])
                args = (512,)
            else:
                _core.job('node_add', job, 's')
                for _ in range(256): _core.job('text_add', job, 0, -1, 'x' * 65536)
                args = (True, True, False, False, None, ', ', ': ', sys.maxsize)
            ready, start, ran = threading.Event(), threading.Event(), threading.Event()
            errors = []
            def probe():
                ready.set()
                start.wait()
                try:
                    _core.job('summary', job)
                except ValueError as error:
                    errors.append(str(error))
                ran.set()
            helper = threading.Thread(target=probe)
            helper.start()
            interval = sys.getswitchinterval()
            try:
                # Starting a Thread does not mean its target has begun. Wait
                # for the probe before opening the native-only window, and
                # give loaded CI hosts enough native work to schedule it.
                self.assertTrue(ready.wait(5), 'probe thread did not start')
                sys.setswitchinterval(10)
                start.set()
                _core.job(operation, job, *args)
                self.assertTrue(ran.is_set())
                self.assertEqual(errors, ['Native job is busy'])
            finally:
                sys.setswitchinterval(interval)
                start.set()
                helper.join()

    async def test_partial_hook_result_cleanup_and_private_boundary_checks(self):
        class Value: pass
        refs = []
        def hook(value):
            if value == '2': raise RuntimeError('stop')
            result = Value(); refs.append(weakref.ref(result))
            return result
        with self.assertRaises(RuntimeError):
            await cjson5.aloads('[1,2]', parse_int=hook)
        gc.collect()
        self.assertTrue(all(ref() is None for ref in refs))
        for args in [(), (1,), ('unknown',), ('summary', None), ('new', 1)]:
            with self.assertRaises((TypeError, ValueError)):
                _core.job(*args)
        job = _core.job('new')
        for args in [('node',job,-1), ('text',job,0,-1,0), ('node_add',job,'bad'),
                     ('source',job,'x'*65537), ('render',job,1,True,False,False,None,', ',': ',1)]:
            with self.assertRaises((TypeError, ValueError)):
                _core.job(*args)

    async def test_concurrent_calls_and_cooperative_phase_progress(self):
        async def one(i):
            return await cjson5.aloads(await cjson5.adumps({'i': i, 'a': list(range(1000))}))
        results = await asyncio.gather(*(one(i) for i in range(12)))
        self.assertEqual([x['i'] for x in results], list(range(12)))
        ticks = 0
        async def heartbeat():
            nonlocal ticks
            while True:
                ticks += 1
                await asyncio.sleep(0)
        pulse = asyncio.create_task(heartbeat())
        options = dict(object_hook=None, object_pairs_hook=None, parse_int=None, parse_float=None,
                       parse_constant=None, allow_duplicate_keys=True, max_depth=512,
                       max_size=None, max_int_digits=None)
        try:
            job = _core.job('new')
            before = ticks
            source = await impl._source('[' + ','.join('1' for _ in range(10000)) + ']', None, job, impl._Budget())
            await impl._worker(job, 'parse', 512)
            self.assertGreater(ticks, before)
            before = ticks
            value = await impl._materialize(source, options, job, impl._Budget())
            self.assertEqual(len(value), 10000)
            self.assertGreater(ticks, before)
            before = ticks
            await impl._drive(impl._snapshot({'key'+str(i):i for i in range(10000)}), impl._Budget())
            self.assertGreater(ticks, before)
            job = _core.job('new'); _core.job('node_add', job, 's')
            for _ in range(100): _core.job('text_add', job, 0, -1, 'x' * 65536)
            before = ticks
            await impl._worker(job, 'render', True, True, False, False, None, ', ', ': ', 10000000)
            self.assertGreater(ticks, before)
        finally:
            pulse.cancel()
            with self.assertRaises(asyncio.CancelledError): await pulse
