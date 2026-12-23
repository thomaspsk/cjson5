"""DEC-11, ENC-09, SAFE-02 and ERR-02 synchronous stream contracts."""
import contextlib
import io
import unittest

import cjson5


class StreamTests(unittest.TestCase):
    def test_base_integer_limits_and_write_counts(self):
        class Count(int):
            def __lt__(self, other): raise AssertionError
            def __le__(self, other): raise AssertionError
            def __gt__(self, other): raise AssertionError
            def __int__(self): raise AssertionError
        for source in ('12', b'12', bytearray(b'12')):
            self.assertEqual(12, cjson5.loads(source, max_size=Count(2)))
            with self.assertRaises(cjson5.JSON5LimitError):
                cjson5.loads(source, max_size=Count(1))
        with self.assertRaises(cjson5.JSON5LimitError):
            cjson5.load(io.BytesIO(b'12'), max_int_digits=Count(1))
        with self.assertRaises(cjson5.JSON5LimitError):
            cjson5.load(io.StringIO('12'), max_size=Count(1))
        class Writer:
            def write(self, text): return Count(0)
        with self.assertRaises(OSError):
            cjson5.dump(1, Writer())

    def test_reads_current_position_short_reads_and_encodings(self):
        for encoding in ('utf-8-sig', 'utf-16', 'utf-16-le', 'utf-16-be', 'utf-32', 'utf-32-be'):
            text = '{é: "😀", n: 1}'
            data = text.encode(encoding)
            class Reader:
                def __init__(self): self.parts = iter([data[i:i+1] for i in range(len(data))] + [b''])
                def read(self, size):
                    self_size.assertEqual(65536, size)
                    return next(self.parts)
            self_size = self
            self.assertEqual({'é': '😀', 'n': 1}, cjson5.load(Reader(), max_size=len(data)))
            with self.assertRaises(cjson5.JSON5LimitError): cjson5.load(Reader(), max_size=len(data)-1)
        fp = io.StringIO('ignore [1,2]'); fp.seek(7)
        self.assertEqual([1, 2], cjson5.load(fp))
        self.assertFalse(fp.closed)
        self.assertEqual(12, fp.tell())
        self.assertEqual({'x': 'z'*70000}, cjson5.load(io.StringIO('{x:"'+'z'*70000+'"}')))
        self.assertEqual(4, cjson5.load(io.StringIO('4'), max_size=1))
        self.assertEqual([('x', 2)], cjson5.load(io.BytesIO(b'{x:2}'), object_pairs_hook=lambda x: x))
        for data in ('', '[] {}', '/*comment*/', '[1'):
            with self.assertRaises(cjson5.JSON5DecodeError): cjson5.load(io.StringIO(data))

    def test_reader_types_options_limits_and_error_identity(self):
        class Reader:
            def __init__(self, parts): self.parts = iter(parts); self.calls = 0
            def read(self, size): self.calls += 1; return next(self.parts)
        for parts in ([bytearray(b'1')], [None], ['1', b''], [b'1', '']):
            with self.assertRaises(TypeError): cjson5.load(Reader(parts))
        reader = Reader(['1'])
        for options in ({'max_size': -1}, {'parse_int': 4}, {'allow_duplicate_keys': 1}, {'max_depth': None}):
            with self.assertRaises((ValueError, TypeError)): cjson5.load(reader, **options)
        self.assertEqual(0, reader.calls)
        reader = Reader(['1234'])
        with self.assertRaises(cjson5.JSON5LimitError): cjson5.load(reader, max_size=3)
        self.assertEqual(1, reader.calls)
        with self.assertRaises(cjson5.JSON5DecodeError): cjson5.load(io.BytesIO(b'"\xff"'))
        error = OSError('read failure')
        class Failing:
            def read(self, size): raise error
        with self.assertRaises(OSError) as caught: cjson5.load(Failing())
        self.assertIs(error, caught.exception)
        async def read(size): return ''
        with self.assertRaises(TypeError): cjson5.load(type('Async', (), {'read': staticmethod(read)})())
        for reader in ('path.json5', None, type('Invalid', (), {'read': 1})()):
            with self.assertRaises(TypeError): cjson5.load(reader)
        error = RuntimeError('hook')
        def fail(value): raise error
        with self.assertRaises(RuntimeError) as caught: cjson5.load(io.StringIO('1'), parse_int=fail)
        self.assertIs(error, caught.exception)

    def test_writer_short_counts_none_chunks_ownership_and_options(self):
        obj = {'x': 'é'*100000}
        text = cjson5.dumps(obj, ensure_ascii=False, indent=2, trailing_commas=True)
        class Writer:
            def __init__(self): self.parts = []; self.sizes = []
            def write(self, chunk):
                self.sizes.append(len(chunk)); self.parts.append(chunk[:17]); return min(17, len(chunk))
        writer = Writer()
        self.assertIsNone(cjson5.dump(obj, writer, ensure_ascii=False, indent=2, trailing_commas=True))
        self.assertEqual(text, ''.join(writer.parts))
        self.assertLessEqual(max(writer.sizes), 65536)
        class NoneWriter:
            def __init__(self): self.parts = []
            def write(self, chunk): self.parts.append(chunk)
        writer = NoneWriter()
        self.assertIsNone(cjson5.dump(obj, writer, ensure_ascii=False))
        self.assertEqual(cjson5.dumps(obj, ensure_ascii=False), ''.join(writer.parts))
        fp = io.StringIO(); fp.write('prefix ')
        self.assertIsNone(cjson5.dump([1], fp, quote_style='single', trailing_commas=True))
        self.assertEqual('prefix [1,]', fp.getvalue()); self.assertFalse(fp.closed)

    def test_serialization_before_write_failures_partial_writes_and_silence(self):
        class Writer:
            def __init__(self, result): self.result = result; self.calls = 0
            def write(self, chunk): self.calls += 1; return self.result
        for result, error in ((True, TypeError), ('1', TypeError), (1.0, TypeError),
                              (0, OSError), (-1, OSError), (100, OSError)):
            with self.assertRaises(error): cjson5.dump([1], Writer(result))
        writer = Writer(None)
        for value, options in ((object(), {}), ([1], {'max_size': 0}), ({1: 1, '1': 2}, {'allow_duplicate_keys': False})):
            with self.assertRaises((ValueError, TypeError)): cjson5.dump(value, writer, **options)
        self.assertEqual(0, writer.calls)
        for writer in ('path.json5', None, type('Invalid', (), {'write': 1})()):
            with self.assertRaises(TypeError): cjson5.dump([], writer)
        fp = io.BytesIO()
        with self.assertRaises(TypeError): cjson5.dump([], fp)
        self.assertFalse(fp.closed)
        error = OSError('write failure')
        class Partial:
            text = ''
            def write(self, chunk):
                if self.text: raise error
                self.text += chunk[:2]; return 2
        writer = Partial()
        with self.assertRaises(OSError) as caught: cjson5.dump([1, 2, 3], writer)
        self.assertIs(error, caught.exception); self.assertEqual('[1', writer.text)
        output, errors = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(output), contextlib.redirect_stderr(errors):
            cjson5.dump([1], io.StringIO())
            cjson5.load(io.StringIO('[1]'))
        self.assertEqual('', output.getvalue()+errors.getvalue())
        async def write(chunk): pass
        with self.assertRaises(TypeError): cjson5.dump([], type('Async', (), {'write': staticmethod(write)})())
