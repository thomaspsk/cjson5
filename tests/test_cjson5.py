from pathlib import Path
from unittest import TestCase, expectedFailure


DATA = Path(__file__).resolve().parent / "data"


class TestCJSON5(TestCase):

    def test_cjson5_import(self):
        import cjson5
        self.assertTrue(callable(cjson5.loads))

    def test_cjson5_loads_dict(self):
        import cjson5
        loaded = cjson5.loads('{}')
        self.assertEqual(dict(), loaded)

    def test_cjson5_loads_list(self):
        import cjson5
        loaded = cjson5.loads('[]')
        self.assertEqual(list(), loaded)

    def test_cjson5_loads_nested_list(self):
        import cjson5
        loaded = cjson5.loads('[[]]')
        self.assertEqual([[]], loaded)

    def test_cjson5_loads_double_nested_list(self):
        import cjson5
        loaded = cjson5.loads('[[[]]]')
        self.assertEqual([[[]]], loaded)

    def test_cjson5_loads_dict_nested_within_list(self):
        import cjson5
        loaded = cjson5.loads('[{}]')
        self.assertEqual([{}], loaded)

    def test_cjson5_loads_complex_dict(self):
        import cjson5
        loaded = cjson5.loads('{"facePalm":[]}')
        self.assertEqual({"facePalm": []}, loaded)

    def test_cjson5_loads_with_json5_features_base_dict(self):
        import cjson5
        with (DATA / 'test_cjson5_loads_with_json5_features_base_dict.txt').open() as f:
            file_contents = f.read()
        loaded = cjson5.loads(file_contents)
        self.assertEqual({'facePalm': [[], []]}, loaded)

    def test_cjson5_loads_with_json5_features_base_list(self):
        import cjson5
        with (DATA / 'test_cjson5_loads_with_json5_features_base_list.txt').open() as f:
            file_contents = f.read()
        loaded = cjson5.loads(file_contents)
        self.assertEqual(list(), loaded)

    @expectedFailure  # ENC-01, M2: do not accept the old placeholder as output.
    def test_cjson5_dumps(self):
        import cjson5
        self.assertEqual('{}', cjson5.dumps(dict()))

    @expectedFailure  # SYN-01 / DEC-01, M1
    def test_scalar_root(self):
        import cjson5
        self.assertIs(True, cjson5.loads('true'))

    @expectedFailure  # SYN-03, M1
    def test_identifier_key(self):
        import cjson5
        self.assertEqual({'key': []}, cjson5.loads('{key: []}'))

    @expectedFailure  # DEC-08, M1
    def test_binary_input(self):
        import cjson5
        self.assertEqual([], cjson5.loads(b'[]'))
