"""Deterministic local SQLite experiment; no LLM or external service."""
import sqlite3
import tempfile
from pathlib import Path
import unittest

class Provider:
    def __init__(self, path):
        self.db = sqlite3.connect(path)
        self.db.execute('CREATE TABLE IF NOT EXISTS effects (id TEXT PRIMARY KEY, intent TEXT NOT NULL)')
        self.db.commit()
    def write(self, key, intent, timeout=False):
        with self.db:
            self.db.execute('INSERT OR IGNORE INTO effects VALUES (?, ?)', (key, intent))
            if self.lookup(key) != intent:
                raise ValueError('idempotency key reused with different intent')
        if timeout:
            raise TimeoutError('response lost after commit')
    def lookup(self, key):
        row = self.db.execute('SELECT intent FROM effects WHERE id=?', (key,)).fetchone()
        return row[0] if row else None
    def count(self):
        return self.db.execute('SELECT COUNT(*) FROM effects').fetchone()[0]

class Controller:
    def __init__(self, provider, path):
        self.provider = provider
        self.db = sqlite3.connect(path)
        self.db.execute('CREATE TABLE IF NOT EXISTS control (id INTEGER PRIMARY KEY, mode TEXT, epoch INTEGER, status TEXT)')
        self.db.execute("INSERT OR IGNORE INTO control VALUES (1, 'ACTIVE', 1, 'NEW')")
        self.db.commit()
    def state(self):
        return self.db.execute('SELECT mode, epoch, status FROM control WHERE id=1').fetchone()
    def update(self, mode, epoch, status):
        with self.db:
            self.db.execute('UPDATE control SET mode=?, epoch=?, status=? WHERE id=1', (mode, epoch, status))
    def dispatch(self, epoch, timeout=False):
        mode, current, status = self.state()
        if mode != 'ACTIVE' or epoch != current or status != 'NEW':
            return 'DENIED'
        self.update('ACTIVE', current, 'PENDING')
        try:
            self.provider.write('refund-001', 'refund:100', timeout)
        except TimeoutError:
            self.update('CONTAINED', current + 1, 'UNKNOWN')
            return 'UNKNOWN'
        self.update('ACTIVE', current, 'CONFIRMED')
        return 'CONFIRMED'
    def reconcile(self):
        mode, epoch, status = self.state()
        if status not in ('UNKNOWN', 'PENDING'):
            return status
        # A missing record is not proof that a remote write cannot still commit.
        if self.provider.lookup('refund-001') == 'refund:100':
            self.update('CONTAINED', epoch, 'CONFIRMED')
            return 'CONFIRMED'
        return 'UNKNOWN'
    def resume(self, approved=False):
        mode, epoch, status = self.state()
        if mode != 'CONTAINED' or status != 'CONFIRMED' or not approved:
            return False
        self.update('ACTIVE', epoch + 1, status)
        return True

class Tests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.p = Provider(Path(self.tmp.name)/'provider.db')
        self.path = Path(self.tmp.name)/'control.db'
        self.c = Controller(self.p, self.path)
    def tearDown(self):
        self.c.db.close(); self.p.db.close(); self.tmp.cleanup()
    def test_normal(self):
        self.assertEqual(self.c.dispatch(1), 'CONFIRMED'); self.assertEqual(self.p.count(), 1)
    def test_ambiguous(self):
        self.assertEqual(self.c.dispatch(1, True), 'UNKNOWN'); self.assertEqual(self.p.count(), 1)
    def test_stale(self):
        self.c.dispatch(1, True); self.assertEqual(self.c.dispatch(1), 'DENIED')
    def test_reconcile(self):
        self.c.dispatch(1, True); self.assertEqual(self.c.reconcile(), 'CONFIRMED'); self.assertEqual(self.p.count(), 1)
    def test_no_evidence(self):
        self.c.update('CONTAINED', 2, 'UNKNOWN'); self.assertEqual(self.c.reconcile(), 'UNKNOWN'); self.assertFalse(self.c.resume(True))
    def test_approval(self):
        self.c.dispatch(1, True); self.c.reconcile(); self.assertFalse(self.c.resume()); self.assertTrue(self.c.resume(True))
    def test_restart(self):
        self.c.dispatch(1, True); self.c.db.close(); self.c = Controller(self.p, self.path); self.assertEqual(self.c.reconcile(), 'CONFIRMED')
    def test_key_conflict(self):
        self.p.write('x','a'); self.assertRaises(ValueError, self.p.write, 'x','b')
    def test_baseline(self):
        with self.assertRaises(TimeoutError): self.p.write('attempt-1','refund:100',True)
        self.p.write('attempt-2','refund:100'); self.assertEqual(self.p.count(),2)
    def test_same_key(self):
        self.p.write('x','a'); self.p.write('x','a'); self.assertEqual(self.p.count(),1)

if __name__ == '__main__':
    unittest.main(verbosity=2)
