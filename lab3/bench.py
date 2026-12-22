import csv
import json
import platform
import subprocess
import sys
import time
from pathlib import Path

import psutil

from prepare import BLOCKS, KEYS, RESULTS, ROOT, SIZES, VERSIONS, WORK, dataset, extract, verify

PYTHON = sys.executable
TIMING = WORK / "timing"


def machine():
    cpu = platform.processor()
    if sys.platform == "win32":
        import winreg
        with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, r"HARDWARE\DESCRIPTION\System\CentralProcessor\0") as key:
            cpu = winreg.QueryValueEx(key, "ProcessorNameString")[0]
    elif sys.platform == "darwin":
        cpu = subprocess.check_output(["sysctl", "-n", "machdep.cpu.brand_string"], text=True).strip()
    elif Path("/proc/cpuinfo").exists():
        for line in Path("/proc/cpuinfo").read_text().splitlines():
            if line.startswith("model name"):
                cpu = line.split(":", 1)[1].strip()
                break
    return dict(cpu=cpu, cores=psutil.cpu_count(False), threads=psutil.cpu_count(),
                ram=psutil.virtual_memory().total / 2**30, os=platform.platform(),
                python=platform.python_version())


def write_csv(name, records):
    path = RESULTS / f"{name}.csv"
    temp = path.with_suffix(".tmp")
    with temp.open("w", newline="", encoding="utf-8") as file:
        writer = csv.DictWriter(file, fieldnames=records[0].keys())
        writer.writeheader()
        writer.writerows(records)
    temp.replace(path)


def launch(cmd):
    samples = [dict(t=0.0, cpu_s=0.0, rss_mb=0.0)]
    last = {}
    peak = 0
    with (WORK / "log.txt").open("w+", encoding="utf-8", errors="replace") as log:
        start = time.perf_counter()
        proc = subprocess.Popen([PYTHON, ROOT / "runner.py", *cmd],
                                stdout=subprocess.DEVNULL, stderr=log)
        root = psutil.Process(proc.pid)
        while proc.poll() is None:
            rss = 0
            try:
                children = root.children(recursive=True)
            except psutil.Error:
                children = []
            for item in [root, *children]:
                try:
                    with item.oneshot():
                        cpu = item.cpu_times()
                        last[item.pid] = (cpu.user, cpu.system)
                        rss += item.memory_info().rss
                except psutil.Error:
                    continue
            if rss:
                peak = max(peak, rss)
                samples.append(dict(t=time.perf_counter() - start,
                                    cpu_s=sum(u + s for u, s in last.values()), rss_mb=rss / 2**20))
            try:
                proc.wait(timeout=0.025)
            except subprocess.TimeoutExpired:
                pass
        wall = time.perf_counter() - start
        log.seek(0)
        lines = log.read().splitlines()
    if proc.returncode:
        raise RuntimeError("\n".join(lines))
    user, system, own_peak = map(float, lines[-1].split())
    last[proc.pid] = (user, system)
    metrics = dict(wall_s=wall, user_s=sum(u for u, s in last.values()),
                   sys_s=sum(s for u, s in last.values()), rss_mb=max(peak, own_peak) / 2**20)
    return metrics, samples, lines[:-1]


def phases():
    frames, profiles = [], []
    for path in TIMING.glob("*.json"):
        times, records = json.loads(path.read_text(encoding="utf-8"))
        frames.append(times)
        profiles.extend(records)
    if not frames:
        raise RuntimeError("Нет результатов измерения фаз")
    totals = {key: sum(frame[key] for frame in frames) for key in frames[0]}
    return totals, profiles


