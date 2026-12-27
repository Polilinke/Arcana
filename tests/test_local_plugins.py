import unittest
from plugins.ics import parse_ics, unfold
from plugins.todo_md import parse_tasks

class LocalPluginParserTests(unittest.TestCase):
    def test_ics_unfolds_and_parses_event(self):
        content="BEGIN:VCALENDAR\r\nBEGIN:VEVENT\r\nDTSTART:20261228T090000Z\r\nDTEND:20261228T100000Z\r\nSUMMARY:Team\\, daily\r\nDESCRIPTION:Line one\\nLine two\r\nEND:VEVENT\r\nEND:VCALENDAR"
        self.assertEqual(unfold("SUMMARY:Long\n  title"),["SUMMARY:Long title"])
        event=parse_ics(content)[0]
        self.assertEqual(event["title"],"Team, daily")
        self.assertEqual(event["details"],"Line one\nLine two")
        self.assertFalse(event["all_day"])

    def test_ics_all_day_and_bad_dates(self):
        content="BEGIN:VEVENT\nDTSTART;VALUE=DATE:20261229\nSUMMARY:Holiday\nEND:VEVENT\nBEGIN:VEVENT\nDTSTART:nope\nSUMMARY:Bad\nEND:VEVENT"
        events=parse_ics(content)
        self.assertEqual(len(events),1)
        self.assertTrue(events[0]["all_day"])

    def test_markdown_checkbox_tasks_and_due_dates(self):
        tasks=parse_tasks("# Chores\n- [ ] Buy milk (due: 2026-12-28)\n- [x] Done thing\n* [ ] Call dentist\nnot a task","list.md")
        self.assertEqual([x["title"] for x in tasks],["Buy milk","Done thing","Call dentist"])
        self.assertEqual(tasks[0]["due_at"],"2026-12-28")
        self.assertTrue(tasks[1]["done"])

if __name__=="__main__":
    unittest.main()
