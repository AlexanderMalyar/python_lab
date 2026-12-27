import sys
import timeit
import tracemalloc
import pandas as pd
from versions.plain.stats import StationStats as Plain

from importlib import import_module
Slots = import_module("versions.class.stats").StationStats

cases = {
    "dict": (lambda: dict(lo=x, hi=x, total=x, n=1), """
s['lo'] = min(s['lo'], x)
s['hi'] = max(s['hi'], x)
s['total'] += x
s['n'] += 1"""),
    "list": (lambda: [x, x, x, 1], """
lo, hi, total, n = s
s = [min(lo, x), max(hi, x), total+x, n+1]"""),
    "plain": (Plain, "s.update(x)"),
    "slots": (Slots, "s.update(x)"),
}
x = 12.3
number = 1_000_000
rows = []
for name, (init, update) in cases.items():
    timer = timeit.Timer(update, "s = init()", globals=globals())
    timer.timeit(100_000)
    times = timer.repeat(repeat=5, number=number)
    for i, seconds in enumerate(times, 1):
        tracemalloc.start()
        objects = [None] * 10_000
        before = tracemalloc.get_traced_memory()[0]
        for j in range(len(objects)):
            objects[j] = init()
        used = tracemalloc.get_traced_memory()[0] - before
        tracemalloc.stop()
        rows.append([name, i, seconds, number, used / len(objects)])
        del objects

columns = ["kind", "run", "seconds", "number", "bytes"]
pd.DataFrame(rows, columns=columns).to_csv("raw/micro.csv", index=False)