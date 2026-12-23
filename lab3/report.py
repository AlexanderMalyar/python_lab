import json

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import seaborn as sns

from prepare import RESULTS, ROOT, SIZES, VERSIONS

PLOTS = ROOT / "plots"
V = list(VERSIONS)
SMALL, MEDIUM, BIG = SIZES
PHASE = {"read": "Чтение", "parse": "Разбор", "aggregate": "Агрегация", "output": "Вывод"}
colors = ["#24578c", "#128375", "#ce762a", "#87549d"]
text = []


def load(prefix):
    files = sorted(RESULTS.glob(prefix + "*.csv"))
    if not files:
        raise SystemExit(f"Нет данных {prefix}. Сначала выполни uv run python bench.py")
    return pd.concat([pd.read_csv(p) for p in files], ignore_index=True)


def table(df, digits=3):
    data = df.round(digits)
    try:
        text.append(data.to_markdown(index=False, disable_numparse=True))
    except ImportError:
        rows = [data.columns, ["---"] * len(data.columns), *data.astype(str).values]
        text.append("\n".join("| " + " | ".join(row) + " |" for row in rows))


def chart(fig, name, title, caption):
    fig.savefig(PLOTS / f"{name}.png", dpi=150, bbox_inches="tight")
    plt.close(fig)
    text.append(f"### {title}\n\n![{title}](plots/{name}.png)\n\n{caption}")


def spread(series):
    return series.quantile(.75) - series.quantile(.25)


def intervals(ax, groups, value, labels, ylabel):
    y = groups[value].median().reindex(labels)
    low = groups[value].quantile(.25).reindex(labels)
    high = groups[value].quantile(.75).reindex(labels)
    ax.bar([str(x) for x in labels], y, yerr=[y-low, high-y], capsize=5,
           color=[colors[i % 4] for i in range(len(labels))], width=.68)
    ax.set(ylabel=ylabel, ylim=(0, None))


