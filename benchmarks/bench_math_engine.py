"""Benchmark the math engine on ~100 inputs, from easy to deliberately hard.

Each case runs MathEngine.compute() (including the plot) in its own forked process with a
time cap and a memory cap, so a runaway case can't affect the others or the machine.

    .venv/bin/python benchmarks/bench_math_engine.py [--jobs 4] [--timeout 10] [--out FILE]

Not part of the pytest suite.
"""

import argparse
import csv
import multiprocessing
import resource
import statistics
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from tools.base import ToolInputError  # noqa: E402
from tools.math.math_engine import MathEngine  # noqa: E402

SLOW_SECONDS = 1.0
OPERATION_ORDER = ["solve", "simplify", "expand", "factor", "differentiate",
                   "integrate (indefinite)", "integrate (definite)", "limit"]

# (operation, kind, expression, extra inputs)
CORPUS = [
    # --- solve ---
    ("solve", "linear", "2x + 3 = 7", {}),
    ("solve", "quadratic", "x^2 - 5x + 6", {}),
    ("solve", "quadratic", "x^2 + 1 = 0", {}),
    ("solve", "cubic", "x^3 - 6x^2 + 11x - 6", {}),
    ("solve", "cubic", "x^3 - 2", {}),
    ("solve", "high-degree polynomial", "x^4 + x + 1", {}),
    ("solve", "high-degree polynomial", "x^5 - x + 1", {}),
    ("solve", "high-degree polynomial", "x^10 - 1", {}),
    ("solve", "high-degree polynomial", "x^12 - 3x^7 + x^2 - 1", {}),
    ("solve", "high-degree polynomial", "x^30 - x - 1", {}),
    ("solve", "trig", "sin(x) = 0", {}),
    ("solve", "trig", "sin(x) = cos(x)", {}),
    ("solve", "trig", "sin(x) + cos(2x) = 0", {}),
    ("solve", "transcendental", "tan(x) = x", {}),
    ("solve", "exp/log", "e^x = 5", {}),
    ("solve", "exp/log", "x e^x = 1", {}),
    ("solve", "exp/log", "ln(x) + x = 2", {}),
    ("solve", "transcendental", "2^x = x^2", {}),
    ("solve", "rational", "1/x + 1/(x - 1) = 1", {}),
    ("solve", "abs", "abs(x - 3) = 2", {}),
    ("solve", "nested trig/exp/log", "sin(cos(x)) = 1/2", {}),
    ("solve", "system of equations", "x + y = 3, x - y = 1", {}),
    ("solve", "system of equations", "x + y - 3, x - y - 1", {}),
    ("solve", "two symbols", "x^2 + y^2 = 1", {}),
    # --- simplify ---
    ("simplify", "trig identity", "sin(x)^2 + cos(x)^2", {}),
    ("simplify", "trig identity", "2 sin(x) cos(x)", {}),
    ("simplify", "trig identity", "(sin(x)^4 - cos(x)^4)/(sin(x)^2 - cos(x)^2)", {}),
    ("simplify", "trig identity", "tan(x)^2 + 1 - 1/cos(x)^2", {}),
    ("simplify", "rational", "(x^2 - 1)/(x - 1)", {}),
    ("simplify", "rational", "(x^6 - 1)/(x^3 - 1) - (x^3 + 1)", {}),
    ("simplify", "rational", "(x + 1)^10/(x + 1)^8", {}),
    ("simplify", "exp/log", "e^(ln(x))", {}),
    ("simplify", "nested trig/exp/log", "ln(e^(sin(x)^2 + cos(x)^2))", {}),
    ("simplify", "nested trig/exp/log", "exp(ln(sin(cos(tan(x)))))", {}),
    ("simplify", "big polynomial", "((x + 1)^30 - (x - 1)^30)/x", {}),
    ("simplify", "big polynomial", "(x + y)^20 - (x - y)^20", {}),
    ("simplify", "trig identity", "sin(x)^10 + cos(x)^10 - (sin(x)^2 + cos(x)^2)^5", {}),
    # --- expand ---
    ("expand", "polynomial", "(x + 1)^2", {}),
    ("expand", "polynomial", "(x + 1)^10 (x - 1)^10", {}),
    ("expand", "big expand", "(x + 1)^200", {}),
    ("expand", "big expand", "(x + 1)^1000", {}),
    ("expand", "big expand", "(x + 1)^10000", {}),
    ("expand", "multivariate expand", "(x + y + 1)^20", {}),
    ("expand", "multivariate expand", "(a + b + c + d)^15", {}),
    ("expand", "multivariate expand", "(x + y + z + 1)^30", {}),
    ("expand", "multivariate expand", "(a + b + c + d + f + g)^20", {}),
    ("expand", "exp/log", "(2^x + 1)^20", {}),
    # --- factor ---
    ("factor", "polynomial", "x^2 - 4", {}),
    ("factor", "polynomial", "x^4 + 4", {}),
    ("factor", "polynomial", "x^2 - 2", {}),
    ("factor", "cyclotomic", "x^20 - 1", {}),
    ("factor", "cyclotomic", "x^100 - 1", {}),
    ("factor", "cyclotomic", "x^1000 - 1", {}),
    ("factor", "cyclotomic", "x^10000 - 1", {}),
    ("factor", "big factor", "(x + 1)^30 - 1", {}),
    ("factor", "big factor", "(x + y)^20 - (x - y)^20", {}),
    ("factor", "big factor", "x^12 + 3x^11 - 7x^9 + 2x^5 - x^3 + 11x - 13", {}),
    ("factor", "big integer", "2^9999 + 1", {}),
    # --- differentiate ---
    ("differentiate", "polynomial", "x^3", {}),
    ("differentiate", "product", "sin(x)*x^2", {}),
    ("differentiate", "exp/log", "ln(x)", {}),
    ("differentiate", "exp/log", "x^x", {}),
    ("differentiate", "exp/log", "x^(x^x)", {}),
    ("differentiate", "nested trig/exp/log", "sin(cos(tan(x)))", {}),
    ("differentiate", "nested trig/exp/log", "e^(sin(ln(x)))", {}),
    ("differentiate", "nested trig/exp/log", "ln(ln(ln(x)))", {}),
    ("differentiate", "nested trig/exp/log", "sin(sin(sin(sin(sin(sin(sin(sin(x))))))))", {}),
    ("differentiate", "rational", "(x^3 + 2x)/(x^2 - 1)", {}),
    ("differentiate", "rational", "((x^2 + 1)/(x^2 - 1))^10", {}),
    ("differentiate", "product", "x sin(x) cos(x) e^x ln(x) tan(x)", {}),
    ("differentiate", "big polynomial", "(x + 1)^100 (x - 1)^100", {}),
    ("differentiate", "nested roots", "sqrt(1 + sqrt(1 + sqrt(1 + x)))", {}),
    ("differentiate", "special function", "gamma(x)", {}),
    # --- integrate (indefinite) ---
    ("integrate", "polynomial", "x^2", {}),
    ("integrate", "exp/log", "x e^x", {}),
    ("integrate", "trig", "x^2 sin(x)", {}),
    ("integrate", "trig", "sin(x)^2", {}),
    ("integrate", "trig", "sin(x)^10", {}),
    ("integrate", "trig", "sec(x)^3", {}),
    ("integrate", "rational", "1/(x^2 + 1)", {}),
    ("integrate", "rational", "1/(x^3 + 1)", {}),
    ("integrate", "rational", "1/(1 + x^4)", {}),
    ("integrate", "rational", "1/(x^5 + 1)", {}),
    ("integrate", "roots", "sqrt(1 - x^2)", {}),
    ("integrate", "exp/log", "x^10 e^x", {}),
    ("integrate", "exp/log", "ln(x)^5", {}),
    ("integrate", "special-function result", "e^(-x^2)", {}),
    ("integrate", "special-function result", "sin(x)/x", {}),
    ("integrate", "special-function result", "1/ln(x)", {}),
    ("integrate", "special-function result", "e^(e^x)", {}),
    ("integrate", "no closed form", "x^x", {}),
    ("integrate", "no closed form", "sin(sin(x))", {}),
    ("integrate", "hard trig", "sqrt(tan(x))", {}),
    ("integrate", "hard trig", "1/(sin(x) + cos(x) + 2)", {}),
    ("integrate", "special function", "erf(x)", {}),
    # --- integrate (definite) ---
    ("integrate", "polynomial", "x^2", {"lower": "0", "upper": "3"}),
    ("integrate", "trig", "sin(x)", {"lower": "0", "upper": "pi"}),
    ("integrate", "improper", "1/x^2", {"lower": "1", "upper": "oo"}),
    ("integrate", "improper", "1/x^2", {"lower": "-1", "upper": "1"}),
    ("integrate", "improper", "ln(x)", {"lower": "0", "upper": "1"}),
    ("integrate", "special-function result", "e^(-x^2)", {"lower": "-oo", "upper": "oo"}),
    ("integrate", "special-function result", "x^5 e^(-x)", {"lower": "0", "upper": "oo"}),
    ("integrate", "special-function result", "sin(x)/x", {"lower": "0", "upper": "oo"}),
    ("integrate", "special-function result", "sin(x^2)", {"lower": "0", "upper": "oo"}),
    ("integrate", "rational", "1/(1 + x^4)", {"lower": "0", "upper": "oo"}),
    ("integrate", "no closed form", "x^x", {"lower": "0", "upper": "1"}),
    ("integrate", "no closed form", "sin(sin(x))", {"lower": "0", "upper": "1"}),
    ("integrate", "hard trig", "cos(x)/(1 + x^2)", {"lower": "-oo", "upper": "oo"}),
    ("integrate", "hard trig", "sqrt(tan(x))", {"lower": "0", "upper": "pi/4"}),
    ("integrate", "abs", "abs(sin(x))", {"lower": "0", "upper": "10 pi"}),
    # --- limit ---
    ("limit", "indeterminate 0/0", "sin(x)/x", {"point": "0"}),
    ("limit", "indeterminate 0/0", "(x^2 - 1)/(x - 1)", {"point": "1"}),
    ("limit", "indeterminate 0/0", "(e^x - 1 - x)/x^2", {"point": "0"}),
    ("limit", "indeterminate 0/0", "(tan(x) - sin(x))/x^3", {"point": "0"}),
    ("limit", "infinity", "(1 + 1/x)^x", {"point": "oo"}),
    ("limit", "infinity", "ln(x)^100/x", {"point": "oo"}),
    ("limit", "infinity", "x^(1/x)", {"point": "oo"}),
    ("limit", "does not exist", "1/x", {"point": "0"}),
    ("limit", "does not exist", "sin(1/x)", {"point": "0"}),
    ("limit", "exp/log", "x^x", {"point": "0"}),
    ("limit", "nested trig/exp/log", "(sin(tan(x)) - tan(sin(x)))/x^7", {"point": "0"}),
    ("limit", "nested trig/exp/log", "(e^(sin(x)) - e^(tan(x)))/(sin(x) - tan(x))", {"point": "0"}),
    # --- parser guards ---
    ("simplify", "parser guard", "9^9^9", {}),
    ("expand", "parser guard", "(x + 1)^10001", {}),
]


