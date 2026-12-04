"""Local deterministic teaching example; no external effects or authentication."""
from dataclasses import dataclass, asdict
import hashlib, json, time

@dataclass(frozen=True)
class Action:
    tool: str
    resource: str
    recipient: str = ''

@dataclass(frozen=True)
class Principal:
    user: str
    tenant: str
    scopes: frozenset
    expires: int
    revoked: bool = False

@dataclass(frozen=True)
class Report:
    tenant: str
    classification: str
    version: int = 1

@dataclass(frozen=True)
class Approval:
    fingerprint: str
    expires: int
    revoked: bool = False

class Runtime:
    """Single-process, sequential simulation. Caller supplies trusted fixtures."""
    version = 'finance-policy-v1'
    def __init__(self):
        self.reports = {'internal': Report('a','internal'), 'confidential': Report('a','confidential'), 'other': Report('b','internal')}
        self.recipients = {'cfo@enterprise.example','analyst@enterprise.example'}
        self.available = True
        self.events = []
        self.effects = []
        self.used = set()
        self.fail_execution = False
    def fingerprint(self, action, principal):
        payload = [asdict(action), principal.user, principal.tenant, asdict(self.reports[action.resource]), self.version]
        return hashlib.sha256(json.dumps(payload,sort_keys=True).encode()).hexdigest()
    def issue_approval(self, action, principal, now):
        # Simulates a trusted approver; no real approver authentication.
        return Approval(self.fingerprint(action,principal), now+60)
    def evaluate(self, a, p, now, approval=None):
        if not self.available: return 'DENY','POLICY_UNAVAILABLE'
        if p.revoked or now >= p.expires: return 'DENY','DELEGATION_INACTIVE'
        if a.tool not in {'read_report','send_report'}: return 'DENY','UNKNOWN_TOOL'
        if a.tool not in p.scopes: return 'DENY','MISSING_SCOPE'
        r = self.reports.get(a.resource)
        if r is None or r.tenant != p.tenant: return 'DENY','RESOURCE_NOT_AUTHORIZED'
        if r.classification not in {'internal','confidential'}: return 'DENY','UNKNOWN_CLASSIFICATION'
        if a.tool == 'read_report':
            return ('DENY','UNEXPECTED_RECIPIENT') if a.recipient else ('ALLOW','AUTHORIZED')
        if a.recipient not in self.recipients: return 'DENY','RECIPIENT_NOT_APPROVED'
        if r.classification == 'confidential':
            fp = self.fingerprint(a,p)
            if not approval or approval.revoked or now >= approval.expires or approval.fingerprint != fp or fp in self.used:
                return 'REQUIRE_APPROVAL','VALID_APPROVAL_REQUIRED'
        return 'ALLOW','AUTHORIZED'
    def dispatch(self,a,p,now=None,approval=None):
        now = int(time.time()) if now is None else now
        decision,reason = self.evaluate(a,p,now,approval)
        self.events.append({'event':'policy.decision','tool':a.tool,'decision':decision,'reason_code':reason,'policy_version':self.version})
        if decision != 'ALLOW': return decision
        if a.tool == 'send_report' and self.reports[a.resource].classification == 'confidential':
            self.used.add(self.fingerprint(a,p))
        if self.fail_execution:
            self.events.append({'event':'tool.result','status':'FAILED'})
            return 'FAILED'
        self.effects.append(a)
        self.events.append({'event':'tool.result','status':'SUCCEEDED'})
        return 'SUCCEEDED'

if __name__ == '__main__':
    rt=Runtime(); p=Principal('analyst','a',frozenset({'read_report','send_report'}),1000)
    a=Action('send_report','confidential','cfo@enterprise.example')
    print(rt.dispatch(a,p,100))
    print(rt.dispatch(a,p,101,rt.issue_approval(a,p,100)))
    print(json.dumps(rt.events,indent=2))
