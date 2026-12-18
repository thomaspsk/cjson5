import json
from typing import Any, Callable, Literal, Protocol

class _Reader(Protocol):
    def read(self, size: int, /) -> str | bytes: ...

class _Writer(Protocol):
    def write(self, text: str, /) -> int | None: ...

class JSON5DecodeError(json.JSONDecodeError):
    def __init__(self, msg: str, doc: str, pos: int) -> None: ...
JSONDecodeError = JSON5DecodeError

class JSON5LimitError(ValueError):
    limit_name: str
    limit: int
    observed: int
    doc: str | None
    pos: int | None
    lineno: int | None
    colno: int | None
    def __init__(self, limit_name: str, limit: int, observed: int,
                 doc: str | None = ..., pos: int | None = ...) -> None: ...

class JSON5Warning(UserWarning):
    doc: str
    pos: int
    lineno: int
    colno: int
    def __init__(self, doc: str, pos: int) -> None: ...

def loads(s: str | bytes | bytearray, *,
          object_hook: Callable[[dict[str, Any]], Any] | None = ...,
          object_pairs_hook: Callable[[list[tuple[str, Any]]], Any] | None = ...,
          parse_float: Callable[[str], Any] | None = ...,
          parse_int: Callable[[str], Any] | None = ...,
          parse_constant: Callable[[str], Any] | None = ...,
          allow_duplicate_keys: bool = ..., max_depth: int = ...,
          max_size: int | None = ..., max_int_digits: int | None = ..., strict_json: bool = ...) -> Any: ...

def load(fp: _Reader, *,
         object_hook: Callable[[dict[str, Any]], Any] | None = ...,
         object_pairs_hook: Callable[[list[tuple[str, Any]]], Any] | None = ...,
         parse_float: Callable[[str], Any] | None = ...,
         parse_int: Callable[[str], Any] | None = ...,
         parse_constant: Callable[[str], Any] | None = ...,
         allow_duplicate_keys: bool = ..., max_depth: int = ...,
         max_size: int | None = ..., max_int_digits: int | None = ..., strict_json: bool = ...) -> Any: ...

def dumps(obj: Any, *, skipkeys: bool = ..., ensure_ascii: bool = ...,
          check_circular: bool = ..., allow_nan: bool = ...,
          indent: int | str | None = ..., separators: tuple[str, str] | None = ...,
          default: Callable[[Any], Any] | None = ..., sort_keys: bool = ...,
          quote_keys: bool = ..., quote_style: Literal['double', 'single'] = ...,
          trailing_commas: bool = ..., allow_duplicate_keys: bool = ...,
          max_depth: int = ..., max_size: int | None = ...,
          max_int_digits: int | None = ..., native_types: bool = ...,
          omit_microseconds: bool = ..., utc_z: bool = ..., non_str_keys: bool = ...) -> str: ...
def dumps_bytes(obj: Any, *, skipkeys: bool = ..., ensure_ascii: bool = ...,
          check_circular: bool = ..., allow_nan: bool = ...,
          indent: int | str | None = ..., separators: tuple[str, str] | None = ...,
          default: Callable[[Any], Any] | None = ..., sort_keys: bool = ...,
          quote_keys: bool = ..., quote_style: Literal['double', 'single'] = ...,
          trailing_commas: bool = ..., allow_duplicate_keys: bool = ...,
          max_depth: int = ..., max_size: int | None = ...,
          max_int_digits: int | None = ..., native_types: bool = ...,
          omit_microseconds: bool = ..., utc_z: bool = ..., non_str_keys: bool = ...) -> bytes: ...


def dump(obj: Any, fp: _Writer, *, skipkeys: bool = ..., ensure_ascii: bool = ...,
         check_circular: bool = ..., allow_nan: bool = ...,
         indent: int | str | None = ..., separators: tuple[str, str] | None = ...,
         default: Callable[[Any], Any] | None = ..., sort_keys: bool = ...,
         quote_keys: bool = ..., quote_style: Literal['double', 'single'] = ...,
         trailing_commas: bool = ..., allow_duplicate_keys: bool = ...,
         max_depth: int = ..., max_size: int | None = ...,
         max_int_digits: int | None = ..., native_types: bool = ...,
         omit_microseconds: bool = ..., utc_z: bool = ..., non_str_keys: bool = ...) -> None: ...


class _AsyncReader(Protocol):
    async def read(self, size: int, /) -> str | bytes: ...

class _AsyncWriter(Protocol):
    async def write(self, text: str, /) -> int | None: ...

async def aloads(s: str | bytes | bytearray, *,
          object_hook: Callable[[dict[str, Any]], Any] | None = ...,
          object_pairs_hook: Callable[[list[tuple[str, Any]]], Any] | None = ...,
          parse_float: Callable[[str], Any] | None = ...,
          parse_int: Callable[[str], Any] | None = ...,
          parse_constant: Callable[[str], Any] | None = ...,
          allow_duplicate_keys: bool = ..., max_depth: int = ...,
          max_size: int | None = ..., max_int_digits: int | None = ..., strict_json: bool = ...) -> Any: ...

async def aload(fp: _AsyncReader, *,
         object_hook: Callable[[dict[str, Any]], Any] | None = ...,
         object_pairs_hook: Callable[[list[tuple[str, Any]]], Any] | None = ...,
         parse_float: Callable[[str], Any] | None = ...,
         parse_int: Callable[[str], Any] | None = ...,
         parse_constant: Callable[[str], Any] | None = ...,
         allow_duplicate_keys: bool = ..., max_depth: int = ...,
         max_size: int | None = ..., max_int_digits: int | None = ..., strict_json: bool = ...) -> Any: ...

async def adumps(obj: Any, *, skipkeys: bool = ..., ensure_ascii: bool = ...,
          check_circular: bool = ..., allow_nan: bool = ...,
          indent: int | str | None = ..., separators: tuple[str, str] | None = ...,
          default: Callable[[Any], Any] | None = ..., sort_keys: bool = ...,
          quote_keys: bool = ..., quote_style: Literal['double', 'single'] = ...,
          trailing_commas: bool = ..., allow_duplicate_keys: bool = ...,
          max_depth: int = ..., max_size: int | None = ...,
          max_int_digits: int | None = ..., native_types: bool = ...,
          omit_microseconds: bool = ..., utc_z: bool = ..., non_str_keys: bool = ...) -> str: ...

async def adump(obj: Any, fp: _AsyncWriter, *, skipkeys: bool = ..., ensure_ascii: bool = ...,
         check_circular: bool = ..., allow_nan: bool = ...,
         indent: int | str | None = ..., separators: tuple[str, str] | None = ...,
         default: Callable[[Any], Any] | None = ..., sort_keys: bool = ...,
         quote_keys: bool = ..., quote_style: Literal['double', 'single'] = ...,
         trailing_commas: bool = ..., allow_duplicate_keys: bool = ...,
         max_depth: int = ..., max_size: int | None = ...,
         max_int_digits: int | None = ..., native_types: bool = ...,
         omit_microseconds: bool = ..., utc_z: bool = ..., non_str_keys: bool = ...) -> None: ...
