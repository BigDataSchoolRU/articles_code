# Python 3.12, только stdlib; помощники для демо: вызовы docker compose, ожидание сервисов, запуск Spark-задания
import re
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
KAFKA_PKG = 'org.apache.spark:spark-sql-kafka-0-10_2.13:4.2.1'
CASS_PKG = 'com.datastax.spark:spark-cassandra-connector_2.13:3.5.1'
BOOT = 'kafka:19092'


def scrub(text):
    # Убираем из текста домашние каталоги, путь интерпретатора и PID
    text = re.sub(r'/(home|root)/[^ ]*', '<path>', text)
    text = re.sub(r'/usr/bin/python[^ ]*', '<python>', text)
    text = re.sub(r'(?i)\bpid[ =:]*[0-9]+', 'pid', text)
    return text


def human(n):
    v = float(n) / 1024
    for u in ('КБ', 'МБ', 'ГБ'):
        if v < 1024 or u == 'ГБ':
            return f'{v:.2f} {u}'
        v /= 1024


def run(args, input=None, timeout=900):
    kw = {'stdout': subprocess.PIPE, 'stderr': subprocess.STDOUT, 'text': True, 'timeout': timeout}
    if input is None:
        kw['stdin'] = subprocess.DEVNULL
    else:
        kw['input'] = input
    try:
        p = subprocess.run(args, **kw)
    except FileNotFoundError:
        return 127, 'команда docker не найдена'
    except subprocess.TimeoutExpired:
        return 124, f'таймаут {timeout} с'
    return p.returncode, scrub(p.stdout)


def dc(*args, input=None, timeout=900):
    base = ['docker', 'compose']
    if not Path('compose.yaml').exists():
        base += ['-f', str(ROOT / 'compose.yaml')]
    return run(base + list(args), input=input, timeout=timeout)


def ex(service, *cmd, input=None, timeout=900):
    return dc('exec', '-T', service, *cmd, input=input, timeout=timeout)


def fail(msg):
    print(msg)
    sys.exit(1)


def wait_ready(limit=480):
    checks = [
        ('kafka', ['/opt/kafka/bin/kafka-broker-api-versions.sh', '--bootstrap-server', BOOT]),
        ('cassandra', ['cqlsh', '-e', 'DESCRIBE KEYSPACES']),
        ('spark', ['test', '-x', '/opt/spark/bin/spark-submit']),
    ]
    for svc, cmd in checks:
        deadline = time.time() + limit
        while True:
            rc, out = ex(svc, *cmd, timeout=120)
            if rc == 0:
                print(f'готов: {svc}')
                break
            if time.time() > deadline:
                fail(f'сервис {svc} не стал готов за {limit} с, rc={rc}: {out[-1500:]}')
            time.sleep(5)


def cql(query):
    return ex('cassandra', 'cqlsh', '-e', query, timeout=300)


def cql_int(query):
    rc, out = cql(query)
    if rc != 0:
        fail(f'cqlsh rc={rc}: {out[-1500:]}')
    for line in out.splitlines():
        s = line.strip()
        if s.isdigit():
            return int(s)
    fail(f'число не найдено в ответе cqlsh: {out[-1500:]}')


def run_job():
    cmd = ['/opt/spark/bin/spark-submit', '--master', 'local[2]', '--driver-memory', '2g',
           '--packages', KAFKA_PKG + ',' + CASS_PKG,
           '--conf', 'spark.jars.ivy=/tmp/ivy',
           '--conf', 'spark.cassandra.connection.host=cassandra',
           '--conf', 'spark.sql.session.timeZone=UTC',
           '--conf', 'spark.sql.shuffle.partitions=4',
           '--conf', 'spark.ui.enabled=false',
           '/app/stream_job.py']
    rc, out = ex('spark', *cmd, timeout=1800)
    job = [ln for ln in out.splitlines() if ln.startswith('JOB ')]
    total = {}
    for ln in job:
        if ln.startswith('JOB TOTAL'):
            for kv in ln.split()[2:]:
                k, _, v = kv.partition('=')
                total[k] = int(v)
    for ln in job:
        print(ln)
    if rc != 0:
        errs = [ln for ln in out.splitlines() if any(w in ln for w in ('Exception', 'Error', 'unresolved', 'FAILED'))]
        print('--- строки с ошибками ---')
        print(chr(10).join(errs[:40])[:6000])
        print('--- хвост вывода ---')
        print(out[-4000:])
        fail(f'spark-submit завершился с rc={rc}')
    if not total:
        fail('в выводе задания нет строки JOB TOTAL')
    return total
