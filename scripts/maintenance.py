import time
from scripts.migrate import connect, partitions
while True:
    for domain in ['order','audit']:
        with connect(domain) as c:
            partitions(c,domain)
    print('Месячные партиции подготовлены',flush=True)
    time.sleep(3600)
