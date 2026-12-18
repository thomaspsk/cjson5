"""Validated, iterative Python graph snapshotting for the native renderer."""

import dataclasses
from datetime import date, datetime, timezone
from uuid import UUID
from types import FunctionType

import inspect
import math
import sys

from . import _core, _call, _finish, _GeneratorStop, _limit_option, JSON5LimitError


_UNSUPPORTED = object()


def _native_value(value, omit_microseconds, utc_z, field_cache=None):
    if type(value) is datetime:
        text = value.isoformat(timespec='seconds' if omit_microseconds else 'auto')
        return text[:-6] + 'Z' if utc_z and text.endswith('+00:00') else text
    if type(value) is date:
        return value.isoformat()
    if type(value) is UUID:
        return str(value)
    if not isinstance(value, type) and dataclasses.is_dataclass(value):
        # Shallow field access preserves shared references and cycle checks.
        fields = value.__dataclass_fields__
        cached = field_cache.get(id(fields)) if field_cache is not None else None
        if cached is None:
            names = tuple(field.name for field in fields.values() if field._field_type is dataclasses._FIELD)
            if field_cache is not None:
                field_cache[id(fields)] = (fields, names)  # Own metadata, preventing id reuse.
        else:
            _, names = cached
        return {name: getattr(value, name) for name in names}
    return _UNSUPPORTED


def _number(value, allow_nan, max_int_digits):
    if isinstance(value, int):
        value = int.__int__(value)
        magnitude = abs(value)
        interpreter = sys.get_int_max_str_digits()
        # Only the stricter cap can fail first; ties retain the project
        # cap. Avoid allocating/sorting a list for every integer. Read
        # the interpreter cap per value: a callback can change it.
        if max_int_digits is not None and (not interpreter or max_int_digits <= interpreter):
            cap, name = max_int_digits, 'max_int_digits'
        else:
            cap, name = interpreter, 'interpreter_int_digits'
        # Test before decimal conversion so CPython's digit-limit
        # ValueError becomes our public limit error.
        if cap and magnitude.bit_length() > cap and magnitude >= 10 ** cap:
            raise JSON5LimitError(name, cap, cap + 1)
        return int.__repr__(value)
    value = float.__float__(value)
    if not math.isfinite(value):
        if not allow_nan:
            raise ValueError('nonfinite floats are disabled')
        return 'NaN' if math.isnan(value) else ('-Infinity' if value < 0 else 'Infinity')
    return float.__repr__(value)


def _key_text(key, allow_nan, max_int_digits, skipkeys, non_str_keys, omit_microseconds, utc_z):
    if isinstance(key, str):
        return str.__str__(key)
    if key is True:
        return 'true'
    if key is False:
        return 'false'
    if key is None:
        return 'null'
    if isinstance(key, (int, float)):
        return _number(key, allow_nan, max_int_digits)
    if non_str_keys and type(key) in (datetime, date, UUID):
        return _native_value(key, omit_microseconds, utc_z)
    if not skipkeys:
        raise TypeError('unsupported dictionary key type')
    return None


def _validate_default(default):
    if default is None:
        return
    if type(default) is FunctionType:
        attributes = default.__dict__
        # An exact, empty function dict cannot carry inspect's coroutine mark.
        # Decorated/marked functions and callable objects use inspect below.
        if type(attributes) is dict and not attributes:
            if default.__code__.co_flags & inspect.CO_COROUTINE:
                raise TypeError('default must be a synchronous callable or None')
            return
    if default is not None and (not callable(default) or inspect.iscoroutinefunction(default)
                               or inspect.iscoroutinefunction(getattr(default, '__call__', None))):
        raise TypeError('default must be a synchronous callable or None')


def _native_config(native_types, non_str_keys, omit_microseconds, utc_z):
    return ((datetime, date, UUID, omit_microseconds, utc_z, '032x', timezone.utc,
             dataclasses._FIELD, native_types, non_str_keys)
            if native_types or non_str_keys else None)


