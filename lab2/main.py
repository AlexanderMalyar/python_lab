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