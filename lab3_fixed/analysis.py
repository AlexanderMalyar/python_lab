import pandas as pd
import numpy as np
from pathlib import Path
from inputs import M, versions

raw = Path("raw")
order = list(versions)
cols = ["read", "parse", "update", "print"]


def read(name):
    return pd.read_csv(raw / f"{name}.csv")


def quartiles(data, by, value):
    q = data.groupby(by)[value].quantile([.25, .5, .75]).unstack()
    q.columns = ["low", "median_s", "high"]
    return q


# Одна строка в base соответствует одному запуску
base = pd.concat([pd.read_csv(f) for f in raw.glob("base_*.csv")], ignore_index=True)
base["mln"] = base.rows // M
base["cpu"] = base.user + base.system
base["load"] = base.cpu / base.wall
base["sys_pct"] = 100 * base.system / base.cpu
base["ns"] = base.wall * 1e9 / base.rows
base["MB_s"] = base["size"] / 1e6 / base.wall
by = ["mln", "version"]
group = base.groupby(by)
base["dev"] = 100 * (base.wall / group.wall.transform("median") - 1)

# Одна строка в summary соответствует одной конфигурации
index = pd.MultiIndex.from_product([[1, 10, 100], order], names=by)
summary = quartiles(base, by, "wall").reindex(index)
summary["n"] = group.wall.count()
summary["min_s"] = group.wall.min()
summary["iqr_s"] = summary.high - summary.low
summary["cv_pct"] = 100 * group.wall.std() / group.wall.mean()
summary["ns"] = group.ns.median()
summary["MB_s"] = group.MB_s.median()
summary["cores"] = group.load.mean()
summary["sys_pct"] = group.sys_pct.mean()
summary["MiB"] = group.rss.max()
summary["B_row"] = summary.MiB * 2**20 / group.rows.first()
s = summary.reset_index()
times = s.groupby("mln").median_s
s["step"] = times.shift() / s.median_s
s["total"] = times.transform("first") / s.median_s
corr = base[["wall", "cpu", "system", "rss", "load"]].corr()

ten = base[base.mln == 10]
blocks = pd.concat([ten[ten.version == "bytes"], read("blocks")])
block = quartiles(blocks, "block", "wall")
block["MiB"] = blocks.groupby("block").rss.max()
block[["read", "process"]] = blocks.groupby("block")[["read", "process"]].median()

p = read("phases")
keys = ["version", "run"]
timer = p[p["mode"] == "time"]
timed = timer[timer.rows == 10*M].set_index(keys)[cols]
func = read("functions")
profile = func.groupby(keys + ["phase"]).tottime.sum().unstack()[cols]
shares = {}
for method, table in [("Таймер", timed), ("Профиль", profile)]:
    shares[method] = 100 * table.div(table.sum(axis=1), axis=0)

micro = read("micro")
micro["ns"] = micro.seconds * 1e9 / micro.number
real = pd.concat([ten[ten.version.isin(["list", "class"])], read("plain")])
real["ns"] = real.wall * 1e9 / real.rows
real["kind"] = real.version.replace({"class": "slots"})
methods = micro.groupby("kind")[["ns", "bytes"]].median()
methods["file_ns"] = real.groupby("kind").ns.median()

full = base[(base.mln == 1) & base.version.isin(["list", "bytes"])]
stations = pd.concat([full, read("keys")])
stations["ns"] = stations.wall * 1e9 / stations.rows
cost = stations.groupby(["stations", "version"]).ns.median().unstack()

trace = pd.concat([read("trace_list"), read("trace_pool")]).sort_values(keys + ["t"])
runs = trace.groupby(keys)
trace["load"] = runs.cpu.diff() / runs.t.diff()
trace["smooth"] = runs.load.transform(lambda x: x.rolling(5, min_periods=1).mean())


if __name__ == "__main__":
    fit = []
    for v in order:
        part = s[s.version == v]
        x = part.mln * M
        y = part.median_s
        k, _ = np.polyfit(np.log10(x), np.log10(y), 1)
        _, b = np.polyfit(x, y, 1)
        fit.append([v, k, b])

    tables = {}
    tables["Секунды и скорость"] = summary[["n", "median_s", "min_s", "iqr_s", "cv_pct", "ns", "MB_s"]]
    tables["Ресурсы"] = summary[["cores", "sys_pct", "MiB", "B_row"]]
    tables["Ускорение"] = s.set_index(by)[["step", "total"]]
    tables["Рост времени"] = pd.DataFrame(fit, columns=["version", "k", "b_s"]).set_index("version")
    tables["Корреляции"] = corr
    tables["Блоки, КиБ"] = block
    best = block.loc[block.index > 0, "median_s"].idxmin()
    tables["Разница с лучшим блоком"] = block - block.loc[best]
    phase = timer.groupby(["rows", "version"])[cols].median()
    phase = phase.reindex(pd.MultiIndex.from_product([[M, 10*M], order], names=["rows", "version"]))
    tables["Время фаз, с"] = phase
    tables["Доли фаз, %"] = pd.concat({k: v.groupby(level=0).mean() for k,v in shares.items()},
                                      names=["method", "version"])
    tables["Операция и файл"] = methods
    tables["Станции, нс на строку"] = cost
    tables["Пики по запускам"] = runs[["smooth", "rss"]].max()
    server = pd.read_csv("server.csv")
    if not server.empty:
        pair = server.merge(s[by + ["median_s"]], on=by, validate="1:1")
        pair["ratio"] = pair.server_s / pair.median_s
        tables["Сервер"] = pair.set_index(by)
        print(pair.sort_values("server_s"), pair.sort_values("median_s"))

    with open("tables.md", "w", encoding="utf-8") as file:
        for title, table in tables.items():
            text = table.reset_index().round(5).astype(object)
            text = text.where(text.notna(), "—")
            print("### " + title, file=file)
            print(file=file)
            print(text.to_markdown(index=False, disable_numparse=True), file=file)
            print(file=file)

    print("Самая быстрая версия\n", s.loc[times.idxmin(), by + ["median_s"]])
    print("Лучший шаг\n", s.loc[s.groupby("mln").step.idxmax(), by + ["step"]])
    print("Наибольший CV\n", s.loc[s.cv_pct.idxmax(), by + ["cv_pct"]])
    print("Лучший блок, КиБ", best)
    print("Связи на 10 млн", ten[corr.columns].corr().round(2))
    print("Таймер минус профиль, п.п.")
    print(shares["Таймер"].groupby(level=0).mean() - shares["Профиль"].groupby(level=0).mean())
    print("10 → 411 станций, %\n", 100 * (cost.loc[411] / cost.loc[10] - 1))
    print("Изменения по классам\n", methods.loc[["list", "plain", "slots"]].diff())
    print("Изменения фаз, с\n", phase.groupby(level=0).diff())
    old = pd.Series([36.031, 28.655, 6.389], index=["class", "bytes", "pool"])
    print("Шаги ЛР2 на 100 млн\n", old.shift() / old)