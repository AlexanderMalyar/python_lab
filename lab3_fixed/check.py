"""Локальная версия проверки из курса 57459N/Python-2026.
https://github.com/57459N/Python-2026/blob/fea19aa86ce77e14e96c586c8c4ebeddfcc30e7e/lab1/data/check.py
Запуск: python check.py expected.out [actual.out]
Если второго файла нет, ответ читается из stdin в UTF-8.
"""
import math
import sys
from pathlib import Path


def parse(text):
    stations = {}
    for number, line in enumerate(text.splitlines(), 1):
        if not line:
            continue
        parts = line.rsplit(";", 3)
        if len(parts) != 4 or not parts[0].strip():
            raise ValueError(f"Строка {number}. Нужны название, min, mean и max через ;")
        name = parts[0]
        if name in stations:
            raise ValueError(f"Строка {number}. Повтор станции {name!r}")
        try:
            values = tuple(float(x) for x in parts[1:])
        except ValueError:
            raise ValueError(f"Строка {number}. Проверь числа в {line!r}") from None
        if not all(math.isfinite(x) for x in values):
            raise ValueError(f"Строка {number}. Недопустимы NaN и inf")
        stations[name] = values
    if list(stations) != sorted(stations):
        raise ValueError("Нарушена сортировка по названию станции")
    return stations


def main():
    if len(sys.argv) not in (2, 3):
        print(__doc__, file=sys.stderr)
        return 2
    try:
        expected = parse(Path(sys.argv[1]).read_text(encoding="utf-8-sig"))
    except (OSError, ValueError) as error:
        print("Ошибка эталона:", error, file=sys.stderr)
        return 2
    try:
        if len(sys.argv) == 3:
            text = Path(sys.argv[2]).read_text(encoding="utf-8-sig")
        else:
            text = sys.stdin.buffer.read().decode("utf-8-sig")
        actual = parse(text)
    except OSError as error:
        print("Не удалось открыть ответ:", error, file=sys.stderr)
        return 2
    except ValueError as error:
        print("FAIL:", error)
        return 1

    errors = []
    for name in expected.keys() - actual.keys():
        errors.append(f"Пропущена станция {name!r}")
    for name in actual.keys() - expected.keys():
        errors.append(f"Лишняя станция {name!r}")
    for name in expected.keys() & actual.keys():
        low, mean, high = expected[name]
        a, b, c = actual[name]
        if a != low or c != high or abs(b - mean) > 0.1 + 1e-9:
            errors.append(f"{name}: ожидалось {expected[name]}, получено {actual[name]}")
    if errors:
        print("FAIL. Ошибок:", len(errors))
        for error in sorted(errors)[:20]:
            print(error)
        return 1
    print("OK" if actual == expected else "OK (разница mean в пределах допуска)")
    return 0


if __name__ == "__main__":
    sys.exit(main())