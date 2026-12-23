import sys
from time import perf_counter
from prepare import WORK

sys.path.insert(0, str(WORK / "v3"))
from stats import StationStats


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    stats = {}
    parsed = {}
    hint = int(sys.argv[2]) * 1024
    reading = processing = 0.0
    batches = 0
    with open(sys.argv[1], "rb") as file:
        while True:
            start = perf_counter()
            lines = file.readlines(hint)
            reading += perf_counter() - start
            if not lines:
                break
            batches += 1
            start = perf_counter()
            for line in lines:
                station, temp = line.split(b";")
                value = parsed.get(temp)
                if value is None:
                    value = parsed[temp] = int(temp.replace(b".", b""))
                s = stats.get(station)
                if s is None:
                    s = stats[station] = StationStats()
                s.update(value)
            processing += perf_counter() - start
    result = {name.decode("utf-8"): s for name, s in stats.items()}
    for station in sorted(result):
        print(f"{station};{result[station]!r}")
    print(reading, processing, batches, file=sys.stderr)


if __name__ == "__main__":
    main()
