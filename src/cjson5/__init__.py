"""Synchronous and asyncio JSON5 conversion backed by a Python-independent C++14 core."""

import inspect
import json
import sys
import warnings

from . import _core

__all__ = ['loads', 'load', 'dumps', 'dumps_bytes', 'dump', 'aloads', 'aload', 'adumps', 'adump', 'JSON5DecodeError', 'JSONDecodeError',
           'JSON5LimitError', 'JSON5Warning']


def _coordinates(doc, pos):
    """1-based line and column for a position. A break is \\n, a lone \\r,
    \\u2028 or \\u2029, with \\r\\n counting once. Equivalent to the historical
    per-character scan, using C-level counting and searches.
    """
    line = 1 + doc.count('\n', 0, pos)
    cr = doc.count('\r', 0, pos)
    if cr:
        line += cr - doc.count('\r\n', 0, pos)
    ls = doc.count('\u2028', 0, pos)
    if ls:
        line += ls
    ps = doc.count('\u2029', 0, pos)
    if ps:
        line += ps
    end = 0
    p = doc.rfind('\n', 0, pos)
    if p >= 0:
        end = p + 1
    if cr:
        p = doc.rfind('\r', 0, pos)
        if p >= 0 and p + 1 > end and (p + 1 >= pos or doc[p + 1] != '\n'):
            end = p + 1
        p = doc.rfind('\r\n', 0, pos)
        if p >= 0 and p + 2 > end:
            end = p + 2
    if ls:
        p = doc.rfind('\u2028', 0, pos)
        if p >= 0 and p + 1 > end:
            end = p + 1
    if ps:
        p = doc.rfind('\u2029', 0, pos)
        if p >= 0 and p + 1 > end:
            end = p + 1
    return line, pos - end + 1


class JSON5DecodeError(json.JSONDecodeError):
    """Invalid JSON5 with decoded character coordinates and JSON5 line breaks."""

    def __init__(self, msg, doc, pos):
        self.msg, self.doc, self.pos = msg, doc, pos
        self.lineno, self.colno = _coordinates(doc, pos)
        ValueError.__init__(self, f'{msg}: line {self.lineno} column {self.colno} (char {pos})')

    @classmethod
    def _from_encoding_error(cls, source, error):
        # Undecodable input has no exact text representation. Replacement text
        # is diagnostic only; the original codec error retains bytes/offsets.
        encoding = json.detect_encoding(source)
        doc = source.decode(encoding, errors='replace')
        # utf-8-sig removes its BOM before creating UnicodeDecodeError;
        # UTF-16/32 codecs retain theirs in error.object.
        byte_pos = len(source) - len(error.object) + error.start
        pos = len(source[:byte_pos].decode(encoding, errors='replace'))
        result = cls(f'Invalid {encoding} input: {error.reason}', doc, pos)
        result.__cause__ = error
        return result


JSONDecodeError = JSON5DecodeError


class JSON5LimitError(ValueError):
    """A project or interpreter limit was exceeded before conversion/hooks."""

    def __init__(self, limit_name, limit, observed, doc=None, pos=None):
        self.limit_name, self.limit, self.observed = limit_name, limit, observed
        self.doc, self.pos = doc, pos
        self.lineno, self.colno = _coordinates(doc, pos) if pos is not None else (None, None)
        super().__init__(f'{limit_name} limit {limit} exceeded (observed {observed})')


class JSON5Warning(UserWarning):
    """Raw U+2028/U+2029 inside a string (with first occurrence coordinates)."""

    def __init__(self, doc, pos):
        self.doc, self.pos = doc, pos
        self.lineno, self.colno = _coordinates(doc, pos)
        super().__init__(f'Raw Unicode line separator in string: line {self.lineno} '
                         f'column {self.colno} (char {pos})')


def _limit_option(name, value, *, nullable=True, positive=False):
    if value is None and nullable:
        return
    if not isinstance(value, int) or isinstance(value, bool):
        raise TypeError(f'{name} must be an integer' + (' or None' if nullable else ''))
    value = int.__int__(value)
    if value < (1 if positive else 0):
        raise ValueError(f'{name} must be ' + ('positive' if positive else 'nonnegative'))
    return value


def _call(hook, value):
    result = hook(value)
    if inspect.isawaitable(result):
        if inspect.iscoroutine(result):
            result.close()
        raise TypeError('JSON5 callbacks must return synchronous values')
    return result


