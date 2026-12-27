import unittest
from datetime import datetime, timezone
from productivity.automation import ConditionError, evaluate_conditions, next_occurrence, validate_conditions

class RoutineConditionTests(unittest.TestCase):
    def test_validation_normalises_weekdays(self):
        self.assertEqual(validate_conditions([{"type":"weekday","days":[2,0,0]}]),
                         [{"type":"weekday","days":[0,2]}])

    def test_rejects_unknown_and_invalid_conditions(self):
        for condition in ([{"type":"shell","command":"x"}],
                          [{"type":"weekday","days":[7]}],
                          [{"type":"time_between","start":"25:00","end":"10:00"}],
                          [{"type":"open_todos_at_least","count":0}]):
            with self.subTest(condition=condition), self.assertRaises(ConditionError):
                validate_conditions(condition)

    def test_evaluates_all_conditions_and_reports_reasons(self):
        now=datetime(2026,12,28,9,30,tzinfo=timezone.utc)
        conditions=validate_conditions([
            {"type":"weekday","days":[0]},
            {"type":"time_between","start":"09:00","end":"17:00"},
            {"type":"open_todos_at_least","count":2},
            {"type":"reminder_due"},
        ])
        met,reasons=evaluate_conditions(conditions,now,lambda:2,lambda:1)
        self.assertTrue(met)
        met,reasons=evaluate_conditions(conditions,now,lambda:1,lambda:0)
        self.assertFalse(met)
        self.assertEqual(len(reasons),2)

    def test_time_window_can_cross_midnight(self):
        now=datetime(2026,12,26,23,45,tzinfo=timezone.utc)
        conditions=validate_conditions([{"type":"time_between","start":"22:00","end":"06:00"}])
        self.assertTrue(evaluate_conditions(conditions,now,lambda:0,lambda:0)[0])

    def test_weekday_recurrence_skips_weekend(self):
        friday=datetime(2026,12,25,9,0,tzinfo=timezone.utc)
        after=datetime(2026,12,25,10,0,tzinfo=timezone.utc)
        self.assertEqual(next_occurrence(friday,"weekdays",after).weekday(),0)

if __name__=="__main__":
    unittest.main()
