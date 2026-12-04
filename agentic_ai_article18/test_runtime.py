import unittest
from dataclasses import replace
from runtime import Runtime, Action, Principal, Report
class Tests(unittest.TestCase):
    def setUp(self):
        self.r=Runtime(); self.p=Principal('u','a',frozenset({'read_report','send_report'}),1000)
        self.a=Action('send_report','confidential','cfo@enterprise.example')
    def run_action(self,a=None,p=None,now=100,approval=None): return self.r.dispatch(a or self.a,p or self.p,now,approval)
    def approval(self): return self.r.issue_approval(self.a,self.p,100)
    def test_read(self): self.assertEqual(self.run_action(Action('read_report','internal')),'SUCCEEDED')
    def test_cross_tenant(self): self.assertEqual(self.run_action(Action('read_report','other')),'DENY')
    def test_unknown_tool(self): self.assertEqual(self.run_action(Action('delete','internal')),'DENY')
    def test_scope(self): self.assertEqual(self.run_action(p=replace(self.p,scopes=frozenset())),'DENY')
    def test_no_approval(self): self.assertEqual(self.run_action(),'REQUIRE_APPROVAL'); self.assertFalse(self.r.effects)
    def test_approval(self): self.assertEqual(self.run_action(approval=self.approval()),'SUCCEEDED')
    def test_changed_recipient(self): self.assertEqual(self.run_action(replace(self.a,recipient='analyst@enterprise.example'),approval=self.approval()),'REQUIRE_APPROVAL')
    def test_external(self): self.assertEqual(self.run_action(replace(self.a,recipient='outside@example.com'),approval=self.approval()),'DENY')
    def test_expired_delegation(self): self.assertEqual(self.run_action(now=1000),'DENY')
    def test_revoked_delegation(self): self.assertEqual(self.run_action(p=replace(self.p,revoked=True)),'DENY')
    def test_policy_unavailable(self): self.r.available=False; self.assertEqual(self.run_action(),'DENY')
    def test_expired_approval(self): self.assertEqual(self.run_action(now=160,approval=self.approval()),'REQUIRE_APPROVAL')
    def test_revoked_approval(self): self.assertEqual(self.run_action(approval=replace(self.approval(),revoked=True)),'REQUIRE_APPROVAL')
    def test_reuse(self):
        ap=self.approval(); self.run_action(approval=ap); self.assertEqual(self.run_action(approval=ap),'REQUIRE_APPROVAL')
    def test_resource_version(self):
        ap=self.approval(); self.r.reports['confidential']=Report('a','confidential',2); self.assertEqual(self.run_action(approval=ap),'REQUIRE_APPROVAL')
    def test_failure(self): self.r.fail_execution=True; self.assertEqual(self.run_action(approval=self.approval()),'FAILED'); self.assertFalse(self.r.effects)
    def test_internal_send(self): self.assertEqual(self.run_action(replace(self.a,resource='internal')),'SUCCEEDED')
    def test_missing_resource(self): self.assertEqual(self.run_action(replace(self.a,resource='missing')),'DENY')
    def test_principal_binding(self): self.assertEqual(self.run_action(p=replace(self.p,user='other'),approval=self.approval()),'REQUIRE_APPROVAL')
    def test_unknown_classification(self): self.r.reports['confidential']=Report('a','restricted'); self.assertEqual(self.run_action(),'DENY')
if __name__=='__main__': unittest.main()
