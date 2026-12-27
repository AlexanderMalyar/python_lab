from pathlib import Path
import matplotlib.pyplot as plt
import seaborn as sns
import numpy as np
import analysis as a

Path("plots").mkdir(exist_ok=True)
plt.rcParams.update({"font.size": 12, "axes.spines.top": False, "axes.spines.right": False})
blue = "#176992"
red = "#b54a21"


def save(fig, name):
    fig.savefig(f"plots/{name}.png", dpi=160, bbox_inches="tight")
    plt.close(fig)


# 1. Время на одном размере
q = a.summary.loc[10].sort_values("median_s")
fig, ax = plt.subplots(figsize=(8, 3.5))
y = q.median_s
ax.barh(q.index, y, xerr=[y-q.low, q.high-y], capsize=5,
        color=[red, blue, blue, blue], height=.58)
for i, row in enumerate(q.itertuples()):
    ax.text(row.high + .025*q.high.max(), i, f"{row.median_s:.2f}", va="center")
ax.set(xlim=(0, 1.25*q.high.max()), xlabel="Время, с", ylabel="Версия",
       title="Какая версия быстрее на 10 млн строк?")
ax.invert_yaxis()
save(fig, "time")

# 2. Насколько стабильны запуски
np.random.seed(42)
g = sns.catplot(data=a.base, y="version", x="dev", col="mln", kind="strip",
                order=a.order, col_order=[1, 10, 100], jitter=.12, size=7,
                height=3.3, aspect=1, color=blue)
g.set_titles("{col_name} млн строк")
g.set_axis_labels("Отклонение, %", "Версия")
for ax in g.axes.flat:
    ax.axvline(0, color="gray", ls="--", zorder=0)
save(g.figure, "spread")

# 3. Как растёт время у двух кандидатов на быстрый запуск
fig, ax = plt.subplots(figsize=(7, 4))
for v, color in [("bytes", blue), ("pool", red)]:
    q = a.s[a.s.version == v]
    t = q.median_s
    ax.errorbar(q.mln, t, yerr=[t-q.low, q.high-t], color=color,
                marker="o", capsize=5, label=v)
ax.set(xscale="log", yscale="log", xlabel="Объём, млн строк", ylabel="Время, с")
ax.set_xticks([1, 10, 100], ["1", "10", "100"])
ax.legend()
ax.grid(alpha=.25)
save(fig, "size")

# 4. Эффект последовательных изменений
fig, axes = plt.subplots(1, 3, figsize=(10, 3.6), layout="constrained")
for ax, n in zip(axes, [1, 10, 100]):
    q = a.summary.loc[n]
    ratio = q.median_s.iloc[0] / q.median_s
    low = q.low.iloc[0] / q.high
    high = q.high.iloc[0] / q.low
    low.iloc[0] = high.iloc[0] = 1
    ax.errorbar(q.index, ratio, yerr=[ratio-low, high-ratio],
                capsize=4, color=blue, marker="o")
    ax.axhline(1, color="gray", ls="--")
    ax.set(title=f"{n} млн строк", xlabel="Версия")
axes[0].set_ylabel("Ускорение к list, раз")
save(fig, "steps")

# 5. Какие показатели связаны
labels = ["Время, с", "CPU, с", "sys, с", "RSS, МиБ", "Ядра"]
fig, ax = plt.subplots(figsize=(8, 4))
sns.heatmap(a.corr, ax=ax, annot=True, fmt=".2f", cmap="vlag", vmin=-1, vmax=1,
            xticklabels=labels, yticklabels=labels, cbar_kws={"label": "Пирсон, r"})
ax.tick_params(labelrotation=0)
save(fig, "corr")

# 6. Компромисс скорости и памяти
fig, ax = plt.subplots(figsize=(8, 4))
for (size, d), marker in zip(a.blocks.groupby("block"), "xo^sDP"):
    label = f"{size} КиБ" if size else "Построчно"
    ax.scatter(d.rss, d.wall, s=60, marker=marker, label=label, alpha=.8)
ax.set(xlabel="Пик RSS, МиБ", ylabel="Время, с", title="Чтение 10 млн строк")
ax.legend(loc="upper left", bbox_to_anchor=(1, 1))
ax.grid(alpha=.2)
save(fig, "blocks")

# 7. Сопоставление фаз
fig, axes = plt.subplots(1, 2, figsize=(9, 4.5), sharey=True)
colors = ["#6fa2bd", "#18527b", "#d7822d", "#703c75"]
for ax, (title, d) in zip(axes, a.shares.items()):
    means = d.groupby(level=0).mean().loc[a.order]
    means.plot.bar(stacked=True, color=colors, ax=ax, legend=False, rot=0, width=.7)
    edges = d.cumsum(axis=1).groupby(level=0)
    for col in a.cols[:-1]:
        ax.vlines(range(4), edges.min().loc[a.order, col],
                  edges.max().loc[a.order, col], color="black")
    ax.set(title=title, xlabel="Версия", ylim=(0, 100))
axes[0].set_ylabel("Средняя доля, %")
fig.legend(axes[0].containers, ["Чтение", "Разбор", "Обновление", "Вывод"],
           loc="lower center", ncol=4)
fig.subplots_adjust(bottom=.25)
save(fig, "phases")

# 8. Сравнение операций и программы
fig, axes = plt.subplots(1, 2, figsize=(9, 3.5), layout="constrained")
for ax, d, unit in zip(axes, [a.micro, a.real], ["нс на обновление", "нс на строку"]):
    sns.stripplot(data=d, x="ns", y="kind", ax=ax, size=7, color=blue, jitter=.12)
    ax.set(xlabel=unit, ylabel="Хранение")
axes[0].set_title("timeit")
axes[1].set_title("Файл на 10 млн строк")
save(fig, "classes")

# 9. Одинаковое количество строк, разное число ключей
fig, ax = plt.subplots(figsize=(8, 4))
sns.lineplot(data=a.stations, x="stations", y="ns", hue="version", style="version",
             markers=True, estimator="median", errorbar=("pi", 50), ax=ax)
ax.set_xticks([10, 50, 100, 200, 411])
ax.set(xlabel="Число станций", ylabel="Время, нс на строку", title="Один миллион строк")
ax.legend(title="Версия")
save(fig, "stations")

# 10. У обеих версий одна шкала секунд
fig, axes = plt.subplots(2, 1, figsize=(9, 5), sharex=True, layout="constrained")
for ax, col, unit in zip(axes, ["smooth", "rss"], ["CPU, ядер", "RSS, МиБ"]):
    for (name, i), d in a.runs:
        ax.plot(d.t, d[col], color=blue if name == "list" else red,
                alpha=.55, label=name if i == 1 else None)
    ax.set(ylabel=unit, ylim=(0, None))
    ax.grid(alpha=.2)
axes[0].legend()
axes[1].set_xlabel("Секунды от запуска")
save(fig, "trace")