def summary(df):
    df["cpu_s"] = df.user_s + df.sys_s
    df["util"] = df.cpu_s / df.wall_s
    df["sys_pct"] = 100 * df.sys_s / df.cpu_s
    df["ns"] = 1e9 * df.wall_s / df.rows
    df["mb_s"] = df.size_bytes / 1e6 / df.wall_s
    groups = df.groupby(["rows", "version"])
    df["dev"] = 100 * (df.wall_s / groups.wall_s.transform("median") - 1)
    s = groups.agg(t=("wall_s", "median"), minimum=("wall_s", "min"),
                   iqr=("wall_s", spread), cv=("wall_s", lambda x: 100*x.std()/x.mean()),
                   ns=("ns", "median"), speed=("mb_s", "median"), cpu=("util", "mean"),
                   sys=("sys_pct", "mean"), rss=("rss_mb", "max")).reset_index()
    s["bytes"] = s.rss * 2**20 / s.rows
    s["step"] = (s.groupby("rows").t.shift() / s.t).fillna(1)
    s["total"] = s.groupby("rows").t.transform("first") / s.t
    s["M"] = s.rows / 1e6
    text.append("## 1. Время и ресурсы\n\nДля 1 и 10 млн строк выполнено по пять повторов, для 100 млн — три. "
                "Первый запуск каждой серии служит прогревом и в таблицы не входит. "
                "Время включает запуск Python и обёртки. Отрезки на столбцах показывают квартильный интервал Q1–Q3.")
    table(s[["version", "M", "t", "minimum", "iqr", "cv", "ns", "speed", "cpu", "sys", "rss", "bytes"]].rename(
        columns=dict(version="Версия", M="Млн строк", t="Медиана, с", minimum="Мин., с", iqr="IQR, с",
                     cv="CV, %", ns="нс/стр.", speed="МБ/с", cpu="CPU, ядер", sys="sys, %",
                     rss="Пик, МиБ", bytes="Б/стр.")), 4)
    text.append("CV — выборочное стандартное отклонение, делённое на среднее. CPU — среднее (user + sys) / wall. "
                "Доля sys усреднена по запускам. Память на строку равна максимальному RSS, делённому на число строк.")
    fig, axes = plt.subplots(1, 3, figsize=(12, 3.6), layout="constrained")
    for ax, n in zip(axes, SIZES):
        intervals(ax, df[df.rows == n].groupby("version"), "wall_s", V, "Время, с")
        ax.set(title=f"{n/1e6:g} млн строк", xlabel="Версия")
    large = s[s.rows == BIG].set_index("version")
    winner = large.t.idxmin()
    chart(fig, "time", "Время по размерам файла",
          f"На крупнейшем файле быстрее всего {winner} с медианой {large.t.min():.3f} с. "
          f"Для lab1 медиана составила {large.loc['lab1','t']:.3f} с.")
    fig, ax = plt.subplots(figsize=(8, 4))
    for (name, g), color in zip(df.groupby("version"), colors):
        q = g.groupby("rows").wall_s.quantile([.25, .5, .75]).unstack()
        ax.loglog(q.index, q[.5], "o-", label=name, color=color)
        ax.fill_between(q.index, q[.25], q[.75], alpha=.22, color=color)
    ax.set(xlabel="Размер, строк", ylabel="Медиана времени, с")
    ax.legend()
    fit = []
    for name, g in s.groupby("version"):
        k = np.polyfit(np.log10(g.rows), np.log10(g.t), 1)[0]
        intercept = np.polyfit(g.rows, g.t, 1)[1]
        fit.append([name, k, intercept])
    fits = pd.DataFrame(fit, columns=["Версия", "k", "Смещение, с"])
    chart(fig, "growth", "Масштабирование в логарифмических координатах",
          f"Ближе всего к линейному росту {fits.loc[(fits.k-1).abs().idxmin(),'Версия']}. "
          "Наклон k получен в логарифмических координатах, постоянные расходы оценены свободным членом t = a·n + b. "
          "При трёх размерах отрицательное смещение указывает на погрешность линейной модели.")
    table(fits, 4)
    fig, ax = plt.subplots(figsize=(8, 4))
    for (n, g), color in zip(df.groupby("rows"), colors):
        q = g.groupby("version").wall_s.quantile([.25, .5, .75]).unstack().reindex(V)
        y = q.loc["lab1", .5] / q[.5]
        low, high = q.loc["lab1", .25]/q[.75], q.loc["lab1", .75]/q[.25]
        low.loc["lab1"] = high.loc["lab1"] = 1
        ax.plot(V, y, "o-", label=f"{n/1e6:g} млн", color=color)
        ax.fill_between(V, low, high, alpha=.16, color=color)
    ax.set(xlabel="Версия", ylabel="Ускорение относительно lab1, раз")
    ax.axhline(1, color="grey", ls="--")
    ax.legend()
    best = large.step.iloc[1:].idxmax()
    old = pd.Series({"v1": 36.031, "v3": 28.655, "v4": 6.389})
    old_best = (old.shift()/old).idxmax()
    same = "совпадает" if large.step.loc[["v3", "v4"]].idxmax() == old_best else "не совпадает"
    chart(fig, "speedup", "Вклад изменений",
          f"На 100 млн строк самый большой коэффициент шага у {best} ({large.loc[best,'step']:.2f}×). "
          f"Среди общих переходов v1 → v3 и v3 → v4 лидер {same} с ЛР2, где лучшим был переход к {old_best} "
          f"({(old.shift()/old).max():.2f}× по README ЛР2). Полоса показывает границы отношений квартилей.")
    table(s[["M", "version", "step", "total"]].rename(columns={"M":"Млн строк", "version":"Версия",
          "step":"От предыдущей, ×", "total":"От lab1, ×"}))
    fig, ax = plt.subplots(figsize=(9, 4))
    df["size"] = df.rows.map(lambda n: f"{n/1e6:g} млн")
    sns.stripplot(data=df, x="version", y="dev", hue="size", dodge=True, jitter=False, ax=ax, order=V)
    ax.axhline(0, color="grey", ls="--")
    ax.set(xlabel="Версия", ylabel="Отклонение от медианы, %")
    ax.legend(title="Строк")
    noisy = s.loc[s.cv.idxmax()]
    chart(fig, "stability", "Разброс отдельных запусков",
          f"Максимальный CV у {noisy.version} на {noisy.M:g} млн строк ({noisy.cv:.2f} %, IQR {noisy.iqr:.4f} с). "
          "На результат могли повлиять фоновые процессы и колебания частоты CPU, их вклад отдельно не измерялся.")
    corr = df[["wall_s", "cpu_s", "sys_s", "rss_mb", "util"]].corr()
    corr.columns = corr.index = ["wall, с", "CPU, с", "sys, с", "RSS, МиБ", "CPU, ядер"]
    fig, ax = plt.subplots(figsize=(7, 4))
    sns.heatmap(corr, annot=True, fmt=".2f", cmap="vlag", vmin=-1, vmax=1, ax=ax,
                cbar_kws={"label":"Корреляция r"})
    pairs = corr.where(np.triu(np.ones(corr.shape), 1).astype(bool)).stack().dropna()
    weak = pairs.abs().idxmin()
    chart(fig, "correlation", "Корреляции Пирсона по всем запускам",
          f"Самая слабая линейная связь у пары {weak[0]} и {weak[1]} (r = {pairs.loc[weak]:.3f}). "
          "Эти показатели дополняют друг друга, хотя слабая корреляция сама по себе не доказывает независимость.")
    fig, ax = plt.subplots(figsize=(8, 4.5))
    sns.scatterplot(data=df, x="wall_s", y="cpu_s", hue="version", style="size", ax=ax, s=60)
    ax.set(xscale="log", yscale="log", xlabel="Реальное время, с", ylabel="Процессорное время, с")
    for item in ax.get_legend().get_texts():
        item.set_text({"version":"Версия", "size":"Строк"}.get(item.get_text(), item.get_text()))
    chart(fig, "cpu", "Реальное и процессорное время",
          f"Корреляция двух времён равна {corr.iloc[0,1]:.3f}. Для v4 на 100 млн строк отношение CPU к wall "
          f"в среднем равно {large.loc['v4','cpu']:.2f} ядра, поскольку учитываются и рабочие процессы.")
    return s


