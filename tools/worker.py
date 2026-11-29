"""Run Tool.compute() in a separate process, so a runaway computation can be killed.

SymPy can take arbitrarily long on some inputs and can't be interrupted from inside Python,
so each computation runs in a child process that is killed after TIMEOUT_SECONDS. Children
are forked from a single-threaded forkserver that has already imported the tools: starting
one is cheap, and it's safe even when the caller is a threaded web server.
"""

import multiprocessing
import traceback

from tools import registry
from tools.base import ToolInputError

TIMEOUT_SECONDS = 5

_context = multiprocessing.get_context("forkserver")
_preloaded = False


def _preload(module):
    """Import every tool's module in the forkserver once, before it starts."""
    global _preloaded
    if not _preloaded:
        modules = {type(t).__module__ for group in registry.all_by_domain().values() for t in group}
        _context.set_forkserver_preload(sorted(modules | {module}))
        _preloaded = True


def _run(function, values, connection):
    try:
        outcome = ("ok", function(**values))
    except ToolInputError as e:
        outcome = ("input_error", (str(e), e.highlight))
    except Exception:
        outcome = ("error", traceback.format_exc())
    connection.send(outcome)
    connection.close()


def compute(tool, values, timeout=TIMEOUT_SECONDS):
    """tool.compute(**values) in a child process; ToolInputError if it takes too long."""
    return call(tool.compute, values, timeout)


def call(method, values, timeout=TIMEOUT_SECONDS):
    """method(**values) in a child process; `method` is a tool's bound method."""
    tool = method.__self__
    _preload(type(tool).__module__)
    receive, send = _context.Pipe(duplex=False)
    process = _context.Process(target=_run, args=(method, values, send), daemon=True)
    process.start()
    send.close()
    try:
        if not receive.poll(timeout):
            raise ToolInputError(
                f"This took longer than {timeout:g} s and was stopped. Try a simpler input."
            )
        try:
            status, payload = receive.recv()
        except EOFError:
            raise RuntimeError(f"{tool.name}: worker process exited without a result "
                               f"(exit code {process.exitcode}).")
    finally:
        if process.is_alive():
            process.kill()
        process.join()
        receive.close()

    if status == "input_error":
        raise ToolInputError(*payload)
    if status == "error":
        raise RuntimeError(f"{tool.name} failed in the worker process:\n{payload}")
    return payload
