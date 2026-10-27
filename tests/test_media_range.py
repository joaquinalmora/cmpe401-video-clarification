import unittest

from clarify_video.review import parse_byte_range


class MediaRangeTests(unittest.TestCase):
    def test_closed_open_and_suffix_ranges(self):
        self.assertEqual(parse_byte_range('bytes=20-39',100),(20,39))
        self.assertEqual(parse_byte_range('bytes=20-',100),(20,99))
        self.assertEqual(parse_byte_range('bytes=-10',100),(90,99))
        self.assertEqual(parse_byte_range('bytes=80-200',100),(80,99))

    def test_unsatisfiable_and_multiple_ranges_are_rejected(self):
        for value in ['bytes=100-','bytes=20-10','bytes=-0','bytes=0-1,5-6','items=0-1']:
            with self.assertRaises(ValueError):
                parse_byte_range(value,100)


if __name__=='__main__':
    unittest.main()