def series(kind, version, rows, param=0):
    name = f"{kind}_{version}_{rows}_{param}"
    if (RESULTS / f"{name}.csv").exists():
        return
    print(name, flush=True)
    file = dataset(rows, param if kind == "stations" else 411)
    cmd = [WORK / version / "main.py", file]
    if kind == "blocks":
        cmd = [ROOT / "blocks.py", file, str(param)]
    if kind in ("phase", "profile"):
        cmd = [ROOT / "phases.py", version, file, kind]
    if kind == "original":
        cmd = [ROOT / "original.py", file, version]
    n = 3 if rows == SIZES[-1] else 5
    runs, trace, profile = [], [], []
    for i in range(n + 1):
        if kind in ("phase", "profile", "original"):
            for path in TIMING.glob("*.json"):
                path.unlink()
        metrics, samples, log = launch(cmd)
        if i == 0:
            continue
        row = dict(version=version, rows=rows, param=param, run=i, size_bytes=file.stat().st_size, **metrics)
        if kind == "blocks":
            row["reading"], row["processing"], row["batches"] = map(float, log[-1].split())
        if kind == "phase":
            row.update(phases()[0])
        if kind in ("profile", "original"):
            for key, source, line, func, calls, own, cumulative in phases()[1]:
                profile.append(dict(version=version, run=i, phase=key, source=source, line=line,
                                    func=func, ncalls=calls, tottime=own, cumtime=cumulative))
        if kind == "base" and version in ("lab1", "v4") and rows == SIZES[1]:
            trace.extend(dict(version=version, run=i, **sample) for sample in samples)
        runs.append(row)
        print(f"  {i}/{n}   {metrics['wall_s']:.3f} с", flush=True)
    if profile:
        prefix = "functions" if kind == "profile" else "rawprof"
        write_csv(f"{prefix}_{version}", profile)
    if trace:
        write_csv(f"trace_{version}", trace)
    write_csv(name, runs)


def repeat():
    import numpy as np
    rows = SIZES[0]
    path = RESULTS / f"base_lab1_{rows}_0.csv"
    if not path.exists():
        raise SystemExit("Сначала выполни основной сбор замеров без --repeat.")
    with path.open(encoding="utf-8") as file:
        old = np.median([float(r["wall_s"]) for r in csv.DictReader(file)])
    cmd = [WORK / "lab1" / "main.py", dataset(rows)]
    launch(cmd)
    new = np.median([launch(cmd)[0]["wall_s"] for _ in range(5)])
    print(f"lab1, {rows} строк. Было {old:.4f} с, сейчас {new:.4f} с, отличие {100*(new/old-1):+.2f} %")


def main():
    RESULTS.mkdir(exist_ok=True)
    TIMING.mkdir(parents=True, exist_ok=True)
    if "--repeat" in sys.argv:
        extract(only_first=True)
        repeat()
        return
    extract()
    verify()
    info = RESULTS / "machine.json"
    specs = machine()
    if info.exists() and json.loads(info.read_text(encoding="utf-8")) != specs:
        raise SystemExit("Характеристики машины изменились. Перенеси старую папку results за пределы проекта.")
    info.write_text(json.dumps(specs, ensure_ascii=False, indent=2), encoding="utf-8")
    for rows in SIZES:
        for version in VERSIONS:
            series("base", version, rows)
    for hint in BLOCKS:
        series("blocks", "v3", SIZES[1], hint)
    for version in VERSIONS:
        for rows in SIZES[:2]:
            series("phase", version, rows)
        series("profile", version, SIZES[1])
        series("original", version, SIZES[1])
    series("classes", "plain", SIZES[1])
    if not (RESULTS / "micro.csv").exists():
        micro = []
        for method in ["list", "dict", "plain", "slots"]:
            times = json.loads(subprocess.check_output([PYTHON, ROOT / "micro.py", method]))
            for run, seconds in enumerate(times, 1):
                micro.append(dict(method=method, run=run, seconds=seconds, number=1_000_000))
        write_csv("micro", micro)
    for count in KEYS[:-1]:
        for version in ("lab1", "v3"):
            series("stations", version, SIZES[0], count)
    print("Замеры завершены. Запусти uv run python report.py")


if __name__ == "__main__":
    main()
