from pathlib import Path
import numpy as np
import pandas as pd
from inputs import M, versions

order = list(versions)
cols = ["read", "parse", "update", "print"]
raw = Path("raw")


def read(name):
    return pd.read_csv(raw / f"{name}.csv")


def quartiles(df, by, value):
    q = df.groupby(by)[value].quantile([.25, .5, .75]).unstack()
    q.columns = ["q1", "median", "q3"]
    return q


def stability(df, by, value):
    g = df.sort_values("run").groupby(by)[value]
    t = g.agg(["count", "first", "last", "median"])
    t["cv_pct"] = 100 * g.std() / g.mean()
    t["change_pct"] = 100 * (t["last"] / t["first"] - 1)
    return t


# Основная серия остаётся целой. Все повторные серии считаются отдельно.
base = pd.concat([pd.read_csv(p) for p in sorted(raw.glob("base_*.csv"))],
                 ignore_index=True)
assert len(base) == 52
base["mln"] = base.rows // M
base["cpu"] = base.user + base.system
base["load"] = base.cpu / base.wall
base["sys_pct"] = 100 * base.system / base.cpu.replace(0, np.nan)
base["ns"] = 1e9 * base.wall / base.rows
base["MB_s"] = base["size"] / 1e6 / base.wall
by = ["mln", "version"]
g = base.groupby(by)
base["dev"] = 100 * (base.wall / g.wall.transform("median") - 1)
index = pd.MultiIndex.from_product([[1, 10, 100], order], names=by)
s = quartiles(base, by, "wall").reindex(index)
s["n"] = g.size()
s["min_s"] = g.wall.min()
s["iqr_s"] = s.q3 - s.q1
s["cv_pct"] = 100 * g.wall.std() / g.wall.mean()
s["ns"] = g.ns.median()
s["MB_s"] = g.MB_s.median()
s["cores"] = g.load.mean()
s["sys_pct"] = g.sys_pct.mean()
s["cpu_s"] = g.cpu.median()
s["MiB"] = g.rss.max()
s["B_row"] = s.MiB * 2**20 / g.rows.first()
times = s.groupby(level="mln")["median"]
s["step"] = times.shift() / s["median"]
s["total"] = times.transform("first") / s["median"]
costs = s[["median", "cpu_s", "MiB"]]
ratio = costs.xs("pool", level=1) / costs.xs("bytes", level=1).replace(0, np.nan)
ratio = ratio.where(ratio > 0)

keys = read("again_keys")
assert len(keys) == 120
assert (keys.groupby(["version", "stations"]).size() == 10).all()
control = keys[keys.stations == 411]
assert set(control.version) == set(order)
stations = keys[keys.version.isin(["list", "bytes"])].copy()
stations["ns"] = stations.wall * 1e9 / stations.rows
sens = quartiles(stations, ["version", "stations"], "ns")
reference = sens.groupby(level=0)["median"].transform("first")
relative = 100 * (sens.div(reference, axis=0) - 1)

# В исходной серии менялся только размер блока.
full = read("blocks")
blocks = quartiles(full, "block", "wall")
blocks["peak_MiB"] = full.groupby("block").rss.max()
blocks["read_s"] = full.groupby("block")["read"].median()
blocks["process_s"] = full.groupby("block")["process"].median()
best = blocks["median"].idxmin()

micro = read("micro")
micro["ns"] = 1e9 * micro.seconds / micro.number
two = base[(base.mln == 10) & base.version.isin(["list", "class"])]
real = pd.concat([two, read("plain")], ignore_index=True)
real["ns"] = 1e9 * real.wall / real.rows
real["kind"] = real.version.replace({"class": "slots"})
methods = micro.groupby("kind")[["ns", "bytes"]].median()
methods["file_ns"] = real.groupby("kind").ns.median()

p = read("phases")
timer = p[p["mode"] == "time"]
phase_index = pd.MultiIndex.from_product([[M, 10*M], order], names=["rows", "version"])
phase = timer.groupby(["rows", "version"])[cols].median().reindex(phase_index)
ids = ["version", "run"]
timed = timer[timer.rows == 10*M].set_index(ids)[cols]
func = read("functions")
profile = func.groupby(ids + ["phase"]).tottime.sum().unstack()[cols]
shares = {}
for name, d in [("Таймер", timed), ("Профиль", profile)]:
    pct = 100 * d.div(d.sum(axis=1), axis=0)
    shares[name] = pct.groupby(level=0).mean().loc[order]

trace = pd.concat([read("trace_list"), read("trace_pool")])
trace = trace.sort_values(ids + ["t"])
curves = {}
for v in ["list", "pool"]:
    part = base[(base.mln == 10) & (base.version == v)]
    r = (part.wall - part.wall.median()).abs().idxmin()
    run = part.loc[r, "run"]
    t = trace[(trace.version == v) & (trace.run == run)].copy()
    # Реальное время между отсчётами. Первые точки оставляем без оценки CPU.
    lag = min(6, len(t) - 1)
    assert lag > 0
    t["dt"] = t.t.diff(lag)
    t["cores"] = t.cpu.diff(lag) / t.dt
    curves[v] = t


