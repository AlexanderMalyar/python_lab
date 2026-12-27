from pathlib import Path
import matplotlib.pyplot as plt
import numpy as np
import seaborn as sns
import analysis as a

Path("plots").mkdir(exist_ok=True)
blue, orange, green, purple = "#246298", "#b2531e", "#04796a", "#7352a3"
colors = [blue, orange, green, purple]
plt.rcParams.update({"font.size": 11, "axes.spines.top": False,
                     "axes.spines.right": False, "axes.titleweight": "bold",
                     "axes.titlepad": 12, "axes.edgecolor": "#94a4ae",
                     "axes.labelcolor": "#203952", "text.color": "#142f46"})


def save(fig, name):
    fig.savefig(f"plots/{name}.png", dpi=170, bbox_inches="tight")
    plt.close(fig)
    print("Готово", name)


# 1. Время на одном размере
q = a.s.loc[10].sort_values("median")
fig, ax = plt.subplots(figsize=(8, 3.6))
y = q["median"]
names = {"list": "Списки", "class": "Класс", "bytes": "Байты", "pool": "Процессы"}
labels = [f"{names[v]} · {v}" for v in q.index]
ax.barh(labels, y, xerr=[y-q.q1, q.q3-y], capsize=5,
        color=[green, blue, blue, blue], height=.57)
for i, v in enumerate(q.index):
    ax.text(q.loc[v, "q3"] + .025*q.q3.max(), i, f"{y.loc[v]:.2f} с", va="center")
ax.set(xlim=(0, 1.24*q.q3.max()), xlabel="Медиана времени, с  ·  отрезки от Q1 до Q3",
       title="Какая версия быстрее на 10 млн строк?")
ax.invert_yaxis()
save(fig, "time")

# 2. Сравнение двух кандидатов
fig, ax = plt.subplots(figsize=(8, 4.2))
for v, color, marker in [("bytes", blue, "o"), ("pool", orange, "s")]:
    q = a.s.xs(v, level="version")
    y = q["median"]
    ax.errorbar(q.index, y, yerr=[y-q.q1, q.q3-y], marker=marker,
                color=color, label=v, lw=2, capsize=5)
ax.set(xscale="log", yscale="log", xlabel="Миллионов строк", ylabel="Медиана, с",
       title="Когда pool обгоняет однопроцессную версию?")
ax.set_xticks([1, 10, 100], ["1", "10", "100"])
ax.legend()
ax.grid(alpha=.22)
save(fig, "size")

# 3. Отклонения от медианы в порядке запуска
g = sns.relplot(
    data=a.base, x="run", y="dev", row="version", col="mln",
    row_order=a.order, col_order=[1, 10, 100],
    kind="line", marker="o", color=blue, height=1.5, aspect=1.9,
    facet_kws={"sharex": "col", "sharey": "col"}
)

for j, size in enumerate([1, 10, 100]):
    data = a.base[a.base.mln == size]
    limit = max(1, data.dev.abs().max() * 1.15)
    for i, version in enumerate(a.order):
        ax = g.axes[i, j]
        ax.set_title(f"{size} млн строк" if i == 0 else "")
        ax.set_ylabel(version if j == 0 else "", rotation=0, labelpad=24)
        ax.set_xlabel("")
        ax.set_xticks(sorted(data.run.unique()))
        ax.set_ylim(-limit, limit)
        ax.tick_params(labelleft=True)
        ax.axhline(0, color="gray", ls="--", lw=1, zorder=0)

g.figure.subplots_adjust(left=.12, top=.86, bottom=.12, hspace=.25, wspace=.28)
g.figure.suptitle("Отклонение от медианы, %  ·  у каждого столбца своя шкала", weight="bold")
g.figure.supxlabel("Номер запуска в исходной серии", fontsize=11)
save(g.figure, "spread")

# 4. Эффект соседних шагов и результат всей цепочки
fig, axes = plt.subplots(1, 2, figsize=(11, 4), layout="constrained")
x = np.arange(3)
for i, size in enumerate([1, 10, 100]):
    q = a.s.loc[size]
    label = f"{size} млн"
    axes[0].bar(x+(i-1)*.25, q.step.iloc[1:], width=.24, color=colors[i], label=label)
    axes[1].plot(a.order, q.total, marker="os^"[i], color=colors[i], label=label, lw=2)
axes[0].set_xticks(x, ["list → class", "class → bytes", "bytes → pool"], fontsize=9)
axes[0].set_title("Что дал каждый переход?")
axes[1].set_title("Каков итог относительно list?")
for ax in axes:
    ax.axhline(1, color="gray", ls="--", lw=1)
    ax.set_ylabel("Ускорение, раз")
    ax.set_ylim(bottom=0)
    ax.legend(loc="upper left", fontsize=9)
save(fig, "steps")

# 5. Отношение pool к bytes
fig, ax = plt.subplots(figsize=(8, 3.5))
r = a.ratio
text = r.map(lambda x: f"{x:.2f}×")
limit = max(1, np.nanmax(np.abs(np.log2(r))))
sns.heatmap(np.log2(r), annot=text, fmt="", linewidths=3, cmap="BrBG_r",
            vmin=-limit, vmax=limit, cbar=False, ax=ax, annot_kws={"fontsize": 14},
            xticklabels=["Время ожидания", "Затраты CPU", "Пик RSS"],
            yticklabels=["1 млн", "10 млн", "100 млн"])
ax.tick_params(axis="both", rotation=0)
ax.set(title="Что меняется при переходе от bytes к pool?", ylabel="Строк",
       xlabel="Отношение pool / bytes   ·   зелёный < 1   ·   коричневый > 1")
save(fig, "tradeoff")

