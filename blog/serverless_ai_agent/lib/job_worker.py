# psycopg==3.2.10; фоновый подагент: имитация долгой работы и запись результата (написано для статьи)
import sys
import time

import psycopg

from agent import DSN

job_id, topic, seconds = sys.argv[1], sys.argv[2], float(sys.argv[3])
time.sleep(seconds)
with psycopg.connect(DSN, autocommit=True) as c:
    c.execute("UPDATE jobs SET status='done', result=%s WHERE job_id=%s", (f"отчёт по теме: {topic}", job_id))
