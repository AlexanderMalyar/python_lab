from pathlib import Path
import subprocess
import sys
import time
import psutil
import pandas as pd
from inputs import M, data, sources, versions, work

raw = Path("raw")


def run(cmd):
    last = {}
    points = []
    peak = 0
    start = time.perf_counter()
    p = subprocess.Popen([sys.executable, *cmd], stdout=subprocess.DEVNULL)
    root = psutil.Process(p.pid)
    while p.poll() is None:
        rss = 0
        try:
            processes = [root] + root.children(recursive=True)
        except psutil.Error:
            processes = [root]
        for proc in processes:
            try:
                cpu = proc.cpu_times()
                last[proc.pid] = (cpu.user, cpu.system)
                rss += proc.memory_info().rss
            except psutil.Error:
                continue
        if rss:
            peak = max(peak, rss)
            t = time.perf_counter() - start
            seconds = sum(u + s for u, s in last.values())
            points.append((t, seconds, rss / 2**20))
        try:
            p.wait(timeout=0.025)
        except subprocess.TimeoutExpired:
            pass
    wall = time.perf_counter() - start
    if p.returncode or not points:
        raise RuntimeError(f"Ошибка запуска {cmd}, код {p.returncode}")
    user = sum(u for u, s in last.values())
    system = sum(s for u, s in last.values())
    return dict(wall=wall, user=user, system=system, rss=peak / 2**20), points


def series(name, rows, stations=411, block=0, trace=False):
    path = data(rows, stations)
    cmd = [sources / name / "main.py", path]
    if block:
        cmd = ["blocks.py", path, str(block)]
    print(name, rows, stations, block, flush=True)
    run(cmd)
    results = []
    samples = []
    count = 3 if rows == 100*M else 5
    for i in range(1, count + 1):
        info, points = run(cmd)
        if block:
            read, process = (work/"block.txt").read_text().split()
            info.update(read=float(read), process=float(process))
        info.update(version=name, rows=rows, stations=stations, block=block,
                    run=i, size=path.stat().st_size)
        results.append(info)
        if trace:
            samples.extend((name, i, *point) for point in points)
    if trace:
        columns = ["version", "run", "t", "cpu", "rss"]
        pd.DataFrame(samples, columns=columns).to_csv(raw/f"trace_{name}.csv", index=False)
    return pd.DataFrame(results)


if __name__ == "__main__":
    mode = sys.argv[1]
    raw.mkdir(exist_ok=True)
    if mode == "base":
        for rows in [M, 10*M, 100*M]:
            for name in versions:
                record = rows == 10*M and name in ["list", "pool"]
                result = series(name, rows, trace=record)
                result.to_csv(raw/f"base_{rows}_{name}.csv", index=False)
    elif mode == "extra":
        blocks = [series("bytes", 10*M, block=b) for b in [16, 64, 256, 1024, 4096]]
        pd.concat(blocks).to_csv(raw/"blocks.csv", index=False)
        keys = []
        for name in ["list", "bytes"]:
            for n in [10, 50, 100, 200]:
                keys.append(series(name, M, stations=n))
        pd.concat(keys).to_csv(raw/"keys.csv", index=False)
        series("plain", 10*M).to_csv(raw/"plain.csv", index=False)
    elif mode == "repeat":
        old = pd.read_csv(raw/f"base_{M}_list.csv").wall.median()
        new = series("list", M).wall.median()
        print(f"Было {old:.4f} с, сейчас {new:.4f} с, разница {100*(new/old-1):+.2f}%")
    else:
        raise SystemExit("Укажи base, extra или repeat")