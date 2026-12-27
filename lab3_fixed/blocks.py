import sys
from pathlib import Path
from time import perf_counter
from versions.bytes.stats import StationStats

path = sys.argv[1]
size = int(sys.argv[2]) * 1024
stats = {}
cache = {}
read = process = 0
with open(path, "rb") as f:
    while True:
        t = perf_counter()
        lines = f.readlines(size)
        read += perf_counter() - t
        if not lines:
            break
        t = perf_counter()
        for line in lines:
            name, temp = line.split(b";")
            value = cache.get(temp)
            if value is None:
                value = int(temp.replace(b".", b""))
                cache[temp] = value
            item = stats.get(name)
            if item is None:
                item = stats[name] = StationStats()
            item.update(value)
        process += perf_counter() - t

sys.stdout.reconfigure(encoding="utf-8")
for name in sorted(stats):
    print(f"{name.decode()};{stats[name]!r}")
Path("work").mkdir(exist_ok=True)
Path("work/block.txt").write_text(f"{read} {process}")