def _decode_options(*, object_hook=None, object_pairs_hook=None, parse_float=None,
                    parse_int=None, parse_constant=None, allow_duplicate_keys=True,
                    max_depth=512, max_size=None, max_int_digits=None, strict_json=False):
    if type(strict_json) is not bool:
        raise TypeError('strict_json must be bool')
    if type(allow_duplicate_keys) is not bool:
        raise TypeError('allow_duplicate_keys must be bool')
    max_depth = _limit_option('max_depth', max_depth, nullable=False)
    max_size = _limit_option('max_size', max_size)
    max_int_digits = _limit_option('max_int_digits', max_int_digits, positive=True)
    for name, hook in (('object_hook', object_hook), ('object_pairs_hook', object_pairs_hook),
                       ('parse_float', parse_float), ('parse_int', parse_int),
                       ('parse_constant', parse_constant)):
        if hook is not None and (not callable(hook) or inspect.iscoroutinefunction(hook)
                                 or inspect.iscoroutinefunction(getattr(hook, '__call__', None))):
            raise TypeError(f'{name} must be a synchronous callable or None')
    return dict(object_hook=object_hook, object_pairs_hook=object_pairs_hook,
                parse_float=parse_float, parse_int=parse_int, parse_constant=parse_constant,
                allow_duplicate_keys=allow_duplicate_keys, max_depth=max_depth,
                max_size=max_size, max_int_digits=max_int_digits, strict_json=strict_json)


def _input_data(value, max_size, offset=0):
    """Check the base length before copying subclasses or mutable buffers."""
    if isinstance(value, str):
        size = offset + str.__len__(value)
        if max_size is not None and size > max_size:
            raise JSON5LimitError('max_size', max_size, size)
        return str.__str__(value)
    if not isinstance(value, (bytes, bytearray)):
        raise TypeError('s must be str, bytes or bytearray')
    with memoryview(value) as view:
        size = offset + view.nbytes
        if max_size is not None and size > max_size:
            raise JSON5LimitError('max_size', max_size, size)
        return value if type(value) is bytes else view.tobytes()


def _write_count(written, size):
    if written is None:
        return size
    if isinstance(written, bool) or not isinstance(written, int):
        raise TypeError('write must return None or an integer character count')
    count = int.__int__(written)
    if count <= 0 or count > size:
        raise OSError('invalid write character count')
    return count


def _decode_binary(source):
    try:
        return source.decode(json.detect_encoding(source), errors='strict')
    except UnicodeDecodeError as error:
        raise JSON5DecodeError._from_encoding_error(source, error) from error


def loads(s, *, object_hook=None, object_pairs_hook=None, parse_float=None,
          parse_int=None, parse_constant=None, allow_duplicate_keys=True,
          max_depth=512, max_size=None, max_int_digits=None, strict_json=False):
    """Decode one complete JSON5 document. See docs/api.md for option semantics."""
    if (object_hook is None and object_pairs_hook is None and parse_float is None
            and parse_int is None and parse_constant is None and allow_duplicate_keys is True
            and type(max_depth) is int and max_depth == 512 and max_size is None
            and max_int_digits is None and type(strict_json) is bool):
        value = s if type(s) in (str, bytes) else _input_data(s, None)
        return _core.decode_default(value, _decode_policy, JSON5DecodeError,
                                    JSON5LimitError, strict_json)
    options = _decode_options(
        object_hook=object_hook, object_pairs_hook=object_pairs_hook, parse_float=parse_float,
        parse_int=parse_int, parse_constant=parse_constant, allow_duplicate_keys=allow_duplicate_keys,
        max_depth=max_depth, max_size=max_size, max_int_digits=max_int_digits, strict_json=strict_json)
    return _loads(s, **options)


def _loads(s, *, max_size, max_depth, allow_duplicate_keys, strict_json=False, **policy_options):
    s = _input_data(s, max_size)
    # The remaining options are hooks and the explicit integer digit limit.
    direct = allow_duplicate_keys and all(value is None for value in policy_options.values())
    if direct:
        return _core.decode(s, min(max_depth, sys.maxsize), _decode_policy,
                            JSON5DecodeError, JSON5LimitError, True, strict_json, True)
    if isinstance(s, bytes):
        s = _decode_binary(s)
    policy = _decode_policy(s, allow_duplicate_keys=allow_duplicate_keys, **policy_options)
    return _core.decode(s, min(max_depth, sys.maxsize), policy, JSON5DecodeError,
                        JSON5LimitError, False, strict_json)


class _GeneratorStop(Exception):
    """Carry StopIteration across internal generators without PEP 479 coercion."""
    def __init__(self, original):
        self.original = original


def _finish(steps):
    while True:
        try:
            next(steps)
        except _GeneratorStop as stopped:
            raise stopped.original
        except StopIteration as done:
            return done.value


def _object_policy(s, triples, object_hook, object_pairs_hook, allow_duplicate_keys):
    try:
        seen, pairs = set(), []
        for key, child, pos in triples:
            if not allow_duplicate_keys:
                if key in seen:
                    raise JSON5DecodeError('Duplicate object key', s, pos)
                seen.add(key)
            pairs.append((key, child))
            yield
        if object_pairs_hook is not None:
            return _call(object_pairs_hook, pairs)
        result = {}
        for key, child in pairs:
            result[key] = child
            yield
        return _call(object_hook, result) if object_hook is not None else result
    except StopIteration as error:
        raise _GeneratorStop(error) from None