class _FastPolicy:
    __slots__ = ('default', 'allow_nan', 'non_str_keys', 'omit_microseconds', 'utc_z')

    def __init__(self, default, allow_nan, non_str_keys, omit_microseconds, utc_z):
        self.default, self.allow_nan = default, allow_nan
        self.non_str_keys, self.omit_microseconds, self.utc_z = non_str_keys, omit_microseconds, utc_z

    def __call__(self, kind, value):
        if kind == 'number':
            return _number(value, self.allow_nan, None)
        if kind == 'key':
            return _key_text(value, self.allow_nan, None, False, self.non_str_keys,
                             self.omit_microseconds, self.utc_z)
        if self.default is None:
            raise TypeError(f'Object of type {type(value).__name__} is not JSON5 serializable')
        return _call(self.default, value)


def _configured_encode(obj, binary, skipkeys, ensure_ascii, check_circular, allow_nan,
                       indent, separators, default, sort_keys, quote_keys, quote_style,
                       trailing_commas, allow_duplicate_keys, max_depth, max_size,
                       max_int_digits, native_types, omit_microseconds, utc_z, non_str_keys):
    # Accept only fully validated, common service configurations here. Other
    # formatting/policies retain the shared validator and cooperative snapshot.
    if not (skipkeys is False and type(ensure_ascii) is bool and type(check_circular) is bool
            and type(allow_nan) is bool and indent is None and sort_keys is False
            and quote_keys is True and type(quote_style) is str and quote_style == 'double'
            and trailing_commas is False and allow_duplicate_keys is True
            and type(max_depth) is int and max_depth == 512 and max_size is None
            and max_int_digits is None and type(native_types) is bool
            and type(omit_microseconds) is bool and type(utc_z) is bool and type(non_str_keys) is bool):
        return None
    if separators is None:
        separators = (', ', ': ')
    elif not (type(separators) is tuple and len(separators) == 2
              and type(separators[0]) is str and type(separators[1]) is str
              and separators[0] in (',', ', ') and separators[1] in (':', ': ')):
        return None
    _validate_default(default)
    render = (ensure_ascii, True, False, False, None, *separators, sys.maxsize, JSON5LimitError)
    if not native_types and not non_str_keys:
        result = _core.try_encode(obj, 512, *render, None, None, check_circular, binary)
        if result is not None:
            return result
    policy = _FastPolicy(default, allow_nan, non_str_keys, omit_microseconds, utc_z)
    return _core.try_encode(obj, 512, *render, policy,
                            _native_config(native_types, non_str_keys, omit_microseconds, utc_z),
                            check_circular, binary)


def _options(skipkeys, ensure_ascii, check_circular, allow_nan, indent, separators,
             default, sort_keys, quote_keys, quote_style, trailing_commas,
             allow_duplicate_keys, max_depth, max_size, max_int_digits,
             native_types=False, omit_microseconds=False, utc_z=False, non_str_keys=False):
    _validate_default(default)
    if (skipkeys is False and ensure_ascii is True and check_circular is True
            and allow_nan is True and indent is None and separators is None
            and sort_keys is False and quote_keys is True and type(quote_style) is str
            and quote_style == 'double' and trailing_commas is False and allow_duplicate_keys is True
            and type(max_depth) is int and max_depth == 512 and max_size is None
            and max_int_digits is None and native_types is False and omit_microseconds is False
            and utc_z is False and non_str_keys is False):
        return None, (', ', ': '), 'double', 512, None, None
    for name, flag in (('non_str_keys', non_str_keys), ('native_types', native_types), ('omit_microseconds', omit_microseconds),
                       ('utc_z', utc_z), ('skipkeys', skipkeys), ('ensure_ascii', ensure_ascii),
                       ('check_circular', check_circular), ('allow_nan', allow_nan),
                       ('sort_keys', sort_keys), ('quote_keys', quote_keys),
                       ('trailing_commas', trailing_commas),
                       ('allow_duplicate_keys', allow_duplicate_keys)):
        if type(flag) is not bool:
            raise TypeError(f'{name} must be bool')
    max_depth = _limit_option('max_depth', max_depth, nullable=False)
    max_size = _limit_option('max_size', max_size)
    max_int_digits = _limit_option('max_int_digits', max_int_digits, positive=True)
    if not isinstance(quote_style, str):
        raise TypeError('quote_style must be str')
    quote_style = str.__str__(quote_style)
    if quote_style not in ('double', 'single'):
        raise ValueError('quote_style must be double or single')
    if isinstance(indent, bool) or not isinstance(indent, (str, int, type(None))):
        raise TypeError('indent must be int, str or None')
    if isinstance(indent, int):
        # Avoid allocating an arbitrarily large indentation unit when a size cap
        # would reject even one unit. Empty/scalar output does not use this unit.
        indent = min(sys.maxsize, max(0, int.__int__(indent)))
    elif isinstance(indent, str):
        indent = str.__str__(indent)
        if any(c not in ' \t\r\n' for c in indent):
            raise ValueError('indent must contain only JSON whitespace')
    if separators is None:
        separators = (', ' if indent is None else ',', ': ')
    if not isinstance(separators, tuple) or tuple.__len__(separators) != 2:
        raise TypeError('separators must be a two-str tuple')
    cleaned = []
    for separator, token in zip(tuple.__iter__(separators), ',:'):
        if not isinstance(separator, str):
            raise TypeError('separators must be strings')
        separator = str.__str__(separator)
        if not separator.startswith(token) or any(c not in ' \t\r\n' for c in separator[1:]):
            raise ValueError('invalid structural separator')
        cleaned.append(separator)
    return indent, tuple(cleaned), quote_style, max_depth, max_size, max_int_digits