def variants(s):
    data = load("blocks_")
    groups = data.groupby("param")
    b = groups[["wall_s", "reading", "processing", "batches"]].median()
    b["rss_mb"] = groups.rss_mb.max()
    ref = s[(s.version == "v3") & (s.rows == MEDIUM)].iloc[0]
    best, light = b.wall_s.idxmin(), b.rss_mb.idxmin()
    text.append("## 2. Чтение блоками на 10 млн строк")
    fig, axes = plt.subplots(1, 2, figsize=(10, 4), layout="constrained")
    for ax, metric, ylabel in zip(axes, ["wall_s", "rss_mb"], ["Время, с", "Пик RSS, МиБ"]):
        intervals(ax, groups, metric, b.index, ylabel)
        ax.set_xlabel("Ориентир readlines, КиБ")
    axes[0].axhline(ref.t, ls="--", color="black", label="Построчно, v3")
    axes[0].legend()
    chart(fig, "blocks", "Время и память при разном размере блока",
          f"Лучшая медиана среди блоков у {best} КиБ ({b.wall_s.min():.3f} с против {ref.t:.3f} с у v3). "
          f"Пиковая память этого варианта {b.loc[best,'rss_mb']:.1f} МиБ, минимальный пик у {light} КиБ "
          f"({b.rss_mb.min():.1f} МиБ), у построчного чтения {ref.rss:.1f} МиБ.")
    table(b.reset_index().rename(columns=dict(param="КиБ", wall_s="Всего, с", reading="Чтение, с",
          processing="Обработка, с", batches="Блоков", rss_mb="Макс. МиБ")))
    for k, row in b.drop(best).iterrows():
        diff = row - b.loc[best]
        if max(diff.reading, diff.processing) <= 0:
            reason = "фазы не объясняют разницу, возможен шум запуска"
        elif diff.reading > diff.processing:
            cause = "больше вызовов readlines" if k < best else "возможны затраты на выделение крупных списков"
            reason = f"чтение дольше на {diff.reading:.4f} с, {cause}"
        else:
            reason = f"обработка дольше на {diff.processing:.4f} с, возможны эффекты кэша и фоновой нагрузки"
        text.append(f"- {k} КиБ проигрывает лучшему блоку {diff.wall_s:.4f} с. Измерения фаз показывают, что {reason}.")
    text.append("При чтении блоками создаётся список строк. В построчной v3 этот промежуточный список отсутствует. "
                "Различия в пределах разброса требуют осторожности при выборе параметра.")
    return best, ref.t / b.wall_s.min()