def _decode_policy(s, *, object_hook=None, object_pairs_hook=None, parse_float=None,
                   parse_int=None, parse_constant=None, allow_duplicate_keys=True,
                   max_int_digits=None):
    def policy(kind, value, pos):
        if kind == 'warning':
            warnings.warn(JSON5Warning(s, pos), stacklevel=3)
            return None
        if kind == 'object':
            return _finish(_object_policy(s, value, object_hook, object_pairs_hook,
                                          allow_duplicate_keys))
        if kind == 'integer':
            start = 1 if value[0] in '+-' else 0
            base = 16 if value.startswith(('0x', '0X'), start) else 10
            digits = len(value) - start - (2 if base == 16 else 0)
            interpreter_cap = sys.get_int_max_str_digits() if base == 10 else 0
            # Report the smaller active cap; ties prefer the explicit project cap.
            if max_int_digits is not None and digits > max_int_digits and (
                    not interpreter_cap or max_int_digits <= interpreter_cap):
                raise JSON5LimitError('max_int_digits', max_int_digits, digits, s, pos)
            if interpreter_cap and digits > interpreter_cap:
                doc = s.decode('ascii') if isinstance(s, bytes) else s
                raise JSON5LimitError('interpreter_int_digits', interpreter_cap, digits, doc, pos)
            if max_int_digits is not None and digits > max_int_digits:
                raise JSON5LimitError('max_int_digits', max_int_digits, digits, s, pos)
            return _call(parse_int, value) if parse_int is not None else int(value, base)
        if kind == 'float':
            return _call(parse_float, value) if parse_float is not None else float(value)
        canonical = 'NaN' if value.endswith('NaN') else value.lstrip('+')
        return _call(parse_constant, canonical) if parse_constant is not None else float(canonical)

    return policy


# Import after shared policies/exceptions to keep one sync conversion contract.
from ._encoder import dumps, dumps_bytes


def load(fp, *, object_hook=None, object_pairs_hook=None, parse_float=None,
         parse_int=None, parse_constant=None, allow_duplicate_keys=True,
         max_depth=512, max_size=None, max_int_digits=None, strict_json=False):
    """Read one remaining document in bounded chunks, leaving fp open."""
    options = _decode_options(
        object_hook=object_hook, object_pairs_hook=object_pairs_hook, parse_float=parse_float,
        parse_int=parse_int, parse_constant=parse_constant, allow_duplicate_keys=allow_duplicate_keys,
        max_depth=max_depth, max_size=max_size, max_int_digits=max_int_digits, strict_json=strict_json)
    read = getattr(fp, 'read', None)
    if not callable(read):
        raise TypeError('fp must provide a callable read(size) method')
    parts, kind, size = [], None, 0
    while True:
        part = _call(read, 65536)
        if not isinstance(part, (str, bytes)):
            raise TypeError('read must return str or bytes')
        current = str if isinstance(part, str) else bytes
        if kind is not None and current is not kind:
            raise TypeError('read must return a consistent type')
        kind = current
        part = _input_data(part, options['max_size'], size)
        size += len(part)
        if not part:
            break
        parts.append(part)
    return _loads(('' if kind is str else b'').join(parts), **options)


def dump(obj, fp, *, skipkeys=False, ensure_ascii=True, check_circular=True,
         allow_nan=True, indent=None, separators=None, default=None,
         sort_keys=False, quote_keys=True, quote_style='double',
         trailing_commas=False, allow_duplicate_keys=True,
         max_depth=512, max_size=None, max_int_digits=None,
         native_types=False, omit_microseconds=False, utc_z=False, non_str_keys=False):
    """Serialize before writing text chunks; leave fp open and unflushed."""
    text = dumps(obj, skipkeys=skipkeys, ensure_ascii=ensure_ascii,
                 check_circular=check_circular, allow_nan=allow_nan, indent=indent,
                 separators=separators, default=default, sort_keys=sort_keys,
                 quote_keys=quote_keys, quote_style=quote_style,
                 trailing_commas=trailing_commas, allow_duplicate_keys=allow_duplicate_keys,
                 max_depth=max_depth, max_size=max_size, max_int_digits=max_int_digits,
                 native_types=native_types, omit_microseconds=omit_microseconds, utc_z=utc_z,
                 non_str_keys=non_str_keys)
    write = getattr(fp, 'write', None)
    if not callable(write):
        raise TypeError('fp must provide a callable write(str) method')
    for start in range(0, len(text), 65536):
        chunk = text[start:start + 65536]
        while chunk:
            written = _write_count(_call(write, chunk), len(chunk))
            chunk = chunk[written:]


# Importing these coroutine definitions starts no loop, executor or background work.
from ._async import aloads, aload, adumps, adump
