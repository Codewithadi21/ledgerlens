-- Rebuild old and new partitions if a correction moves a payment.
DELETE FROM affected;
INSERT OR IGNORE INTO affected
 SELECT c.day,c.region FROM raw r JOIN current_payments c USING(payment)
 WHERE r.batch=:batch AND r.error IS NULL AND r.revision>c.revision;
INSERT OR IGNORE INTO affected
 SELECT r.day,r.region FROM raw r LEFT JOIN current_payments c USING(payment)
 WHERE r.batch=:batch AND r.error IS NULL AND (c.payment IS NULL OR r.revision>c.revision);
INSERT INTO current_payments(payment,revision,day,region,cents,state,batch,seq)
 SELECT payment,revision,day,region,cents,state,batch,seq FROM raw
 WHERE batch=:batch AND error IS NULL
 ON CONFLICT(payment) DO UPDATE SET revision=excluded.revision,day=excluded.day,
 region=excluded.region,cents=excluded.cents,state=excluded.state,
 batch=excluded.batch,seq=excluded.seq
 WHERE excluded.revision>current_payments.revision;
DELETE FROM daily WHERE (day,region) IN (SELECT day,region FROM affected);
INSERT INTO daily
 SELECT c.day,c.region,count(*),sum(CASE WHEN state='paid' THEN cents ELSE 0 END)
 FROM affected a CROSS JOIN current_payments c ON a.day=c.day AND a.region=c.region
 GROUP BY c.day,c.region;