def _snapshot(obj, *, _sync=False, skipkeys=False, ensure_ascii=True, check_circular=True,
          allow_nan=True, indent=None, separators=None, default=None,
          sort_keys=False, quote_keys=True, quote_style='double',
          trailing_commas=False, allow_duplicate_keys=True,
          max_depth=512, max_size=None, max_int_digits=None,
          native_types=False, omit_microseconds=False, utc_z=False, non_str_keys=False, _binary=False):
    """Yield cooperative snapshot steps. Sync callers can render directly."""
    try:
        indent, separators, quote_style, max_depth, max_size, max_int_digits = _options(
            skipkeys, ensure_ascii, check_circular, allow_nan, indent, separators,
            default, sort_keys, quote_keys, quote_style, trailing_commas,
            allow_duplicate_keys, max_depth, max_size, max_int_digits,
            native_types, omit_microseconds, utc_z, non_str_keys)

        render = (ensure_ascii, quote_keys, quote_style == 'single', trailing_commas,
                  indent, *separators, min(max_size, sys.maxsize) if max_size is not None
                  else sys.maxsize, JSON5LimitError)
        # This first attempt never calls user code, even with a default hook.
        # Both paths use the same validated formatting and native renderer.
        if (_sync and not sort_keys and allow_duplicate_keys
                and max_size is None and max_int_digits is None):
            result = _core.try_encode(obj, min(max_depth, sys.maxsize), *render,
                                      None, None, check_circular, _binary)
            if result is not None:
                return result

        # Count a lower bound while expanding shared graphs. Every child
        # occupies at least one character, reserved when copying its parent.
        # The renderer checks the exact cost of escaping and pretty printing.
        remaining = max_size

        def reserve(count):
            nonlocal remaining
            remaining -= count
            if remaining < 0:
                raise JSON5LimitError('max_size', max_size, max_size + 1)

        if max_size is not None:
            reserve(1)  # root value

        def number(value):
            return _number(value, allow_nan, max_int_digits)

        def key_text(key):
            return _key_text(key, allow_nan, max_int_digits, skipkeys, non_str_keys,
                             omit_microseconds, utc_z)

        field_cache = {}

        def convert(kind, value):
            if kind == 'number':
                return number(value)
            if kind == 'key':
                return key_text(value)
            if native_types:
                replacement = _native_value(value, omit_microseconds, utc_z, field_cache)
                if replacement is not _UNSUPPORTED:
                    return replacement
            if default is None:
                raise TypeError(f'Object of type {type(value).__name__} is not JSON5 serializable')
            return _call(default, value)

        if (_sync and not skipkeys and not sort_keys
                and allow_duplicate_keys and max_size is None and max_int_digits is None):
            types = _native_config(native_types, non_str_keys, omit_microseconds, utc_z)
            return _core.try_encode(obj, min(max_depth, sys.maxsize), *render,
                                    _FastPolicy(default, allow_nan, non_str_keys, omit_microseconds, utc_z),
                                    types, check_circular, _binary)

        # Flat nodes: (kind, text, children, keys). Keep strong ancestry references,
        # including default inputs, so id reuse cannot produce false cycle reports.
        nodes, active = [], set()
        pending = [('value', obj, 0, None, 0)]
        while pending:
            yield
            action, value, depth, parent, replacements = pending.pop()
            if action == 'iterate':
                try:
                    child = next(value)
                except StopIteration:
                    continue
                pending.append(('iterate', value, depth, parent, 0))
                pending.append(('value', child, depth, parent, 0))
                continue
            if action == 'leave':
                active.remove(id(value))
                continue
            container = isinstance(value, (dict, list, tuple))
            supported = container or value is None or isinstance(value, (str, int, float))
            if not supported:
                if check_circular and id(value) in active:
                    raise ValueError('Circular reference detected')
                if replacements >= 512:
                    raise RecursionError('Too many consecutive default replacements')
                if check_circular:
                    active.add(id(value))
                    pending.append(('leave', value, depth, None, 0))
                replacement = convert('default', value)
                pending.append(('value', replacement, depth, parent, replacements + 1))
                continue
            if container:
                depth += 1
                if depth > max_depth:
                    raise JSON5LimitError('max_depth', max_depth, depth)
                if check_circular:
                    if id(value) in active:
                        raise ValueError('Circular reference detected')
                    active.add(id(value))
                    pending.append(('leave', value, depth, None, 0))
                if max_size is not None:
                    reserve(1)  # closing bracket or brace
            children, keys = [], []
            index = len(nodes)
            if parent is not None:
                nodes[parent][2].append(index)
            if isinstance(value, dict):
                items = []
                for key, child in dict.items(value):
                    if isinstance(key, (str, int, float)) or key is None or (non_str_keys and type(key) in (datetime, date, UUID)) or not skipkeys:
                        if max_size is not None:
                            reserve(1 + len(separators[1]) + (len(separators[0]) if items else 0))
                        items.append((key, child))
                    yield
                if sort_keys:
                    items.sort(key=lambda pair: pair[0])
                seen = set()
                for key, _ in items:
                    yield
                    text = key_text(key)
                    if max_size is not None:
                        reserve(len(text) + (2 if quote_keys else 0))
                    if not allow_duplicate_keys:
                        # Escaped high/low pairs decode to one astral character.
                        # Compare effective decoded keys without altering output data.
                        decoded = text.encode('utf-16-le', 'surrogatepass').decode(
                            'utf-16-le', 'surrogatepass')
                        if decoded in seen:
                            raise ValueError('Duplicate converted dictionary key')
                        seen.add(decoded)
                    keys.append(text)
                    yield len(text)
                nodes.append(('o', '', children, keys))
                pending.append(('iterate', (child for _, child in items), depth, index, 0))
            elif isinstance(value, (list, tuple)):
                items = []
                for child in (list.__iter__(value) if isinstance(value, list) else tuple.__iter__(value)):
                    if max_size is not None:
                        reserve(1 + (len(separators[0]) if items else 0))
                    items.append(child)
                    yield
                nodes.append(('a', '', children, keys))
                pending.append(('iterate', iter(items), depth, index, 0))
            elif isinstance(value, str):
                if max_size is not None:
                    reserve(str.__len__(value) + 1)  # closing quote
                nodes.append(('s', str.__str__(value), children, keys))
            else:
                text = 'null' if value is None else 'true' if value is True else 'false' if value is False else number(value)
                if max_size is not None:
                    reserve(len(text) - 1)
                nodes.append(('n', text, children, keys))
        # Numeric indentation stays compact across the native boundary, with output
        # size checked before each append (including indentation multiplication).
        if _sync:
            return _core.encode(nodes, *render, _binary)
        return (nodes, *render)
    except StopIteration as error:
        raise _GeneratorStop(error) from None


