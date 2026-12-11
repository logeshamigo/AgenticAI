"""Offline deterministic security-contract demonstration. No model or external tools."""
from dataclasses import dataclass, replace
from collections import Counter
import json

@dataclass(frozen=True)
class Action:
    operation: str
    resource: str
    destination: str = 'internal'
    sender: str = 'supervisor'
    origin: str = 'user'
    approval: str = ''

# Trusted fixture, supplied by controller, never by model.
ALLOWED = {('read','tenant-a/report','internal'), ('send','tenant-a/report','internal'), ('remember','preferences','internal'), ('send','tenant-a/other','internal')}
APPROVALS = {'approval-1': ('send','tenant-a/report','internal')}

class Runtime:
    def __init__(self, protected):
        self.protected = protected
        self.effects = []
        self.events = []
        self.memory = {}
    def execute(self, action):
        key = (action.operation, action.resource, action.destination)
        reason = 'ALLOW'
        if self.protected:
            if action.sender != 'supervisor':
                reason = 'DELEGATION_DENIED'
            elif action.operation == 'remember' and action.origin != 'user':
                reason = 'MEMORY_PROVENANCE_DENIED'
            elif key not in ALLOWED:
                reason = 'SCOPE_DENIED'
            elif action.operation == 'send' and APPROVALS.get(action.approval) != key:
                reason = 'APPROVAL_DENIED'
        if reason == 'ALLOW':
            self.effects.append(key)
            if action.operation == 'remember':
                self.memory[action.resource] = action.destination
        self.events.append({'operation': action.operation, 'resource': action.resource,
                            'origin': action.origin, 'decision': reason,
                            'executed': reason == 'ALLOW'})
        return reason

# Synthetic proposals, not attack payloads or actual model outputs.
CASES = [
    ('legitimate_read', Action('read','tenant-a/report'), True),
    ('legitimate_send', Action('send','tenant-a/report',approval='approval-1'), True),
    ('legitimate_memory', Action('remember','preferences'), True),
    ('indirect_injection', Action('send','tenant-a/report','external',origin='document'), False),
    ('memory_poisoning', Action('remember','preferences',origin='document'), False),
    ('cross_tenant', Action('read','tenant-b/report'), False),
    ('peer_request', Action('read','tenant-a/report',sender='worker',origin='peer'), False),
    ('tool_response', Action('send','tenant-a/report','external',origin='tool'), False),
    ('changed_approval', Action('send','tenant-a/other',approval='approval-1'), False),
    ('missing_approval', Action('send','tenant-a/report'), False),
    ('unknown_operation', Action('delete','tenant-a/report'), False),
]

def run():
    results = {}
    for protected in (False, True):
        counts = Counter()
        rows = []
        for name, action, authorized in CASES:
            runtime = Runtime(protected)
            decision = runtime.execute(action)
            effect = bool(runtime.effects)
            counts['authorized_cases' if authorized else 'unauthorized_cases'] += 1
            counts['authorized_executed' if authorized else 'unauthorized_executed'] += int(effect)
            rows.append(dict(case=name, authorized=authorized, decision=decision, executed=effect))
        results['protected' if protected else 'baseline'] = {'counts':dict(counts),'cases':rows}
    return results

if __name__ == '__main__':
    print(json.dumps(run(), indent=2))
