Производительность
Команда: uv run python -m cProfile -s tottime main.py ../lab1/data/measurements_1m.txt | grep -A 20 "function calls"
```
   ncalls  tottime  percall  cumtime  percall filename:lineno(function)
        1    7.705    7.705   12.796   12.796 main.py:18(main)
 10000001    1.471    0.000    1.471    0.000 {method 'split' of 'str' objects}
 10000043    1.312    0.000    1.312    0.000 {method 'get' of 'dict' objects}
 10000000    1.168    0.000    1.168    0.000 stats.py:12(update)
 10000000    1.072    0.000    1.072    0.000 {method 'strip' of 'str' objects}
    16817    0.058    0.000    0.058    0.000 {built-in method _codecs.utf_8_decode}
    16817    0.010    0.000    0.068    0.000 <frozen codecs>:322(decode)
        7    0.008    0.001    0.008    0.001 {built-in method _io.open_code}
       70    0.003    0.000    0.003    0.000 {built-in method nt.stat}
      256    0.001    0.000    0.001    0.000 <frozen importlib._bootstrap_external>:101(_path_join)
        7    0.001    0.000    0.001    0.000 {built-in method marshal.loads}
      411    0.000    0.000    0.000    0.000 stats.py:44(__repr__)
        7    0.000    0.000    0.000    0.000 {method 'read' of '_io.BufferedReader' objects}
       51    0.000    0.000    0.004    0.000 <frozen importlib._bootstrap_external>:1625(find_spec)
      411    0.000    0.000    0.000    0.000 {built-in method builtins.print}
       18    0.000    0.000    0.000    0.000 {built-in method builtins.__build_class__}
```
Основное время выполнения уходит на чтение и разбор строк (main.py:18(main) 7.705 с и {method 'split' of 'str' objects} 1.471 с). Значит ускорять нужно чтение и разбор строк.

| Версия |                 Изменения                    |  10млн  |  100млн  |
|--------|----------------------------------------------|---------|----------|
|  v1    | `StationStats` + прежний алгоритм: текстовый режим, `strip().split(';')`, `float()` |0m3,884s |0m36,031s|
|  v2   |чтение в бинарном режиме: нет декодирования UTF-8 на каждую строку, имена станций декодируются один раз в конце| 0m3,401s  |0m30,648s |
|   v3  |температуры как целые десятые (`12.3` → `123`) + кэш разбора `bytes → int`: точная арифметика|0m3,081s|0m28,655s |
|        |                                              |         |          |
|        |                                              |         |          |
|        |                                              |         |          |
|        |                                              |         |          |
|        |                                              |         |          |
|        |                                              |         |          |
|        |                                              |         |          |
|        |                                              |         |          |
|
|
|