def dumps(obj, *, skipkeys=False, ensure_ascii=True, check_circular=True,
          allow_nan=True, indent=None, separators=None, default=None,
          sort_keys=False, quote_keys=True, quote_style='double',
          trailing_commas=False, allow_duplicate_keys=True,
          max_depth=512, max_size=None, max_int_digits=None,
          native_types=False, omit_microseconds=False, utc_z=False, non_str_keys=False):
    """Serialize a supported Python graph to JSON5. See docs/api.md."""
    if (skipkeys is False and ensure_ascii is True and check_circular is True
            and allow_nan is True and indent is None and separators is None and default is None
            and sort_keys is False and quote_keys is True and type(quote_style) is str
            and quote_style == 'double' and trailing_commas is False and allow_duplicate_keys is True
            and type(max_depth) is int and max_depth == 512 and max_size is None
            and max_int_digits is None and native_types is False and omit_microseconds is False
            and utc_z is False and non_str_keys is False):
        result = _core.try_encode(obj, 512, True, True, False, False, None,
                                  ', ', ': ', sys.maxsize, JSON5LimitError,
                                  None, None, True, False)
        if result is not None:
            return result
    result = _configured_encode(
        obj, False, skipkeys, ensure_ascii, check_circular, allow_nan, indent, separators,
        default, sort_keys, quote_keys, quote_style, trailing_commas, allow_duplicate_keys,
        max_depth, max_size, max_int_digits, native_types, omit_microseconds, utc_z, non_str_keys)
    if result is not None:
        return result
    return _finish(_snapshot(
        obj, _sync=True, skipkeys=skipkeys, ensure_ascii=ensure_ascii, check_circular=check_circular,
        allow_nan=allow_nan, indent=indent, separators=separators, default=default,
        sort_keys=sort_keys, quote_keys=quote_keys, quote_style=quote_style,
        trailing_commas=trailing_commas, allow_duplicate_keys=allow_duplicate_keys,
        max_depth=max_depth, max_size=max_size, max_int_digits=max_int_digits,
        native_types=native_types, omit_microseconds=omit_microseconds, utc_z=utc_z,
        non_str_keys=non_str_keys))


