"""Boundary coverage for the pure-Python coordinate computation.

The 0.1.12 candidate replaced the historical per-character scan in
``cjson5._coordinates`` with C-level counting/searches. The historical
implementation is retained below as an equivalence oracle: the rewrite must
agree with it at every position of a deterministic grid of mixed line breaks
(CR, LF, CRLF, repeated CRs, U+2028/U+2029), and the error, limit and
warning surfaces that report coordinates must carry those values.
"""
import itertools
import unittest
import warnings

import cjson5


def _reference_coordinates(doc, pos):
    """Historical per-character scan (pre-0.1.12), kept as an oracle."""
    line, start, i = 1, 0, 0
    while i < pos:
        c = doc[i]
        if c in '\r\n\u2028\u2029':
            if c == '\r' and i + 1 < pos and doc[i + 1] == '\n':
                i += 1
            line, start = line + 1, i + 1
        i += 1
    return line, pos - start + 1


FRAGMENTS = ('\n', '\r\n', '\r', '\r\r', '\u2028', '\u2029')


class TestCoordinatesRewrite(unittest.TestCase):
    def test_historical_equivalence_on_mixed_break_grid(self):
        docs = [''.join(parts) for parts in itertools.product(FRAGMENTS, repeat=2)]
        docs += ['\r\n\r\n\r', '\r\r\r', '\u2029\r\n\r', 'x\r\r\ny\r\n\rz',
                 '\r\u2028\n\u2029', '\r\n\u2029\r']
        for doc in docs:
            for pos in range(len(doc) + 1):
                with self.subTest(doc=doc, pos=pos):
                    self.assertEqual(cjson5._coordinates(doc, pos),
                                     _reference_coordinates(doc, pos))

    def test_positions_past_the_end(self):
        # The pre-0.1.12 scan raised IndexError for every pos > len(doc).
        # The 0.1.12 rewrite computes coordinates instead, except when the
        # document ends in a lone CR: the CR lookahead then reads past the
        # end exactly as the historical scan did, so that case keeps raising.
        for doc in ('', '\n', '\r\n', '\r\r\n', 'a\r\nb', '\u2028'):
            with self.subTest(doc=doc):
                line, col = cjson5._coordinates(doc, len(doc))
                for beyond in (1, 2, 5):
                    self.assertEqual((line, col + beyond),
                                     cjson5._coordinates(doc, len(doc) + beyond))
        for doc in ('\r', '\r\r', 'a\r'):
            with self.subTest(doc=doc):
                with self.assertRaises(IndexError):
                    cjson5._coordinates(doc, len(doc) + 1)

    def test_decode_errors_with_mixed_breaks(self):
        prefixes = ['0\r', '0\r\r', '0\r\n', '0\r\n\r', '0\n\r', '0\r\r\n',
                    '0\u2028\u2029', '0\u2029\r\n', '0\r\u2028\r\n', '0\n']
        for prefix in prefixes:
            text = prefix + '?'
            with self.subTest(prefix=prefix):
                with self.assertRaises(cjson5.JSON5DecodeError) as caught:
                    cjson5.loads(text)
                error = caught.exception
                self.assertEqual(len(text) - 1, error.pos)
                self.assertEqual((error.lineno, error.colno),
                                 _reference_coordinates(text, error.pos))

    def test_limit_error_coordinates(self):
        # max_int_digits reports the offending number's position...
        with self.assertRaises(cjson5.JSON5LimitError) as caught:
            cjson5.loads('[\r\n99999]', max_int_digits=2)
        self.assertEqual((caught.exception.lineno, caught.exception.colno),
                         _reference_coordinates('[\r\n99999]',
                                                caught.exception.pos))
        # ...while max_size has no document position.
        with self.assertRaises(cjson5.JSON5LimitError) as caught:
            cjson5.loads('[1]', max_size=0)
        self.assertIsNone(caught.exception.pos)
        self.assertIsNone(caught.exception.lineno)
        self.assertIsNone(caught.exception.colno)

    def test_warning_coordinates_with_mixed_breaks(self):
        texts = ['["x\u2028y"]', '["x\u2029y"]', '{\r\n"a\u2028b": 1}',
                 '{\r"a\u2029b": 1}', '{\r\n\r"a\u2028b\u2029": 1}']
        for text in texts:
            with self.subTest(text=text):
                with warnings.catch_warnings(record=True) as caught:
                    warnings.simplefilter('always')
                    cjson5.loads(text)
                self.assertEqual(1, len(caught))
                warning = caught[0].message
                self.assertIsInstance(warning, cjson5.JSON5Warning)
                self.assertEqual((warning.lineno, warning.colno),
                                 _reference_coordinates(warning.doc,
                                                        warning.pos))


if __name__ == '__main__':
    unittest.main()