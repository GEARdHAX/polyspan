import subprocess
import sys
import time

COMMAND = [sys.executable, "run.py", "--help"]
RUNS = 5

times = []
for i in range(RUNS):
    start = time.perf_counter()
    subprocess.run(COMMAND, capture_output=True, check=True)
    elapsed = time.perf_counter() - start
    times.append(elapsed)
    print(f"Run {i + 1}: {elapsed:.3f} s")

print(f"Fastest: {min(times):.3f} s")
print(f"Average: {sum(times) / len(times):.3f} s")