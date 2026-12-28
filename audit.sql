-- Independent full recomputation over accepted history.
WITH ranked AS (
 SELECT *,row_number() OVER(PARTITION BY payment ORDER BY revision DESC,batch,seq) AS pos
 FROM raw WHERE error IS NULL
)
SELECT day,region,count(*),sum(cents*(state='paid'))
FROM ranked WHERE pos=1 GROUP BY day,region ORDER BY day,region;
