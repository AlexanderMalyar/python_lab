import sys
from pathlib import Path
import os
from multiprocessing import Pool

from stats import StationStats


def input_check() -> Path:
    if len(sys.argv) < 2:
        sys.stderr.write("Ошибка: не указан путь к файлу\n")
        sys.exit(1)
    file_path = Path(sys.argv[1])
    if not file_path.exists():
        sys.stderr.write(f"Ошибка: файл {file_path} не найден\n")
        sys.exit(1)
    return file_path

def split_chunks(path: Path, parts: int) -> list[tuple[int, int]]:
    size = path.stat().st_size
    bounds = [0]
    with open(path, "rb") as f:
        for i in range(1, parts):
            f.seek(size * i // parts)
            f.readline()
            bounds.append(f.tell())
    bounds.append(size)
    return [(a, b) for a, b in zip(bounds, bounds[1:]) if a < b]

def process_chunk(args: tuple[str, int, int]) -> dict[bytes, StationStats]:
    path, start, end = args
    stats: dict[bytes, StationStats] = {}
    parsed: dict[bytes, float] = {}
    with open(path, "rb") as f:
        f.seek(start)
        remaining = end - start
        for line in f:
            remaining -= len(line)
            station, temp = line.split(b";")
            value = parsed.get(temp)
            if value is None:
                value = parsed[temp] = float(temp)
            s = stats.get(station)                 
            if s is None:                          
                s = stats[station] = StationStats()
            s.update(value)
            if remaining <= 0:
                break
    return stats



def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    file_path = input_check()
    process_count = os.cpu_count() or 1
    chunks = split_chunks(file_path, process_count)
    args = [(str(file_path), a, b) for a, b in chunks]
    result: dict[bytes, StationStats] = {}
    with Pool(process_count) as pool:
        for part in pool.imap_unordered(process_chunk, args):
            for station, s in part.items():
                if station in result:
                    result[station].merge(s)
                else:
                    result[station] = s
    end_result = {name.decode("utf-8"): s for name, s in result.items()}
    for station in sorted(result):
        print(f"{station};{result[station]!r}")

if __name__ == "__main__":
    main()