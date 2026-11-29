import unittest

from rfc_2231_continuation import decode_parameter


class TestDecodeParameter(unittest.TestCase):
    def test_plain_parameter_passes_through(self):
        self.assertEqual(
            decode_parameter({"filename": "report.txt"}),
            {"filename": "report.txt"},
        )

    def test_simple_extended_value(self):
        self.assertEqual(
            decode_parameter({"filename*": "utf-8''na%C3%AFve.txt"}),
            {"filename": "na\u00efve.txt"},
        )

    def test_extended_value_with_language(self):
        self.assertEqual(
            decode_parameter({"filename*": "utf-8'en'hello%20world.txt"}),
            {"filename": "hello world.txt"},
        )

    def test_continuation_segments_are_joined(self):
        raw = {
            "filename*0*": "utf-8''long%20",
            "filename*1*": "file%20",
            "filename*2*": "name.txt",
        }
        self.assertEqual(
            decode_parameter(raw),
            {"filename": "long file name.txt"},
        )

    def test_continuation_segments_out_of_order(self):
        raw = {
            "filename*2": ".txt",
            "filename*0": "part1",
            "filename*1": "part2",
        }
        self.assertEqual(
            decode_parameter(raw),
            {"filename": "part1part2.txt"},
        )

    def test_extended_segment_wins_over_plain(self):
        raw = {
            "filename": "plain.txt",
            "filename*": "utf-8''extended.txt",
        }
        self.assertEqual(
            decode_parameter(raw),
            {"filename": "extended.txt"},
        )

    def test_iso_8859_1_charset(self):
        # %E9 is e-acute in Latin-1, not valid UTF-8 on its own.
        self.assertEqual(
            decode_parameter({"title*": "iso-8859-1''caf%E9"}),
            {"title": "caf\u00e9"},
        )

    def test_unknown_charset_falls_back_to_utf8(self):
        self.assertEqual(
            decode_parameter({"title*": "x-unknown''hello"}),
            {"title": "hello"},
        )

    def test_undecodable_bytes_use_surrogateescape(self):
        # 0xFF is not valid UTF-8; the decoder should not raise.
        decoded = decode_parameter({"title*": "utf-8''%FF"})
        self.assertEqual(decoded["title"], "\udcff")

    def test_invalid_percent_escape_raises(self):
        with self.assertRaises(ValueError):
            decode_parameter({"title*": "utf-8''%ZZ"})

    def test_truncated_percent_escape_raises(self):
        with self.assertRaises(ValueError):
            decode_parameter({"title*": "utf-8''abc%"})

    def test_multiple_parameters(self):
        raw = {
            "filename": "a.txt",
            "title*": "utf-8''Hello",
        }
        self.assertEqual(
            decode_parameter(raw),
            {"filename": "a.txt", "title": "Hello"},
        )

    def test_plain_continuation_without_encoding(self):
        raw = {
            "name*0": "first",
            "name*1": "second",
        }
        self.assertEqual(decode_parameter(raw), {"name": "firstsecond"})


if __name__ == "__main__":
    unittest.main()
