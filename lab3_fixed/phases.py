import cProfile
import json
import os
import sys
from itertools import islice
from math import floor
from multiprocessing import Pool
from pathlib import Path
from time import perf_counter

POOL_TAKES_BYTES = True

name, file, mode = sys.argv[1:]
sys.path.insert(0, f"versions/{name}")
if name != "list":
    from stats import StationStats
if name == "pool":
    from main import split_chunks

keys = ["read", "parse", "update", "print"]
times = dict.fromkeys(keys, 0.0)
profiles = {k: cProfile.Profile() for k in keys}


def measure(key, func, *args):
    if mode == "profile":
        return profiles[key].runcall(func, *args)
    start = perf_counter()
    result = func(*args)
    times[key] += perf_counter() - start
    return result


def read(f, end):
    if end is None:
        return list(islice(f, 4096))
    left = end - f.tell()
    if left <= 0:
        return []
    return f.readlines(max(1, min(65536, left - 1)))


def parse(lines, cache):
    pairs = []
    for line in lines:
        if name in ("list", "class"):
            key, text = line.strip().split(";")
            value = float(text)
        else:
            key, text = line.split(b";")
            if name == "pool" and POOL_TAKES_BYTES:
                value = text
            else:
                value = cache.get(text)
                if value is None:
                    value = int(text.replace(b".", b""))
                    cache[text] = value
        pairs.append((key, value))
    return pairs


def update(stats, pairs):
    for key, x in pairs:
        if name == "list":
            if key in stats:
                lo, hi, total, n = stats[key]
                stats[key] = [min(lo, x), max(hi, x), total+x, n+1]
            else:
                stats[key] = [x, x, x, 1]
        else:
            item = stats.get(key)
            if item is None:
                item = stats[key] = StationStats()
            item.update(x)


def process(bounds):
    start, end = bounds
    stats = {}
    cache = {}
    binary = name in ("bytes", "pool")
    with open(file, "rb" if binary else "r", encoding=None if binary else "utf-8") as f:
        f.seek(start)
        while True:
            lines = measure("read", read, f, end)
            if not lines:
                break
            pairs = measure("parse", parse, lines, cache)
            measure("update", update, stats, pairs)
    if name == "pool":
        save()
    return stats


def merge(stats, part):
    for key, item in part.items():
        if key in stats:
            stats[key].merge(item)
        else:
            stats[key] = item


def output(stats):
    for key in sorted(stats):
        item = stats[key]
        if name == "list":
            lo, hi, total, n = item
            avg = floor(10 * total / n + 0.5) / 10
            print(f"{key};{lo:.1f};{avg:.1f};{hi:.1f}")
        else:
            label = key.decode() if isinstance(key, bytes) else key
            print(f"{label};{item!r}")


def save():
    functions = []
    if mode == "profile":
        for key, profile in profiles.items():
            profile.create_stats()
            for (_, _, func), (_, count, own, total, _) in profile.stats.items():
                if "disable" not in func:
                    functions.append([key, func, count, own, total])
    path = Path("work/log") / f"{os.getpid()}.json"
    path.write_text(json.dumps([times, functions]), encoding="utf-8")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    Path("work/log").mkdir(parents=True, exist_ok=True)
    if name == "pool":
        bounds = split_chunks(Path(file), os.cpu_count() or 1)
        result = {}
        with Pool(len(bounds)) as pool:
            for part in pool.imap_unordered(process, bounds):
                measure("update", merge, result, part)
    else:
        result = process((0, None))
    measure("print", output, result)
    save()