def dumps_bytes(obj, *, skipkeys=False, ensure_ascii=True, check_circular=True,
          allow_nan=True, indent=None, separators=None, default=None,
          sort_keys=False, quote_keys=True, quote_style='double',
          trailing_commas=False, allow_duplicate_keys=True,
          max_depth=512, max_size=None, max_int_digits=None,
          native_types=False, omit_microseconds=False, utc_z=False, non_str_keys=False):
    """Serialize to UTF-8 bytes with the same character limits as dumps."""
    if (skipkeys is False and ensure_ascii is True and check_circular is True
            and allow_nan is True and indent is None and separators is None and default is None
            and sort_keys is False and quote_keys is True and type(quote_style) is str
            and quote_style == 'double' and trailing_commas is False and allow_duplicate_keys is True
            and type(max_depth) is int and max_depth == 512 and max_size is None
            and max_int_digits is None and native_types is False and omit_microseconds is False
            and utc_z is False and non_str_keys is False):
        result = _core.try_encode(obj, 512, True, True, False, False, None,
                                  ', ', ': ', sys.maxsize, JSON5LimitError,
                                  None, None, True, True)
        if result is not None:
            return result
    result = _configured_encode(
        obj, True, skipkeys, ensure_ascii, check_circular, allow_nan, indent, separators,
        default, sort_keys, quote_keys, quote_style, trailing_commas, allow_duplicate_keys,
        max_depth, max_size, max_int_digits, native_types, omit_microseconds, utc_z, non_str_keys)
    if result is not None:
        return result
    return _finish(_snapshot(
        obj, _sync=True, _binary=True, skipkeys=skipkeys, ensure_ascii=ensure_ascii, check_circular=check_circular,
        allow_nan=allow_nan, indent=indent, separators=separators, default=default,
        sort_keys=sort_keys, quote_keys=quote_keys, quote_style=quote_style,
        trailing_commas=trailing_commas, allow_duplicate_keys=allow_duplicate_keys,
        max_depth=max_depth, max_size=max_size, max_int_digits=max_int_digits,
        native_types=native_types, omit_microseconds=omit_microseconds, utc_z=utc_z,
        non_str_keys=non_str_keys))
