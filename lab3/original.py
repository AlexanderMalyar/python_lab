import cProfile
import json
import os
import sys
from pathlib import Path

from prepare import WORK

filename, version = sys.argv[1:3]
sys.path.insert(0, str(WORK / version))
import main

profiler = cProfile.Profile()


def save(role, profiler):
    profiler.create_stats()
    records = []
    for (file, line, func), (_, calls, own, cumulative, _) in profiler.stats.items():
        if "disable" not in func:
            records.append([role, Path(file).name, line, func, calls, own, cumulative])
    path = WORK / "timing" / f"{os.getpid()}.json"
    path.write_text(json.dumps([{}, records]), encoding="utf-8")


def worker(task):
    result = child.runcall(original, task)
    save("worker", child)
    return result


child = cProfile.Profile()
if version == "v4":
    original = main.process_chunk
    main.process_chunk = worker

if __name__ == "__main__":
    if version == "v4" and hasattr(os, "register_at_fork"):
        os.register_at_fork(after_in_child=profiler.disable)
    profiler.runcall(main.main)
    save("main", profiler)
