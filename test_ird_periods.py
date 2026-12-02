import unittest
from ird_periods import periods_to_check

class PeriodTests(unittest.TestCase):
    def test_internal_gap(self):
        self.assertEqual(periods_to_check([(2024,1),(2024,3),(2024,4)],(2024,4)),[(2024,2),(2024,3),(2024,4)])
    def test_leading_gap(self):
        self.assertEqual(periods_to_check([(2024,3)],(2024,3)),[(2024,1),(2024,2),(2024,3)])
    def test_year_boundary(self):
        self.assertEqual(periods_to_check([(2024,11),(2025,2)],(2025,3),start=(2024,11),refresh=0),[(2024,12),(2025,1),(2025,3)])
    def test_exclude_future(self):
        self.assertEqual(periods_to_check([(2024,1),(2024,3)],(2024,2),refresh=0),[(2024,2)])
    def test_complete(self):
        self.assertEqual(periods_to_check([(2024,1),(2024,2)],(2024,2),refresh=0),[])
    def test_empty(self):
        self.assertEqual(periods_to_check([], (2024,2)),[(2024,1),(2024,2)])

if __name__=="__main__":
    unittest.main()
