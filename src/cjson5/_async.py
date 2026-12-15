"""Cooperative asyncio orchestration; native workers own all detached data."""

import asyncio
import codecs
import inspect
import json
import sys
import warnings

from . import (_core, _decode_options, _decode_policy, _object_policy, _GeneratorStop,
               JSON5DecodeError, JSON5LimitError, JSON5Warning)
from ._encoder import _snapshot, _options


class _Budget:
    def __init__(self):
        self.work = 0
        self.chars = 0
        self.task = asyncio.current_task()
        self.cancellations = self.task.cancelling()

    async def tick(self, units=1, *, chars=0):
        # A synchronous hook may cancel its own awaiting task. Observe that
        # before invoking another hook or external method, even within a batch.
        if self.task.cancelling() > self.cancellations:
            raise asyncio.CancelledError
        self.work += units
        self.chars += chars
        if self.work >= 256 or self.chars >= 65536:
            self.work = self.chars = 0
            await asyncio.sleep(0)


async def _drive(steps, budget):
    try:
        while True:
            await budget.tick()
            try:
                chars = next(steps)
                if chars:
                    await budget.tick(0, chars=chars)
            except _GeneratorStop as stopped:
                raise stopped.original
            except StopIteration as done:
                return done.value
    finally:
        steps.close()


def _discard(future):
    if not future.cancelled():
        future.exception()


async def _worker(job, operation, *args):
    # to_thread uses the shared default executor and propagates contextvars.
    worker = asyncio.create_task(asyncio.to_thread(_core.job, operation, job, *args))
    worker.add_done_callback(_discard)
    try:
        return await asyncio.shield(worker)
    except asyncio.CancelledError:
        _core.job('cancel', job)
        raise


async def _source(s, max_size, job, budget):
    if not isinstance(s, (str, bytes, bytearray)):
        raise TypeError('s must be str, bytes or bytearray')
    if isinstance(s, str):
        s = str.__str__(s)
        if max_size is not None and len(s) > max_size:
            raise JSON5LimitError('max_size', max_size, len(s))
    else:
        with memoryview(s) as view:
            if max_size is not None and view.nbytes > max_size:
                raise JSON5LimitError('max_size', max_size, view.nbytes)
            s = view.tobytes()
    if isinstance(s, bytes):
        decoder = codecs.getincrementaldecoder(json.detect_encoding(s[:4]))('strict')
        parts = []
        for at in range(0, len(s), 65536):
            try:
                part = decoder.decode(s[at:at + 65536], final=False)
            except UnicodeDecodeError:
                s.decode(json.detect_encoding(s), errors='strict')
                raise
            parts.append(part)
            _core.job('source', job, part)
            await budget.tick(256)
        try:
            part = decoder.decode(b'', final=True)
        except UnicodeDecodeError:
            s.decode(json.detect_encoding(s), errors='strict')
            raise
        parts.append(part)
        _core.job('source', job, part)
        s = ''.join(parts)
    else:
        for at in range(0, len(s), 65536):
            _core.job('source', job, s[at:at + 65536])
            await budget.tick(256)
    return s


async def _text(job, index, key, budget):
    parts, at = [], 0
    while True:
        part = _core.job('text', job, index, key, at)
        parts.append(part)
        await budget.tick(0, chars=len(part))
        if len(part) < 65536:
            return ''.join(parts)
        at += len(part)


async def _decode(s, options):
    budget, job = _Budget(), _core.job('new')
    s = await _source(s, options['max_size'], job, budget)
    error = await _worker(job, 'parse', min(options['max_depth'], sys.maxsize))
    if error is not None:
        if error[0] == 'syntax':
            raise JSON5DecodeError(error[2], s, error[1])
        raise JSON5LimitError('max_depth', options['max_depth'], error[2], s, error[1])
    return await _materialize(s, options, job, budget)


async def _materialize(s, options, job, budget):
    count, separator = _core.job('summary', job)
    if separator >= 0:
        warnings.warn(JSON5Warning(s, separator), stacklevel=4)
    policy = _decode_policy(s, **{k: v for k, v in options.items()
                                 if k not in ('max_size', 'max_depth')})
    values = {}
    for completed in range(count):
        await budget.tick()
        index = _core.job('completed', job, completed)
        kind, pos, _, children = _core.job('node', job, index)
        if kind in (0, 1):
            items = []
            for j in range(children):
                await budget.tick()
                child, key_pos = _core.job('edge', job, index, j)
                value = values.pop(child)
                if kind == 0:
                    key = await _text(job, index, j, budget)
                    items.append((key, value, key_pos))
                else:
                    items.append(value)
            if kind == 0:
                value = await _drive(_object_policy(
                    s, items, options['object_hook'], options['object_pairs_hook'],
                    options['allow_duplicate_keys']), budget)
            else:
                value = items
        elif kind == 7:
            value = None
        elif kind == 6:
            value = (await _text(job, index, -1, budget)) == 'true'
        else:
            text = await _text(job, index, -1, budget)
            value = text if kind == 2 else policy(
                {3: 'integer', 4: 'float', 5: 'constant'}[kind], text, pos)
        values[index] = value
    # Deliver cancellation requested by the final callback before returning.
    await asyncio.sleep(0)
    return values[0]


async def aloads(s, *, object_hook=None, object_pairs_hook=None, parse_float=None,
                 parse_int=None, parse_constant=None, allow_duplicate_keys=True,
                 max_depth=512, max_size=None, max_int_digits=None):
    """Decode with cancellable native parsing and cooperative loop-thread hooks."""
    options = dict(object_hook=object_hook, object_pairs_hook=object_pairs_hook,
                   parse_float=parse_float, parse_int=parse_int, parse_constant=parse_constant,
                   allow_duplicate_keys=allow_duplicate_keys, max_depth=max_depth,
                   max_size=max_size, max_int_digits=max_int_digits)
    _decode_options(**options)
    await asyncio.sleep(0)
    return await _decode(s, options)