def _label(operation, extra):
    if operation == "integrate":
        return "integrate (definite)" if extra.get("lower") else "integrate (indefinite)"
    return operation


def _vm_size_mb():
    for line in Path("/proc/self/status").read_text().splitlines():
        if line.startswith("VmSize:"):
            return int(line.split()[1]) // 1024
    return 0


def _child(conn, case, memory_mb):
    operation, _kind, expression, extra = case
    # Cap extra address space so a runaway case raises MemoryError instead of exhausting RAM.
    limit = (_vm_size_mb() + memory_mb) * 1024 * 1024
    resource.setrlimit(resource.RLIMIT_AS, (limit, limit))
    start = time.perf_counter()
    try:
        result = MathEngine().compute(expression=expression, operation=operation,
                                      variable="x", **extra)
        status, detail = "ok", result.answer_latex or str(result.answer)
    except ToolInputError as e:
        status, detail = "rejected", str(e)
    except MemoryError:
        status, detail = "error", "MemoryError (memory cap reached)"
    except Exception as e:  # an unexpected exception is a bug in the engine
        status, detail = "error", f"{type(e).__name__}: {e}"
    seconds = time.perf_counter() - start
    peak_mb = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss // 1024
    conn.send((status, seconds, peak_mb, detail[:120].replace("\n", " ")))
    conn.close()


