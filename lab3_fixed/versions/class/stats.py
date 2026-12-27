import math

class StationStats:
    __slots__ = ("_min", "_max", "_total", "_count")

    def __init__(self) -> None:
        self._min = math.inf
        self._max = -math.inf
        self._total = 0.0
        self._count = 0

    def update(self, value: float) -> None:
        if value < self._min:
            self._min = value
        if value > self._max:
            self._max = value
        self._total += value
        self._count += 1

    def merge(self, other: "StationStats") -> None:
        if other._min < self._min:
            self._min = other._min
        if other._max > self._max:
            self._max = other._max
        self._total += other._total
        self._count += other._count

    @property
    def min(self) -> float:
        return self._min

    @property
    def max(self) -> float:
        return self._max

    @property
    def count(self) -> int:
        return self._count

    @property
    def mean(self) -> float:
        return self._total / self._count

    def __repr__(self) -> str:
        rounded_mean = math.floor(10 * self.mean + 0.5) / 10
        return f"{self._min:.1f};{rounded_mean:.1f};{self._max:.1f}"