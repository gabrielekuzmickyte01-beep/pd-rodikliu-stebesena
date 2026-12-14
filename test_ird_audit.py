import contextlib
import io
import unittest
from datetime import datetime
import audit_ird as audit


class AuditTests(unittest.TestCase):
    def setUp(self):
        audit.ERRORS.clear()
        audit.WARNINGS.clear()
        self.addCleanup(audit.ERRORS.clear)
        self.addCleanup(audit.WARNINGS.clear)

    def series(self, periods):
        return [
            {"year": str(y), "month": str(m), "quarter": str((m-1)//3+1),
             "territory": t, "count": "12" if t == "Visa Lietuva" else "1"}
            for y,m in periods for t in sorted(audit.COUNTIES | {"Visa Lietuva"})
        ]

    def check(self, data, required, completed):
        with contextlib.redirect_stdout(io.StringIO()):
            audit.check_series("test", data, "Visa Lietuva", required, completed)

    def test_grace_period_and_year_boundary(self):
        self.assertEqual(audit.period_bounds(datetime(2026,12,15)), ((2026,10),(2026,11)))
        self.assertEqual(audit.period_bounds(datetime(2026,12,16)), ((2026,11),(2026,11)))
        self.assertEqual(audit.period_bounds(datetime(2027,1,1)), ((2026,11),(2026,12)))
        self.assertEqual(audit.period_bounds(datetime(2027,1,16)), ((2026,12),(2026,12)))

    def test_early_report_is_not_warning(self):
        self.check(self.series([(2024,1),(2024,2)]), (2024,1),(2024,2))
        self.assertEqual(audit.ERRORS,[])
        self.assertEqual(audit.WARNINGS,[])

    def test_early_report_optional(self):
        self.check(self.series([(2024,1)]), (2024,1),(2024,2))
        self.assertEqual(audit.ERRORS,[])

    def test_missing_required_period(self):
        self.check(self.series([(2024,1)]), (2024,2),(2024,2))
        self.assertTrue(any("missing period 2024-02" in e for e in audit.ERRORS))

    def test_gap_before_early_report(self):
        self.check(self.series([(2024,1),(2024,3)]), (2024,1),(2024,3))
        self.assertTrue(any("missing period 2024-02" in e for e in audit.ERRORS))

    def test_future_and_out_of_scope_periods(self):
        self.check(self.series([(2023,12),(2024,1),(2024,3)]), (2024,1),(2024,2))
        self.assertTrue(any("2024-03" in e and "outside" in e for e in audit.ERRORS))
        self.assertTrue(any("2023-12" in e and "outside" in e for e in audit.ERRORS))

    def test_duplicate_or_unknown_territory_fails(self):
        data=self.series([(2024,1)])
        data[0]["territory"]=data[1]["territory"]
        self.check(data, (2024,1),(2024,2))
        self.assertTrue(any("missing/duplicate/unknown territory" in e for e in audit.ERRORS))

    def test_wrong_quarter_fails(self):
        data=self.series([(2024,1)])
        data[0]["quarter"]="2"
        self.check(data, (2024,1),(2024,2))
        self.assertTrue(any("incorrect quarter" in e for e in audit.ERRORS))

    def test_aggregate_count_mismatch(self):
        data=self.series([(2024,1)])
        audit.check_aggregate_counts("test",data,"Visa Lietuva",("count",))
        self.assertEqual(audit.ERRORS,[])
        next(r for r in data if r["territory"]=="Visa Lietuva")["count"]="24"
        audit.check_aggregate_counts("test",data,"Visa Lietuva",("count",))
        self.assertTrue(any("system count differs" in e for e in audit.ERRORS))

    def test_manual_modules(self):
        self.assertIn("prioritetiniai_ket_ui",audit.MANUAL)
        self.assertIn("bodycam_ui",audit.MANUAL)


if __name__=="__main__":
    unittest.main()
