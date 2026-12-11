import sys
from pathlib import Path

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


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    file_path = input_check()
    stats: dict[str, StationStats] = {}
    with open(file_path, "r", encoding = "utf-8") as f:
        for line in f:
            station, temp_str = line.strip().split(";")
            s = stats.get(station)
            if s is None:
                s = stats[station] = StationStats()
            s.update(float(temp_str))
    for station in sorted(stats):
        print(f"{station};{stats[station]!r}")

if __name__ == "__main__":
    main()