def phases():
    text.append("## 3. Фазы и профили\n\nВ инструментированных копиях строки обрабатываются пакетами, "
                "чтобы не вызывать таймер для каждой строки. В v4 времена работников суммируются, слияние входит "
                "в агрегацию. Это объём работы процессов, поэтому сумма может превышать реальное время. "
                "Создание пула и ожидание вне фаз. Для профиля каждая фаза отдельно выполняется под cProfile.")
    data = load("phase_")
    keys = list(PHASE)
    times = data.groupby(["rows", "version"])[keys].median()
    report = times.reset_index()
    report["rows"] = report["rows"] / 1e6
    table(report.rename(columns={"version":"Версия", "rows":"Млн строк", **{k:v+", с" for k,v in PHASE.items()}}), 6)
    perf = data[data.rows == MEDIUM].set_index(["version", "run"])[keys]
    prof = load("functions_")
    by_phase = prof.groupby(["version", "run", "phase"]).tottime.sum().unstack()[keys]
    fig, axes = plt.subplots(1, 2, figsize=(10, 4), sharey=True)
    shares = []
    for ax, source, title in zip(axes, [perf, by_phase], ["perf_counter", "cProfile"]):
        fractions = source.div(source.sum(axis=1), axis=0) * 100
        grouped = fractions.groupby(level=0)
        mean = grouped.mean().reindex(V)
        shares.append(mean)
        bottom = np.zeros(len(V))
        for key, color in zip(keys, colors):
            ax.bar(V, mean[key], bottom=bottom, color=color, label=PHASE[key])
            bottom += mean[key].to_numpy()
            if key != keys[-1]:
                bounds = fractions[keys[:keys.index(key)+1]].sum(axis=1).groupby(level=0)
                ax.vlines(V, bounds.min().reindex(V), bounds.max().reindex(V), color="black", lw=1.5)
        ax.set(title=title, xlabel="Версия", ylim=(0, 100))
    axes[0].set_ylabel("Средняя доля фазы, %")
    fig.legend(*axes[0].get_legend_handles_labels(), loc="lower center", ncol=4)
    fig.subplots_adjust(bottom=.24)
    gap = (shares[0]-shares[1]).abs()
    equal = (shares[0].idxmax(axis=1) == shares[1].idxmax(axis=1)).sum()
    chart(fig, "phases", "Доли фаз на 10 млн строк",
          f"Наиболее затратная фаза совпала в {equal} из {len(V)} версий. Максимальная разница долей — "
          f"{gap.to_numpy().max():.2f} п.п., поскольку cProfile добавляет расходы на вызовы функций. "
          "Чёрные линии показывают диапазон положения границ между фазами по запускам.")
    table(pd.concat([frame.rename(columns={k:v+", %" for k,v in PHASE.items()}).assign(Метод=label) for frame, label in
                     zip(shares, ["Таймер", "Профиль"])]).rename_axis("Версия").reset_index(), 2)
    diff = times.loc[MEDIUM].diff()
    for previous, version in zip(V, V[1:]):
        row = diff.loc[version]
        if row.min() < 0:
            note = f"сильнее всего сократилась фаза «{PHASE[row.idxmin()]}» на {-row.min():.4f} с"
        else:
            note = "суммарное время ни одной фазы не уменьшилось"
        text.append(f"- {previous} → {version} на 10 млн строк — {note}.")
    text.append("Для v4 сокращение wall возможно и при росте суммы времён фаз, поскольку работники выполняются одновременно.")
    text.append("### Профиль исходных функций на 10 млн строк\n\nОтдельная серия cProfile запускает main каждой исходной "
                "версии. У v4 для таблицы взяты рабочие процессы, поскольку главный в основном ожидает их. "
                "Профили обоих типов процессов находятся в rawprof_v4.csv. Доли получены из собственного времени функций.")
    raw = load("rawprof_")
    raw = raw[(raw.version != "v4") | (raw.phase == "worker")]
    totals = raw.groupby(["version", "run", "func"]).tottime.sum().reset_index()
    totals["pct"] = 100 * totals.tottime / totals.groupby(["version", "run"]).tottime.transform("sum")
    top = totals.groupby(["version", "func"]).pct.median().reset_index().sort_values("pct", ascending=False)
    top = top.groupby("version").head(3).sort_values(["version","pct"], ascending=[True, False])
    top["func"] = top.func.str.strip("<>")
    table(top.rename(columns={"version":"Версия","func":"Функция","pct":"Медиана доли tottime, %"}), 2)