def run(corpus, jobs, timeout, memory_mb):
    ctx = multiprocessing.get_context("fork")  # SymPy is imported once, in the parent
    pending = list(enumerate(corpus, 1))
    running, results = {}, {}
    while pending or running:
        while pending and len(running) < jobs:
            case_id, case = pending.pop(0)
            receive, send = ctx.Pipe(duplex=False)
            process = ctx.Process(target=_child, args=(send, case, memory_mb), daemon=True)
            process.start()
            send.close()
            running[case_id] = (process, receive, time.perf_counter(), case)
        for case_id, (process, receive, started, case) in list(running.items()):
            elapsed = time.perf_counter() - started
            if receive.poll():
                try:
                    outcome = receive.recv()
                except EOFError:
                    outcome = ("error", elapsed, 0, "process exited without a result")
            elif not process.is_alive():
                outcome = ("error", elapsed, 0, f"process died (exit code {process.exitcode})")
            elif elapsed > timeout:
                process.kill()
                outcome = ("timeout", timeout, 0, f"killed after {timeout:g} s")
            else:
                continue
            process.join(1)
            del running[case_id]
            results[case_id] = (case, outcome)
            status, seconds = outcome[0], outcome[1]
            print(f"[{len(results):3}/{len(corpus)}] {status:8} {seconds:7.2f}s  "
                  f"{_label(case[0], case[3])}: {case[2]}", flush=True)
        time.sleep(0.01)
    return [(case_id, *results[case_id]) for case_id in sorted(results)]


