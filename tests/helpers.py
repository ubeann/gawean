"""Shared by every test: where the scripts live, and how to run or import one."""
import importlib.util
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def skill(name, *parts):
    """A file of one skill. The only place that knows where skills sit in the repo."""
    (folder,) = [*ROOT.glob(f"plugins/*/skills/{name}"), *ROOT.glob(f"project-skills/{name}")]
    return folder / Path(*parts)


def run(*cmd, **kwargs):
    """Run a command and capture its output. A .py first argument runs under this interpreter."""
    cmd = [str(c) for c in cmd]
    if cmd[0].endswith(".py"):
        cmd.insert(0, sys.executable)
    return subprocess.run(cmd, capture_output=True, text=True, **kwargs)


def load(path):
    """Import a script by path, for the few behaviours its command line cannot reach."""
    spec = importlib.util.spec_from_file_location(Path(path).stem, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module
