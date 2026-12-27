import json
import pandas as pd
from bench import run, raw
from inputs import versions, data, M, work

log = work / "log"
log.mkdir(parents=True, exist_ok=True)
phases = []
functions = []
for name in versions:
    for mode, rows in [("time", M), ("time", 10*M), ("profile", 10*M)]:
        print(name, mode, rows, flush=True)
        for i in range(6):
            for path in log.glob("*.json"):
                path.unlink()
            info, _ = run(["phases.py", name, data(rows), mode])
            if i == 0:
                continue
            total = dict(read=0, parse=0, update=0, print=0)
            for path in log.glob("*.json"):
                times, records = json.loads(path.read_text(encoding="utf-8"))
                for key in times:
                    total[key] += times[key]
                for record in records:
                    functions.append([name, i, *record])
            phases.append(dict(version=name, rows=rows, mode=mode, run=i, **info, **total))

pd.DataFrame(phases).to_csv(raw/"phases.csv", index=False)
columns = ["version", "run", "phase", "func", "ncalls", "tottime", "cumtime"]
pd.DataFrame(functions, columns=columns).to_csv(raw/"functions.csv", index=False)