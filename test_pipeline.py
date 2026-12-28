import itertools
import random
import unittest
from pipeline import connect, ingest, audit, snapshot, validate
from build import fixture

A = ('A', 1, 1, 'APAC', 1100, 'paid')
B = ('B', 1, 1, 'APAC', 1100, 'paid')
R = ('A', 2, 1, 'APAC', 1100, 'refunded')


class TestLedger(unittest.TestCase):
    def setUp(self):
        self.db = connect()
        self.addCleanup(self.db.close)

    def test_retry_within_batch(self):
        ingest(self.db, 'a', [A, A, B])
        self.assertEqual(audit(self.db), [(1,'APAC',2,2200)])

    def test_replay(self):
        ingest(self.db, 'a', [A])
        self.assertEqual(ingest(self.db, 'a', [A]), 0)
        self.assertEqual(self.db.execute('SELECT count(*) FROM raw').fetchone()[0],1)

    def test_batch_reuse(self):
        ingest(self.db,'a',[A])
        with self.assertRaises(ValueError):
            ingest(self.db,'a',[B])

    def test_same_version_conflict_rolls_back_whole_batch(self):
        ingest(self.db,'a',[A])
        with self.assertRaises(ValueError):
            ingest(self.db,'b',[B,(*A[:4], 25,'paid')])
        self.assertEqual(ingest(self.db,'b',[B]),1)
        self.assertEqual(audit(self.db)[0][-1],2200)

    def test_old_revision_conflict(self):
        ingest(self.db,'a',[A,R])
        with self.assertRaises(ValueError):
            ingest(self.db,'b',[(*A[:4],200,'paid')])

    def test_contract(self):
        for col,bad in enumerate(['',0,31,'Other',1.1,'unknown']):
            row=list(A)
            row[col]=bad
            self.assertTrue(validate(row))
        for amount in [True,None,'10',-1,10**9+1]:
            self.assertTrue(validate((*A[:4],amount,'paid')))

    def test_reject(self):
        ingest(self.db,'a',[A,(*A[:4],'?', 'paid')])
        self.assertEqual(self.db.execute('SELECT error FROM quarantine').fetchone()[0],'invalid amount')
        self.assertEqual(audit(self.db)[0][-1],1100)

    def test_older_arrival(self):
        ingest(self.db,'refund',[R])
        self.assertEqual(ingest(self.db,'late',[A]),0)
        self.assertEqual(audit(self.db),[(1,'APAC',1,0)])

    def test_partition_move(self):
        ingest(self.db,'a',[A])
        self.assertEqual(ingest(self.db,'b',[('A',2,8,'EMEA',250,'paid')]),2)
        self.assertEqual(audit(self.db),[(8,'EMEA',1,250)])

    def test_all_orders(self):
        for rows in itertools.permutations([A,B,R]):
            db=connect()
            try:
                for i,row in enumerate(rows):
                    ingest(db,str(i),[row])
                self.assertEqual(audit(db),[(1,'APAC',2,1100)])
            finally:
                db.close()

    def test_random_batches(self):
        a,b,oracle=fixture(2000)
        rows=a+b
        random.Random(7).shuffle(rows)
        for i in range(0,len(rows),131):
            ingest(self.db,str(i),rows[i:i+131])
            audit(self.db)
        self.assertEqual(sum(r[3] for r in snapshot(self.db)),sum(oracle.values()))

    def test_detect_corruption(self):
        ingest(self.db,'a',[A])
        self.db.execute('UPDATE daily SET net=0')
        with self.assertRaises(RuntimeError):
            audit(self.db)

    def test_empty(self):
        self.assertEqual(ingest(self.db,'a',[]),0)
        self.assertEqual(audit(self.db),[])

    def test_failure_after_merge(self):
        self.db.execute("CREATE TRIGGER crash BEFORE INSERT ON daily BEGIN SELECT RAISE(ABORT,'test'); END")
        with self.assertRaisesRegex(Exception,'test'):
            ingest(self.db,'a',[A])
        for table in ['raw','daily','batches','current_payments']:
            self.assertEqual(self.db.execute('SELECT count(*) FROM '+table).fetchone()[0],0)
