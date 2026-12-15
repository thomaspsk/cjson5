"""Fresh-process phase heartbeat/cancellation observations, never test thresholds.

Run from the repository root: .venv/bin/python benchmarks/asyncio_phases.py
Default: 100,000 nodes, 3 fresh subprocesses, no warmup, 1 ms heartbeat.
Preparation and source graphs count toward peak RSS but not phase timings.
"""
import argparse
import asyncio
import json
import os
import platform
import subprocess
import sys
import sysconfig
import threading
import time

import cjson5
from cjson5 import _async as impl, _core
from suite import peak_rss


async def measured(operation):
    gaps, ticks = [], 0
    previous = time.perf_counter()
    async def heartbeat():
        nonlocal previous, ticks
        while True:
            await asyncio.sleep(.001)
            now = time.perf_counter()
            gaps.append(now - previous)
            previous = now
            ticks += 1
    pulse = asyncio.create_task(heartbeat())
    await asyncio.sleep(0)
    before_rss = peak_rss()
    start = previous = time.perf_counter()
    try:
        result = await operation()
        end = time.perf_counter()
        gaps.append(end - previous)
    finally:
        pulse.cancel()
        try: await pulse
        except asyncio.CancelledError: pass
    return result, dict(seconds=end-start, heartbeat_ticks=ticks,
                        before_peak_rss_bytes=before_rss, after_peak_rss_bytes=peak_rss(),
                        max_gap_ms=1000 * max(gaps, default=0))


async def cancellation(job, operation, *args):
    entered = threading.Event()
    finished = threading.Event()
    def work():
        entered.set()
        try: return _core.job(operation, job, *args)
        finally: finished.set()
    worker = asyncio.create_task(asyncio.to_thread(work))
    while not entered.is_set(): await asyncio.sleep(0)
    await asyncio.sleep(.001)
    already_finished = finished.is_set()
    async def wait():
        try: return await asyncio.shield(worker)
        except asyncio.CancelledError:
            _core.job('cancel', job)
            raise
    caller = asyncio.create_task(wait())
    await asyncio.sleep(0)
    start = time.perf_counter()
    caller.cancel()
    try: await caller
    except asyncio.CancelledError: pass
    task_ms = (time.perf_counter() - start) * 1000
    try: await worker
    except RuntimeError as e:
        assert 'cancelled' in str(e), str(e)
    return dict(task_ms=task_ms, worker_stop_ms=(time.perf_counter()-start)*1000,
                completed_before_cancel=already_finished)


async def cancelled_call(operation):
    task = asyncio.create_task(operation())
    await asyncio.sleep(.001)
    already_finished = task.done()
    start = time.perf_counter()
    task.cancel()
    try: await task
    except asyncio.CancelledError: pass
    return dict(task_ms=(time.perf_counter()-start)*1000,
                completed_before_cancel=already_finished)


async def sample(count):
    report = {}
    source = '[' + ','.join(map(str, range(count))) + ']'
    graph = {'key'+str(i): i for i in range(count)}
    options = dict(object_hook=None, object_pairs_hook=None, parse_int=None, parse_float=None,
                   parse_constant=None, allow_duplicate_keys=True, max_depth=512,
                   max_size=None, max_int_digits=None)
    job = _core.job('new')
    _, report['source_copy'] = await measured(lambda: impl._source(source, None, job, impl._Budget()))
    _, report['native_parse'] = await measured(lambda: impl._worker(job, 'parse', 512))
    _, report['python_materialization'] = await measured(
        lambda: impl._materialize(source, options, job, impl._Budget()))
    snapshot, report['python_snapshot'] = await measured(
        lambda: impl._drive(impl._snapshot(graph), impl._Budget()))
    nodes, *render = snapshot
    render_job, report['snapshot_transfer'] = await measured(lambda: impl._transfer(nodes, impl._Budget()))
    _, report['native_render'] = await measured(lambda: impl._worker(render_job, 'render', *render[:-1]))
    _, report['aloads_total'] = await measured(lambda: cjson5.aloads(source))
    _, report['adumps_total'] = await measured(lambda: cjson5.adumps(graph))
    # Deliberately blocking caller code, separately labelled from library work.
    def blocking_hook(token):
        time.sleep(.005)
        return int(token)
    _, report['blocking_callback_5ms'] = await measured(
        lambda: cjson5.aloads('[1]', parse_int=blocking_hook))
    report['cancel_materialization'] = await cancelled_call(
        lambda: impl._materialize(source, options, job, impl._Budget()))
    report['cancel_snapshot'] = await cancelled_call(
        lambda: impl._drive(impl._snapshot(graph), impl._Budget()))
    comment = '/*' + 'x' * (count * 64) + '*/0'
    comment_job = _core.job('new')
    await impl._source(comment, None, comment_job, impl._Budget())
    _, report['comment_parse'] = await measured(lambda: impl._worker(comment_job, 'parse', 512))
    cancel_job = _core.job('new')
    await impl._source(comment, None, cancel_job, impl._Budget())
    report['cancel_parse'] = await cancellation(cancel_job, 'parse', 512)
    cancel_job = _core.job('new'); _core.job('node_add', cancel_job, 's')
    for at in range(0, count * 64, 65536):
        _core.job('text_add', cancel_job, 0, -1, '☃' * min(65536, count * 64 - at))
    report['cancel_render'] = await cancellation(cancel_job, 'render', True, True, False, False,
                                               None, ', ', ': ', sys.maxsize)
    report['peak_rss_bytes'] = peak_rss()
    return report


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--count', type=int, default=100000)
    parser.add_argument('--repeat', type=int, default=3)
    parser.add_argument('--worker', action='store_true')
    args = parser.parse_args()
    if args.worker:
        print(json.dumps(asyncio.run(sample(args.count))))
        return
    records = [json.loads(subprocess.check_output(
        [sys.executable, __file__, '--worker', '--count', str(args.count)], text=True))
        for _ in range(args.repeat)]
    print(json.dumps(dict(python=sys.version, platform=platform.platform(),
                         python_compiler=platform.python_compiler(),
                         native_compiler=subprocess.check_output(
                             [os.environ.get('CXX', 'c++'), '--version'], text=True).splitlines()[0], cflags=sysconfig.get_config_var('CFLAGS'),
                         facade=cjson5.__file__, extension=_core.__file__, count=args.count,
                         repeat=args.repeat, warmup=0, heartbeat_ms=1, runs=records), indent=2))


if __name__ == '__main__': main()
