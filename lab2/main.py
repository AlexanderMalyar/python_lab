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
    stats: dict[bytes, StationStats] = {}
    parsed: dict[bytes, int] = {}
    with open(file_path, "rb") as f:
        for line in f:
            station, temp = line.split(b";")
            value = parsed.get(temp)
            if value is None:
                value = parsed[temp] = int(temp.replace(b".", b""))
            s = stats.get(station)
            if s is None:
                s = stats[station] = StationStats()
            s.update(value)
    result = {name.decode("utf-8"): s for name, s in stats.items()}
    for station in sorted(result):
        print(f"{station};{result[station]!r}")

if __name__ == "__main__":
    main()