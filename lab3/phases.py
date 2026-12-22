import cProfile
import json
import os
import sys
from itertools import islice
from math import floor
from multiprocessing import Pool
from pathlib import Path
from time import perf_counter

from prepare import WORK

version, filename, mode = sys.argv[1:4]
sys.path.insert(0, str(WORK / version))
if version != "lab1":
    from stats import StationStats
if version == "v4":
    from main import split_chunks

times = dict(read=0.0, parse=0.0, aggregate=0.0, output=0.0)
profiles = {key: cProfile.Profile() for key in times}


def measure(key, func, *args):
    if mode == "profile":
        return profiles[key].runcall(func, *args)
    start = perf_counter()
    result = func(*args)
    times[key] += perf_counter() - start
    return result


def save():
    records = []
    if mode == "profile":
        for key, profile in profiles.items():
            profile.create_stats()
            for (file, line, func), (_, calls, own, cumulative, _) in profile.stats.items():
                if "disable" in func:
                    continue
                records.append([key, Path(file).name, line, func, calls, own, cumulative])
    path = WORK / "timing" / f"{os.getpid()}.json"
    path.write_text(json.dumps([times, records]), encoding="utf-8")


def read_batch(file, end):
    if end is None and version == "v3":
        return file.readlines(65535)
    if end is None:
        return list(islice(file, 4096))
    left = end - file.tell()
    if left <= 0:
        return []
    return file.readlines(min(left, 65536) - 1 or 1)


def parse(lines, cache):
    pairs = []
    if version in ("lab1", "v1"):
        for line in lines:
            station, temp = line.strip().split(";")
            pairs.append((station, float(temp)))
    else:
        for line in lines:
            station, temp = line.split(b";")
            value = cache.get(temp)
            if value is None:
                value = cache[temp] = int(temp.replace(b".", b""))
            pairs.append((station, value))
    return pairs


def aggregate(pairs, stats):
    if version == "lab1":
        for station, value in pairs:
            if station in stats:
                low, high, total, count = stats[station]
                stats[station] = [min(low, value), max(high, value), total + value, count + 1]
            else:
                stats[station] = [value, value, value, 1]
    else:
        for station, value in pairs:
            item = stats.get(station)
            if item is None:
                item = stats[station] = StationStats()
            item.update(value)


def process(bounds):
    start, end = bounds
    stats, cache = {}, {}
    binary = version in ("v3", "v4")
    with open(filename, "rb" if binary else "r", encoding=None if binary else "utf-8") as file:
        file.seek(start)
        while lines := measure("read", read_batch, file, end):
            pairs = measure("parse", parse, lines, cache)
            measure("aggregate", aggregate, pairs, stats)
    if version == "v4":
        save()
    return stats


def merge(total, part):
    for name, item in part.items():
        if name in total:
            total[name].merge(item)
        else:
            total[name] = item


def output(stats):
    if version in ("v3", "v4"):
        stats = {k.decode(): v for k, v in stats.items()}
    for name in sorted(stats):
        if version == "lab1":
            low, high, total, count = stats[name]
            avg = floor(10 * (total / count) + 0.5) / 10
            print(f"{name};{low:.1f};{avg:.1f};{high:.1f}")
        else:
            print(f"{name};{stats[name]!r}")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    if version == "v4":
        chunks = split_chunks(Path(filename), os.cpu_count() or 1)
        total = {}
        with Pool(len(chunks)) as pool:
            for part in pool.imap_unordered(process, chunks, chunksize=1):
                measure("aggregate", merge, total, part)
    else:
        total = process((0, None))
    measure("output", output, total)
    save()
