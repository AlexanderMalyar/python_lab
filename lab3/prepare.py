import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
WORK = ROOT / "work"
RESULTS = ROOT / "results"
VERSIONS = {
    "lab1": ("f737beac43a24b64631af15c8b1a48b24cf81e67", "Словарь списков, текст, float"),
    "v1": ("1028d33a302bd3493bd1e676d62495dabdb7ef0e", "StationStats с __slots__, текст, float"),
    "v3": ("7d842578d4e8bdf7334673e486b666d18025e072", "Байты, целые десятые и кэш"),
    "v4": ("f20028e1515181c7f10c71e2d2ea1b48fa2cfb38", "Разделение файла и multiprocessing"),
}
SIZES = (1_000_000, 10_000_000, 100_000_000)
KEYS = (10, 50, 100, 200, 411)
BLOCKS = (16, 64, 256, 1024, 4096)


def extract(only_first=False):
    for version, (commit, _) in VERSIONS.items():
        folder = WORK / version
        folder.mkdir(parents=True, exist_ok=True)
        lab = "lab1" if version == "lab1" else "lab2"
        for name in (["main.py"] if lab == "lab1" else ["main.py", "stats.py"]):
            result = subprocess.run(
                ["git", "show", f"{commit}:{lab}/{name}"], cwd=ROOT, capture_output=True
            )
            if result.returncode:
                raise SystemExit(f"Нет {commit[:7]} в истории. Выполни git fetch origin lab2-work и проверь, что клон полный.")
            (folder / name).write_bytes(result.stdout)
        if only_first:
            return
    plain = WORK / "plain"
    plain.mkdir(exist_ok=True)
    for name in ["main.py", "stats.py"]:
        source = (WORK / "v1" / name).read_text(encoding="utf-8")
        lines = [line for line in source.splitlines() if not line.strip().startswith("__slots__")]
        (plain / name).write_text("\n".join(lines) + "\n", encoding="utf-8")


def dataset(rows, stations=411):
    path = WORK / f"data_{rows}_{stations}.txt"
    if path.exists():
        return path
    import numpy as np

    print(f"Генерация {rows:,} строк, {stations} станций", flush=True)
    WORK.mkdir(exist_ok=True)
    names = [f"Station{i:03};".encode() for i in range(stations)]
    temps = [f"{i / 10:.1f}\n".encode() for i in range(-500, 501)]
    keys = np.random.default_rng(42)
    values = np.random.default_rng(43)
    tmp = path.with_suffix(".tmp")
    with tmp.open("wb") as file:
        for start in range(0, rows, 100_000):
            n = min(100_000, rows - start)
            ids = keys.integers(stations, size=n).tolist()
            ts = values.integers(len(temps), size=n).tolist()
            file.write(b"".join(names[i] + temps[j] for i, j in zip(ids, ts)))
    tmp.replace(path)
    return path


def verify():
    path = WORK / "sample.txt"
    path.write_bytes("Минск;2.5\nA;-1.0\nÅ;0.0\nA;-2.5\nМинск;3.5\n".encode())
    expected = "A;-2.5;-1.7;-1.0\nÅ;0.0;0.0;0.0\nМинск;2.5;3.0;3.5\n"
    for version in [*VERSIONS, "plain"]:
        cmd = [sys.executable, str(WORK / version / "main.py"), str(path)]
        actual = subprocess.check_output(cmd, encoding="utf-8")
        if actual != expected:
            raise SystemExit(f"Неверный результат {version}\n{actual}")
        print(f"{version} OK")


if __name__ == "__main__":
    extract()
    verify()