def classes(base):
    text.append("## 4. Хранение статистики\n\nВ timeit каждый повтор содержит миллион обновлений. "
                "В полном запуске plain получена из v1 удалением одной строки с __slots__. "
                "При переходе от списка к классу в программе меняется также способ поиска станции и обновления полей.")
    micro = load("micro")
    micro["ns"] = 1e9 * micro.seconds / micro.number
    real = pd.concat([base[(base.rows == MEDIUM) & base.version.isin(["lab1","v1"])], load("classes_")])
    real["method"] = real.version.map({"lab1":"list","plain":"plain","v1":"slots"})
    real["ns"] = 1e9 * real.wall_s / real.rows
    fig, axes = plt.subplots(1, 2, figsize=(10, 4), layout="constrained")
    medians = []
    for ax, frame, title, labels in zip(axes, [micro, real], ["timeit", "Файл, 10 млн строк"],
                                        [["list","dict","plain","slots"], ["list","plain","slots"]]):
        groups = frame.groupby("method")
        intervals(ax, groups, "ns", labels, "нс на обновление" if title == "timeit" else "нс на строку")
        ax.set(title=title, xlabel="Хранение статистики")
        medians.append(groups.ns.median())
    notes = []
    for a, b, label in [("list","plain","Класс вместо списка"),("plain","slots","Добавление __slots__")]:
        x, y = [m[b]-m[a] for m in medians]
        match = "совпадает" if np.sign(x) == np.sign(y) else "различается"
        notes.append(f"{label} даёт {x:+.2f} нс в timeit и {y:+.2f} нс на строку в программе, знак изменения {match}.")
    chart(fig, "classes", "Цена обновления статистики", " ".join(notes) + " Минус означает экономию времени.")
    table(pd.DataFrame({"timeit, нс":medians[0], "Файл, нс/стр.":medians[1]}).round(2).astype(object).fillna("—")
          .rename_axis("Способ").reset_index())