if __name__ == "__main__":
    tables = {}
    tables["Время в секундах и скорость"] = s[["n", "median", "min_s", "iqr_s", "cv_pct", "ns", "MB_s"]]
    tables["Ресурсы"] = s[["cores", "sys_pct", "cpu_s", "MiB", "B_row"]]
    tables["Ускорение к предыдущей и первой"] = s[["step", "total"]]
    tables["Отношение pool к bytes"] = ratio
    fits = []
    for v in order:
        x = np.array([1, 10, 100]) * M
        y = s.xs(v, level=1)["median"]
        k, _ = np.polyfit(np.log(x), np.log(y), 1)
        _, overhead = np.polyfit(x, y, 1)
        fits.append([v, k, overhead])
    tables["Рост времени"] = pd.DataFrame(fits, columns=["version", "k", "b_s"]).set_index("version")
    metrics = ["wall", "cpu", "system", "rss", "load"]
    tables["Корреляции всех запусков"] = base[metrics].corr()
    tables["Корреляции по размеру"] = base.groupby("mln")[metrics].corr()
    tables["Проверка по порядку запусков"] = stability(base, by, "wall")
    small = stability(base[base.mln == 1], "version", "wall")
    new = stability(control, "version", "wall")
    comparison = pd.concat({"исходная": small, "повтор": new}, names=["series"])
    tables["Контроль 1 млн"] = comparison
    print(comparison[["median", "cv_pct"]].round(4))
    tables["Ускорение bytes к pool"] = (1 / ratio["median"]).rename("speedup").to_frame()
    tables["Чтение 10 млн"] = blocks
    tables["Отличия от лучшего блока"] = blocks[["median", "read_s", "process_s", "peak_MiB"]] - blocks.loc[best, ["median", "read_s", "process_s", "peak_MiB"]]
    tables["Микротест и файл"] = methods
    tables["Изменения list → plain → slots"] = methods.loc[["list", "plain", "slots"]].diff()
    tables["Стабильность микротеста, нс"] = stability(micro, "kind", "ns")
    tables["Память slots к plain, % изменения"] = pd.DataFrame({
        "change_pct": [100*(methods.loc["slots", "bytes"]/methods.loc["plain", "bytes"] - 1)]
    }, index=["slots"])
    tables["Станции, нс на строку"] = sens
    tables["Станции относительно 10, проценты"] = relative
    tables["Порядок замеров станций, с"] = stability(stations, ["version", "stations"], "wall")
    old_keys = read("keys")
    old_keys["series"] = "исходная"
    both = pd.concat([old_keys, stations.assign(series="повтор")])
    groups = ["series", "version", "stations"]
    first = both[both.run == 1].set_index(groups).wall
    later = both[both.run > 1].groupby(groups).wall.median()
    tables["Первый замер к медиане остальных, %"] = (100*(first/later - 1)).rename("change_pct").to_frame()
    tables["Фазы таймера, с"] = phase
    tables["Разность с предыдущей версией, с"] = phase.groupby(level=0).diff()
    tables["Средние доли фаз, проценты"] = pd.concat(shares, names=["method"])
    tables["Таймер минус профиль, п.п."] = shares["Таймер"] - shares["Профиль"]
    tables["Стабильность таймера 10 млн, с"] = stability(
        timer[timer.rows == 10*M], "version", "wall")
    repl = func[func.func.str.contains("replace", regex=False, na=False)]
    tables["Вызовы replace за запуск"] = repl.groupby(ids)[["ncalls"]].sum()
    points = pd.concat(curves.values())
    tables["Показанные запуски"] = points.groupby(ids).agg(
        window_s=("dt", "median"), peak_load=("cores", "max"), peak_MiB=("rss", "max"))
    old = pd.Series([36.031, 28.655, 6.389], index=["class", "bytes", "pool"])
    tables["Шаги ЛР2 на 100 млн"] = (old.shift() / old).rename("step").to_frame().rename_axis("version")
    server = pd.read_csv("server.csv")
    if not server.empty:
        assert server.mln.isin([1, 10, 100]).all() and server.version.isin(order).all()
        assert (server.server_s > 0).all() and np.isfinite(server.server_s).all()
        pair = server.merge(s.reset_index()[by + ["median"]], on=by, validate="1:1")
        pair["server_to_local"] = pair.server_s / pair["median"]
        tables["Сервер"] = pair.set_index(by)
    if "pool" not in set(server.version):
        print("Для сдачи ещё нужно подтверждённое серверное время pool")
    with open("tables.md", "w", encoding="utf-8") as file:
        for title, table in tables.items():
            text = table.reset_index().round(5).astype(object)
            text = text.where(text.notna(), "—")
            if file.tell():
                print(file=file)
            print("### " + title, file=file)
            print(file=file)
            print(text.to_markdown(index=False, disable_numparse=True), file=file)
    print("Самый быстрый блок, КиБ", best)
    print("Максимум CV", s.cv_pct.idxmax(), round(s.cv_pct.max(), 2))
    print("Лучший шаг по размерам", s.groupby(level=0).step.idxmax().to_list())
    print("Таблиц сохранено", len(tables))