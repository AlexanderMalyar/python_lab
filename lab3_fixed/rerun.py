import random

import pandas as pd

from bench import run, raw
from inputs import M, data, versions


path = raw / "again_keys.csv"

if path.exists():
    sys_exit = "Замеры уже существуют"
    raise SystemExit(sys_exit)

tests = []

for version in versions:
    if version in ("list", "bytes"):
        stations = [10, 50, 100, 200, 411]
    else:
        stations = [411]

    for count in stations:
        tests.append((version, count, data(M, count)))

random.seed(42)
results = []

for i in range(-2, 11):
    random.shuffle(tests)

    for version, count, file in tests:
        print(i, version, count, flush=True)

        info, _ = run([f"versions/{version}/main.py", file])

        if i > 0:
            info["version"] = version
            info["stations"] = count
            info["rows"] = M
            info["run"] = i
            results.append(info)

df = pd.DataFrame(results)
df.to_csv(path, index=False)

print("Сохранено замеров:", len(df))