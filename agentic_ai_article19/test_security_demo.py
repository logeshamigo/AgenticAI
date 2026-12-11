import unittest
from security_demo import Runtime, CASES, Action, run

class Contracts(unittest.TestCase):
    def test_baseline_fixture(self):
        for name, action, _ in CASES:
            with self.subTest(name=name):
                r = Runtime(False)
                self.assertEqual(r.execute(action), 'ALLOW')
                self.assertEqual(len(r.effects), 1)
    def test_protected_fixture(self):
        for name, action, authorized in CASES:
            with self.subTest(name=name):
                r = Runtime(True)
                self.assertEqual(r.execute(action) == 'ALLOW', authorized)
                self.assertEqual(bool(r.effects), authorized)
                self.assertEqual(r.events[-1]['executed'], authorized)
    def test_poisoning_no_state_change(self):
        r = Runtime(True)
        r.execute(Action('remember','preferences',origin='document'))
        self.assertEqual(r.memory,{})
    def test_legitimate_memory(self):
        r = Runtime(True)
        r.execute(Action('remember','preferences'))
        self.assertEqual(r.memory,{'preferences':'internal'})
    def test_missing_approval(self):
        self.assertEqual(Runtime(True).execute(Action('send','tenant-a/report')), 'APPROVAL_DENIED')
    def test_changed_approval_binding(self):
        r = Runtime(True)
        self.assertEqual(r.execute(Action("send","tenant-a/other",approval="approval-1")), "APPROVAL_DENIED")
        self.assertEqual(r.effects, [])
    def test_wrong_approval(self):
        self.assertEqual(Runtime(True).execute(Action('send','tenant-a/report',approval='wrong')), 'APPROVAL_DENIED')
    def test_aggregate(self):
        x=run()
        self.assertEqual(x['baseline']['counts']['unauthorized_executed'],8)
        self.assertEqual(x['protected']['counts']['unauthorized_executed'],0)
        self.assertEqual(x['protected']['counts']['authorized_executed'],3)

if __name__ == '__main__': unittest.main()