def write_csv(rows, path):
    with open(path, "w", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(["id", "operation", "kind", "expression", "bounds_or_point", "status",
                         "seconds", "peak_mb", "slow", "detail"])
        for case_id, (operation, kind, expression, extra), outcome in rows:
            status, seconds, peak_mb, detail = outcome
            writer.writerow([case_id, _label(operation, extra), kind, expression,
                             " ".join(f"{k}={v}" for k, v in extra.items()), status,
                             f"{seconds:.3f}", peak_mb, seconds > SLOW_SECONDS, detail])


def print_summary(rows, timeout):
    def line(seconds, status, kind, text, extra):
        flag = "SLOW" if seconds > SLOW_SECONDS else ""
        where = " ".join(f"{k}={v}" for k, v in extra.items())
        return f"  {seconds:7.2f}s  {flag:4}  {status:8}  {kind:24.24}  {text} {where}".rstrip()

    print("\n=== By operation, slowest first ===")
    for operation in OPERATION_ORDER:
        group = [r for r in rows if _label(r[1][0], r[1][3]) == operation]
        if not group:
            continue
        group.sort(key=lambda r: r[2][1], reverse=True)
        times = [r[2][1] for r in group]
        print(f"\n{operation}  ({len(group)} cases, median {statistics.median(times):.2f}s, "
              f"max {max(times):.2f}s)")
        for _id, (op, kind, expression, extra), (status, seconds, _mb, _d) in group:
            print(line(seconds, status, kind, expression, extra))

    print("\n=== By kind of input, slowest first ===")
    kinds = {}
    for _id, (_op, kind, _e, _x), (status, seconds, _mb, _d) in rows:
        kinds.setdefault(kind, []).append((seconds, status))
    print(f"  {'kind':26} {'cases':>5} {'median':>8} {'max':>8}  slow  timeouts")
    for kind, values in sorted(kinds.items(), key=lambda kv: -max(s for s, _ in kv[1])):
        times = [s for s, _ in values]
        print(f"  {kind:26} {len(values):5} {statistics.median(times):7.2f}s "
              f"{max(times):7.2f}s  {sum(t > SLOW_SECONDS for t in times):4}  "
              f"{sum(st == 'timeout' for _, st in values):8}")

    statuses = [r[2][0] for r in rows]
    times = sorted(r[2][1] for r in rows if r[2][0] != "timeout")
    print("\n=== Totals ===")
    print("  " + ", ".join(f"{s}: {statuses.count(s)}"
                           for s in ("ok", "rejected", "error", "timeout")))
    print(f"  over {SLOW_SECONDS:g} s: {sum(r[2][1] > SLOW_SECONDS for r in rows)}, "
          f"timeouts ({timeout:g} s cap): {statuses.count('timeout')}")
    if times:
        p = lambda q: times[min(len(times) - 1, int(q * len(times)))]  # noqa: E731
        print(f"  completed cases: median {p(0.5):.2f}s, p90 {p(0.9):.2f}s, "
              f"p99 {p(0.99):.2f}s, max {times[-1]:.2f}s")
    errors = [r for r in rows if r[2][0] == "error"]
    if errors:
        print("\n=== Unexpected errors (engine bugs) ===")
        for _id, (op, _k, expression, extra), (_s, _t, _mb, detail) in errors:
            print(f"  {_label(op, extra)}: {expression}  ->  {detail}")


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--jobs", type=int, default=4, help="cases run in parallel")
    parser.add_argument("--timeout", type=float, default=10.0, help="seconds per case")
    parser.add_argument("--memory-mb", type=int, default=2048, help="extra memory per case")
    parser.add_argument("--out", type=Path, default=ROOT / "benchmarks" / "math_engine_results.csv")
    args = parser.parse_args()

    print(f"{len(CORPUS)} cases, {args.jobs} at a time, {args.timeout:g} s cap each\n")
    rows = run(CORPUS, args.jobs, args.timeout, args.memory_mb)
    write_csv(rows, args.out)
    print_summary(rows, args.timeout)
    print(f"\nCSV: {args.out}")


if __name__ == "__main__":
    main()
