import runpy
import sys
from pathlib import Path

import psutil

if __name__ == "__main__":
    sys.argv = sys.argv[1:]
    sys.path.insert(0, str(Path(sys.argv[0]).parent))
    runpy.run_path(sys.argv[0], run_name="__main__")
    me = psutil.Process()
    cpu = me.cpu_times()
    if sys.platform == "win32":
        memory = me.memory_info()
        peak = getattr(memory, "peak_wset", getattr(memory, "peak_rss", memory.rss))
    elif sys.platform == "linux":
        fields = Path("/proc/self/status").read_text().splitlines()
        peak = next(int(line.split()[1]) * 1024 for line in fields if line.startswith("VmHWM:"))
    else:
        import resource
        peak = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
        if sys.platform != "darwin":
            peak *= 1024
    print(cpu.user, cpu.system, peak, file=sys.stderr)