async def _adumps(obj, options):
    budget = _Budget()
    nodes, *render = await _drive(_snapshot(obj, **options), budget)
    job = await _transfer(nodes, budget)
    # Render options end with the synchronous limit exception type.
    cap = await _worker(job, 'render', *render[:-1])
    if cap is not None:
        raise JSON5LimitError('max_size', cap, cap + 1)
    parts, at = [], 0
    while True:
        part = _core.job('output', job, at)
        parts.append(part)
        if len(part) < 65536:
            break
        at += len(part)
        await budget.tick(256)
    await asyncio.sleep(0)
    return ''.join(parts)


async def _transfer(nodes, budget):
    job = _core.job('new')
    for index, (kind, text, children, keys) in enumerate(nodes):
        await budget.tick()
        _core.job('node_add', job, kind)
        for at in range(0, len(text), 65536):
            chunk = text[at:at + 65536]
            _core.job('text_add', job, index, -1, chunk)
            await budget.tick(0, chars=len(chunk))
        for key, payload in enumerate(keys):
            # Empty keys also need a native slot.
            _core.job('text_add', job, index, key, payload[:65536])
            await budget.tick(chars=min(len(payload), 65536))
            for at in range(65536, len(payload), 65536):
                _core.job('text_add', job, index, key, payload[at:at + 65536])
                await budget.tick(256)
        for child in children:
            _core.job('edge_add', job, index, child)
            await budget.tick()
    return job


async def adumps(obj, *, skipkeys=False, ensure_ascii=True, check_circular=True,
                 allow_nan=True, indent=None, separators=None, default=None,
                 sort_keys=False, quote_keys=True, quote_style='double',
                 trailing_commas=False, allow_duplicate_keys=True,
                 max_depth=512, max_size=None, max_int_digits=None):
    """Snapshot cooperatively on the loop thread, then render in a native worker."""
    options = dict(skipkeys=skipkeys, ensure_ascii=ensure_ascii, check_circular=check_circular,
                   allow_nan=allow_nan, indent=indent, separators=separators, default=default,
                   sort_keys=sort_keys, quote_keys=quote_keys, quote_style=quote_style,
                   trailing_commas=trailing_commas, allow_duplicate_keys=allow_duplicate_keys,
                   max_depth=max_depth, max_size=max_size, max_int_digits=max_int_digits)
    await asyncio.sleep(0)
    return await _adumps(obj, options)


def _method(fp, name):
    method = getattr(fp, name, None)
    if not inspect.iscoroutinefunction(method):
        raise TypeError(f'fp.{name} must be a coroutine function')
    return method


async def aload(fp, *, object_hook=None, object_pairs_hook=None, parse_float=None,
                parse_int=None, parse_constant=None, allow_duplicate_keys=True,
                max_depth=512, max_size=None, max_int_digits=None):
    """Buffer an explicitly asynchronous reader without taking stream ownership."""
    options = dict(object_hook=object_hook, object_pairs_hook=object_pairs_hook,
                   parse_float=parse_float, parse_int=parse_int, parse_constant=parse_constant,
                   allow_duplicate_keys=allow_duplicate_keys, max_depth=max_depth,
                   max_size=max_size, max_int_digits=max_int_digits)
    _decode_options(**options)
    read = _method(fp, 'read')
    budget = _Budget()
    parts, kind, size = [], None, 0
    while True:
        await budget.tick(256)
        part = await read(65536)
        if not isinstance(part, (str, bytes)):
            raise TypeError('read must return str or bytes')
        current = str if isinstance(part, str) else bytes
        if kind is not None and current is not kind:
            raise TypeError('read must return a consistent type')
        kind = current
        part = str.__str__(part) if kind is str else memoryview(part).tobytes()
        size += len(part)
        if max_size is not None and size > max_size:
            raise JSON5LimitError('max_size', max_size, size)
        if not part:
            break
        parts.append(part)
    return await _decode(('' if kind is str else b'').join(parts), options)


async def adump(obj, fp, *, skipkeys=False, ensure_ascii=True, check_circular=True,
                allow_nan=True, indent=None, separators=None, default=None,
                sort_keys=False, quote_keys=True, quote_style='double',
                trailing_commas=False, allow_duplicate_keys=True,
                max_depth=512, max_size=None, max_int_digits=None):
    """Serialize before sequential, backpressured writes to an async text writer."""
    options = dict(skipkeys=skipkeys, ensure_ascii=ensure_ascii, check_circular=check_circular,
                   allow_nan=allow_nan, indent=indent, separators=separators, default=default,
                   sort_keys=sort_keys, quote_keys=quote_keys, quote_style=quote_style,
                   trailing_commas=trailing_commas, allow_duplicate_keys=allow_duplicate_keys,
                   max_depth=max_depth, max_size=max_size, max_int_digits=max_int_digits)
    _options(**options)
    write = _method(fp, 'write')
    drain = _method(fp, 'drain') if hasattr(fp, 'drain') else None
    text = await _adumps(obj, options)
    budget = _Budget()
    for start in range(0, len(text), 65536):
        chunk = text[start:start + 65536]
        while chunk:
            await budget.tick(256)
            written = await write(chunk)
            await budget.tick()
            if written is not None:
                if isinstance(written, bool) or not isinstance(written, int):
                    raise TypeError('write must return None or an integer character count')
                if written <= 0 or written > len(chunk):
                    raise OSError('invalid write character count')
            if drain is not None:
                await drain()
                await budget.tick()
            if written is None:
                break
            chunk = chunk[written:]
    await asyncio.sleep(0)