# 6. Время и память для каждого размера блока
fig, ax = plt.subplots(figsize=(10, 4.7), layout="constrained")
palette = [blue, orange, green, purple, "#85731c"]

for (kib, d), color in zip(a.full.groupby("block"), palette):
    t = d.wall.median()
    peak = d.rss.max()
    label = f"{kib} КиБ   ·   {t:.3f} с".replace(".", ",")

    ax.scatter(d.rss, d.wall, s=42, color=color, alpha=0.45)
    ax.scatter(peak, t, s=145, marker="D", color=color,
               edgecolor="white", linewidth=1.2, zorder=3, label=label)

ax.set_title("10 млн строк  ·  какой блок выбрать по времени и памяти?")
ax.set_xlabel("Пик суммарного RSS, МиБ")
ax.set_ylabel("Время, с")
ax.legend(title="Блок и медиана времени", loc="center left",
          bbox_to_anchor=(1, 0.5), frameon=False, labelspacing=1.2)
ax.grid(alpha=0.2)
fig.supxlabel("Круг — один запуск. Ромб — медиана времени и максимальный пик RSS для блока.",
              fontsize=10)
save(fig, "blocks")

# 7. Сопоставление микротеста и файла
fig, axes = plt.subplots(1, 3, figsize=(11, 4.0), sharey=True, layout="constrained")
np.random.seed(42)
kinds = ["dict", "list", "plain", "slots"]
for ax, d, x, unit, title in [
    (axes[0], a.micro, "ns", "нс на обновление", "Микротест"),
    (axes[1], a.micro, "bytes", "байт на объект", "Память при создании"),
    (axes[2], a.real, "ns", "нс на строку", "Файл, 10 млн строк")]:
    sns.stripplot(data=d, x=x, y="kind", order=kinds, ax=ax, color=blue, alpha=.65, jitter=.12)
    med = d.groupby("kind")[x].median().reindex(kinds)
    ax.scatter(med, range(4), marker="|", color="#122737", s=180, linewidths=2, zorder=5)
    ax.set(xlabel=unit, ylabel="", title=title)
    ax.grid(axis="x", alpha=.2)
axes[2].text(.5, 0, "нет полной версии", ha="center",
             transform=axes[2].get_yaxis_transform(), color="#617582")
fig.suptitle("Что даёт класс со слотами?   ·   Чёрная черта — медиана", weight="bold")
save(fig, "classes")

# 8. Как меняется время при росте числа станций
fig, axes = plt.subplots(1, 2, figsize=(10, 4.5), sharey=True, layout="constrained")

for ax, version, color in zip(axes, ["list", "bytes"], [blue, orange]):
    q = a.relative.loc[version]
    y = q["median"]
    x = range(len(q))

    ax.axhline(0, color="gray", ls="--", lw=1)
    ax.errorbar(x, y, yerr=[y - q.q1, q.q3 - y],
                fmt="o", color=color, capsize=5, lw=2)

    for i, value in enumerate(y):
        label = f"{value:+.2f}%".replace(".", ",")
        if abs(value) < 0.005:
            label = "0%" if i == 0 else "≈0%"
        if value < -0.005:
            ax.text(i, q.q1.iloc[i] - 0.6, label, ha="center", va="top", color=color)
        else:
            ax.text(i, q.q3.iloc[i] + 0.6, label, ha="center", color=color)

    ax.set_xticks(x, q.index)
    ax.set_title(version, color=color)
    ax.set_xlabel("Число станций")
    ax.margins(x=0.15, y=0.2)
    ax.grid(axis="y", alpha=0.2)

axes[0].set_ylabel("Изменение времени, %")
fig.suptitle("Как число станций влияет на обработку 1 млн строк?", weight="bold")
fig.supxlabel("0% — медиана при 10 станциях. Выше — медленнее. Отрезки показывают средние 50% замеров.", fontsize=10)
save(fig, "stations")

# 9. Доли посчитаны внутри каждого запуска
fig, axes = plt.subplots(1, 2, figsize=(10, 4.7), sharey=True)
for ax, (method, table) in zip(axes, a.shares.items()):
    bottom = np.zeros(4)
    for col, color in zip(a.cols, [green, blue, orange, purple]):
        y = table[col].to_numpy()
        bars = ax.bar(a.order, y, bottom=bottom, color=color, width=.74)
        ax.bar_label(bars, labels=[f"{v:.0f}%" if v >= 6 else "" for v in y],
                     label_type="center", color="white", fontsize=10)
        bottom += y
    ax.set(title=method, ylim=(0, 100))
axes[0].set_ylabel("Доля измеренных фаз, %")
fig.legend(axes[0].containers, ["Чтение", "Разбор", "Обновление", "Вывод"],
           loc="lower center", ncol=4, frameon=False)
fig.suptitle("На что уходит время при обработке 10 млн строк?", weight="bold")
fig.subplots_adjust(top=.80, bottom=.18)
save(fig, "phases")

# 10. У каждой версии взят запуск с ближайшим к медиане временем
fig, axes = plt.subplots(2, 1, figsize=(9, 5.6), sharex=True, layout="constrained")
for v, color in [("list", blue), ("pool", orange)]:
    d = a.curves[v]
    label = f"{v}  ·  запуск {int(d.run.iloc[0])}"
    axes[0].plot(d.t, d.cores, label=label, color=color, lw=2, marker=".", ms=3)
    axes[1].plot(d.t, d.rss, color=color, lw=2)
axes[0].set_title("10 млн строк  ·  как меняется нагрузка во времени?")
axes[0].set_ylabel("CPU, лог. процессоров")
axes[0].legend()
axes[1].set(xlabel="Секунды от запуска", ylabel="Сумма RSS, МиБ")
for ax in axes:
    ax.set_ylim(bottom=0)
    ax.grid(alpha=.22)
save(fig, "trace")