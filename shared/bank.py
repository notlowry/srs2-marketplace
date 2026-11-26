"""Ограниченная конкурентность, идемпотентные запросы и circuit breaker банка."""
from collections import deque
import os
import threading
import time
import httpx
from shared.core import Error, record

class Bank:
    def __init__(self):
        self.samples=deque(maxlen=20)
        self.open_until=0
        self.probing=False
        self.lock=threading.Lock()
        self.slots=threading.BoundedSemaphore(8)

    def post(self,path,payload):
        with self.lock:
            current=time.monotonic()
            if current<self.open_until or (self.open_until and self.probing): raise Error(503,'Банк: circuit breaker открыт')
            probe=bool(self.open_until)
            if probe: self.probing=True
        if not self.slots.acquire(timeout=.2): raise Error(503,'Банк: превышена конкурентность')
        failed=False
        try:
            r=httpx.post('http://mock-bank:8000'+path,json=payload,headers={'X-API-Key':os.environ['INTERNAL_API_KEY']},timeout=2)
            if r.status_code>=500:
                failed=True
                raise Error(503,'Mock bank временно недоступен')
            if r.status_code>=400: raise Error(409,'Банк отклонил запрос')
            return r.json()
        except httpx.HTTPError:
            failed=True
            raise Error(503,'Таймаут или ошибка связи с банком')
        finally:
            self.slots.release()
            with self.lock:
                self.samples.append(failed)
                if probe:
                    self.probing=False
                    if not failed:
                        self.open_until=0
                        self.samples.clear()
                if (probe and failed) or (len(self.samples)>=5 and sum(self.samples)/len(self.samples)>.15):
                    self.open_until=time.monotonic()+5
                    record('bank_circuit_open',failure_rate=sum(self.samples)/len(self.samples))

bank=Bank()
