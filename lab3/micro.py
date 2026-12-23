import json
import sys
import timeit
from importlib.util import module_from_spec, spec_from_file_location

from prepare import WORK


def load(version):
    spec = spec_from_file_location(version, WORK / version / "stats.py")
    module = module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.StationStats


def run(method):
    cases = {
        "list": ("s = [x, x, x, 1]", "a,b,t,n = s; s = [min(a,x),max(b,x),t+x,n+1]"),
        "dict": ("s = dict(a=x,b=x,t=x,n=1)", "s['a']=min(s['a'],x); s['b']=max(s['b'],x); s['t']+=x; s['n']+=1"),
        "plain": ("s = Plain()", "s.update(x)"),
        "slots": ("s = Slots()", "s.update(x)"),
    }
    setup, stmt = cases[method]
    scope = dict(x=12.3, Plain=load("plain"), Slots=load("v1"))
    timer = timeit.Timer(stmt, setup, globals=scope)
    timer.timeit(100_000)
    number = 1_000_000
    print(json.dumps(timer.repeat(repeat=5, number=number)))


if __name__ == "__main__":
    run(sys.argv[1])
