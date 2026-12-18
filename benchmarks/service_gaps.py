"""Remaining service costs, measured with one frozen harness and Python runtime.

Run before/after with --output PATH. The cases are synthetic, not hs-utils HTTP.
Five alternating samples, calibrated loops; no timing thresholds.
"""
import argparse
from dataclasses import dataclass, asdict
from datetime import date, datetime, timezone
import hashlib
from importlib.metadata import version
import inspect
import json
from pathlib import Path
import platform
import statistics
import subprocess
import sys
import timeit
from uuid import UUID


@dataclass(slots=True)
class Entity:
    id: UUID
    created: datetime
    day: date
    name: str
    score: float
    tags: list


def default(value):
    if isinstance(value, (datetime, date)):
        return value.isoformat()
    if isinstance(value, UUID):
        return str(value)
    raise TypeError(type(value).__name__)


def main():
    import cjson5
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', required=True)
    args=parser.parse_args()
    row=Entity(UUID(int=123), datetime(2026,1,2,3,4,5,123456,timezone.utc),
               date(2026,1,2),'public synthetic input',12.5,['one','two'])
    plain=asdict(row)
    text=json.dumps([plain]*100,default=default,separators=(',',':'))
    escaped=json.dumps([{'text':'quoted "text"\nslash \\ tab\t', 'count':i}
                        for i in range(1000)],separators=(',',':')).encode()
    wide=json.dumps([{'text':'π😀\n"', 'count':i} for i in range(1000)],
                    ensure_ascii=False,separators=(',',':')).encode()
    options=dict(ensure_ascii=False,allow_nan=False,separators=(',',':'))
    small={'ok':True,'id':123}
    typed={'id':row.id,'created':row.created}
    cases={
        'small_configured':lambda:cjson5.dumps(small,**options),
        'small_configured_default':lambda:cjson5.dumps(small,default=default,**options),
        'small_native':lambda:cjson5.dumps_bytes(typed,native_types=True,**options),
        'dataclass_page':lambda:cjson5.dumps([row]*100,native_types=True,**options),
        'dict_page_native':lambda:cjson5.dumps([plain]*100,native_types=True,**options),
        'escaped_ascii_decode':lambda:cjson5.loads(escaped,strict_json=True),
        'utf8_decode':lambda:cjson5.loads(wide,strict_json=True),
    }
    expected=json.loads(text)
    assert json.loads(cases['dataclass_page']())==expected
    assert json.loads(cases['dict_page_native']())==expected
    assert cases['escaped_ascii_decode']()==json.loads(escaped)
    assert cases['utf8_decode']()==json.loads(wide)
    if 'non_str_keys' in inspect.signature(cjson5.dumps).parameters:
        keys={row.id:1,row.day:2}
        cases['native_keys']=lambda:cjson5.dumps(keys,non_str_keys=True,**options)
        assert json.loads(cases['native_keys']())=={str(row.id):1,row.day.isoformat():2}
    timers={key:timeit.Timer(call) for key,call in cases.items()}
    loops={key:timer.autorange()[0] for key,timer in timers.items()}
    samples={key:[] for key in cases}
    for round in range(5):
        for key in list(cases)[::1 if round%2==0 else -1]:
            samples[key].append(timers[key].timeit(loops[key])/loops[key]*1e6)
    root=Path(__file__).resolve().parents[1]
    result=dict(metadata_redacted=True,package_version=version('cjson5'),
                git_commit=subprocess.check_output(['git','rev-parse','HEAD'],text=True).strip(),
                python=sys.version,platform=platform.platform(),
                facade='src/cjson5/__init__.py',extension=Path(cjson5._core.__file__).name,
                extension_sha256=hashlib.sha256(Path(cjson5._core.__file__).read_bytes()).hexdigest(),
                harness_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
                source_hashes={str(path.relative_to(root)):hashlib.sha256(path.read_bytes()).hexdigest()
                               for path in sorted((root/'src').rglob('*'))
                               if path.suffix in ('.py','.pyi','.cpp','.hpp')},
                samples_us=samples,median_us={key:statistics.median(values) for key,values in samples.items()})
    Path(args.output).write_text(json.dumps(result,indent=2)+'\n')
    print(json.dumps(result['median_us'],indent=2))


if __name__=='__main__':
    main()