def stations(base):
    text.append("## 5. Число станций")
    full = base[(base.rows == SMALL) & base.version.isin(["lab1", "v3"])].copy()
    full["param"] = 411
    df = pd.concat([load("stations_"), full], ignore_index=True)
    df["ns"] = 1e9 * df.wall_s / df.rows
    g = sns.relplot(data=df, x="param", y="ns", col="version", hue="version", kind="line",
                    estimator="median", errorbar=("pi", 50), marker="o", legend=False, height=3.7, aspect=1.25)
    g.set_axis_labels("Число станций, шт.", "Время, нс/стр.")
    g.set_titles("{col_name} · 1 млн строк")
    med = df.groupby(["param","version"]).ns.median().unstack()
    pct = 100 * (med.loc[411] / med.loc[10] - 1)
    match = "совпало" if np.sign(pct.lab1) == np.sign(pct.v3) else "различается"
    chart(g.figure, "keys", "Влияние размера словаря",
          f"При переходе от 10 к 411 ключам изменение времени у lab1 составило {pct.lab1:+.2f} %, "
          f"у v3 {pct.v3:+.2f} %. Направление изменения {match}, разница эффектов {abs(pct.lab1-pct.v3):.2f} п.п. "
          "Полосы показывают Q1–Q3, длина названий и последовательность температур одинаковы.")
    table(med.rename_axis("Станций").reset_index().rename(columns={"lab1":"lab1, нс/стр.", "v3":"v3, нс/стр."}), 2)


def resources():
    text.append("## 6. Ресурсы на 10 млн строк")
    trace = load("trace_").sort_values(["version", "run", "t"])
    groups = trace.groupby(["version","run"])
    trace["util"] = groups.cpu_s.diff() / groups.t.diff()
    trace["smooth"] = groups.util.transform(lambda s: s.rolling(5, min_periods=1).mean())
    fig, axes = plt.subplots(2, 2, figsize=(10, 6), sharex="col", layout="constrained")
    for j, (version, part) in enumerate(trace.groupby("version")):
        for i, (metric, ylabel) in enumerate([("smooth","Загрузка CPU, ядер"), ("rss_mb","RSS, МиБ")]):
            ax = axes[i,j]
            for _, run in part.groupby("run"):
                ax.plot(run.t, run[metric], color=colors[j], alpha=.55, lw=1.2)
            ax.set(ylabel=ylabel, ylim=(0, None))
            if i:
                ax.set_xlabel("Время от запуска, с")
            else:
                ax.set_title(version)
    peak = trace.groupby("version")[["smooth", "rss_mb"]].max()
    chart(fig, "resources", "Пять запусков первой и последней версий",
          f"Максимум сглаженной загрузки CPU составил {peak.smooth.lab1:.2f} ядра для lab1 и {peak.smooth.v4:.2f} для v4. "
          f"Максимумы наблюдаемой памяти — {peak.rss_mb.lab1:.1f} и {peak.rss_mb.v4:.1f} МиБ соответственно. "
          "Отсчёты примерно через 25 мс суммируют RSS процессов, включая общие страницы, CPU сглажен по пяти точкам.")


def server(s):
    text.append("## Сравнение с сервером проверки")
    data = pd.read_csv(ROOT / "server.csv", skipinitialspace=True)
    if data.empty:
        text.append("Данные сервера пока не внесены. Сравнение времени и порядка версий требует результатов проверки.")
        print("Для сравнения с сервером заполни server.csv и повтори запуск report.py.")
        return
    if "v4" not in data.version.values:
        raise SystemExit("Для сравнения нужна строка v4 в server.csv")
    if not data.version.isin(V).all() or not (data.seconds > 0).all() or not (data.rows > 0).all():
        raise SystemExit("Проверь server.csv. Названия версий lab1, v1, v3, v4. Время в секундах через точку.")
    for rows, group in data.groupby("rows"):
        srv = group.groupby("version").seconds.median()
        local = s[s.rows == rows].set_index("version").t
        if local.empty:
            local = s[s.rows == BIG].set_index("version").t
            text.append(f"Сервер обрабатывал {rows:,} строк, локально взят файл {BIG:,}. "
                        "Сравнение выполняется по наносекундам на строку, размеры и накладные расходы различаются.")
            n = BIG
        else:
            n = rows
            text.append(f"Объём на обеих машинах — {rows:,} строк.")
        paired = local.loc[srv.index]
        table(pd.DataFrame({"Локально, с":paired, "Сервер, с":srv, "Локально, нс/стр.":paired*1e9/n,
                            "Сервер, нс/стр.":srv*1e9/rows, "Сервер / локально на строку":srv*n/(paired*rows)})
              .rename_axis("Версия").reset_index(), 4)
        if len(srv) > 1:
            same = "совпадает" if paired.rank().equals(srv.rank()) else "различается"
            text.append(f"Порядок общих версий {same}. Локально от быстрой к медленной — "
                        f"{' → '.join(paired.sort_values().index)}, на сервере — {' → '.join(srv.sort_values().index)}.")
        else:
            text.append("Для этого размера есть только одна серверная версия, проверить порядок версий невозможно.")
    text.append("Возможные причины различий — число доступных ядер, частота CPU, запуск процессов, кэш ОС и состав данных.")


