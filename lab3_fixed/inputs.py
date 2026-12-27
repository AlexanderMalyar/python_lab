from pathlib import Path
import subprocess
import sys

M = 1_000_000
versions = ("list", "class", "bytes", "pool")
sources = Path("versions")
work = Path("work")


def data(rows, stations=411):
    import numpy as np

    work.mkdir(exist_ok=True)
    path = work / f"{rows}_{stations}.txt"
    if path.exists():
        return path
    names = [f"S{i:03};".encode() for i in range(stations)]
    temps = [f"{i/10:.1f}\n".encode() for i in range(-500, 501)]
    keys = np.random.default_rng(42)
    values = np.random.default_rng(7)
    temp = path.with_suffix(".tmp")
    with temp.open("wb") as out:
        for start in range(0, rows, 100_000):
            n = min(100_000, rows - start)
            a = keys.integers(stations, size=n).tolist()
            b = values.integers(len(temps), size=n).tolist()
            out.writelines(names[i] + temps[j] for i, j in zip(a, b))
    temp.replace(path)
    return path


def check():
    work.mkdir(exist_ok=True)
    sample = work / "test.txt"
    expected = work / "answer.out"
    sample.write_bytes("Минск;3.0\nA;-1.0\nМинск;1.0\nA;2.0\nB;0.0\n".encode())
    expected.write_bytes("A;-1.0;0.5;2.0\nB;0.0;0.0;0.0\nМинск;1.0;2.0;3.0\n".encode())
    for name in [*versions, "plain"]:
        print(name, flush=True)
        result = subprocess.check_output([sys.executable, sources / name / "main.py", sample])
        subprocess.run([sys.executable, "check.py", expected], input=result, check=True)


if __name__ == "__main__":
    check()