def main():
    if not (RESULTS / "machine.json").exists():
        raise SystemExit("Сначала выполни uv run python bench.py")
    counts = {"base_":12, "blocks_":5, "phase_":8, "profile_":4, "functions_":4, "original_":4,
              "rawprof_":4, "classes_":1, "micro":1, "stations_":8, "trace_":2}
    for prefix, expected in counts.items():
        if len(list(RESULTS.glob(prefix + "*.csv"))) != expected:
            raise SystemExit(f"Серия {prefix} не завершена. Продолжи командой uv run python bench.py")
    sns.set_theme(style="whitegrid", palette=colors, font_scale=.92)
    PLOTS.mkdir(exist_ok=True)
    m = json.loads((RESULTS / "machine.json").read_text(encoding="utf-8"))
    text.append("# Лабораторная работа №3\n\nИсследование производительности решений задачи «Миллиард строк».")
    text.append(f"**Машина** — {m['cpu']}, физических ядер {m['cores']}, логических процессоров {m['threads']}, "
                f"ОЗУ {m['ram']:.1f} ГиБ. ОС {m['os']}. Python {m['python']}.")
    text.append("## Версии и условия")
    table(pd.DataFrame([[v, h[:12], desc] for v,(h,desc) in VERSIONS.items()],
                       columns=["Версия","Коммит","Изменение"]))
    text.append("Данные синтетические. Для основной серии используются 411 станций и температуры от −50,0 до +50,0 °C "
                "с шагом 0,1. Генератор фиксирует начальные значения 42 и 43 для ключей и температур. "
                "У всех версий проверен вывод на контрольном примере с UTF-8. "
                "При опросе дочерних процессов используются их последние доступные счётчики, поэтому короткие пики могут быть пропущены.")
    base = load("base_")
    s = summary(base)
    hint, ratio = variants(s)
    phases()
    classes(base)
    stations(base)
    resources()
    server(s)
    text.append("## Итоги")
    large = s[s.rows == BIG].set_index("version")
    gains = large.step.iloc[1:]
    bad = gains[gains <= 1]
    result = ", ".join(f"{k} ({v:.2f}×)" for k,v in bad.items()) or "таких переходов нет"
    text.append(f"На 100 млн строк самый высокий коэффициент перехода к {gains.idxmax()} ({gains.max():.2f}×). "
                f"Итоговая v4 относительно lab1 даёт {large.loc['v4','total']:.2f}×. "
                f"Переходы без выигрыша по медиане — {result}.")
    status = "быстрее" if ratio > 1 else "не быстрее"
    text.append(f"На 10 млн строк лучший вариант блоков ({hint} КиБ) {status} построчной версии v3 "
                f"(отношение времени v3 ко времени варианта {ratio:.3f}×). При выборе нужно учитывать и пиковый RSS.")
    text.append("## Воспроизведение\n\nИз каталога lab3 выполнить `uv sync` и `uv run python report.py`. "
                "Достаточно сохранённых CSV и описания машины в results, исходные файлы измерений не нужны. "
                "Для повтора одной конфигурации выполнить `uv run python bench.py --repeat` в полном клоне с историей lab1.")
    (ROOT / "README.md").write_text("\n\n".join(text) + "\n", encoding="utf-8")
    print("Готово.")


if __name__ == "__main__":
    main()
