#!/usr/bin/env python3
"""Entry shim: this file must be named select.py (the workflow calls it),
but that name shadows Python's stdlib `select` module, which breaks
`import urllib.request` (selectors does `import select` and finds this
file instead). So: drop this script's directory from sys.path first,
then load the real implementation from select_impl.py by file path.
"""
import importlib.util
import os
import sys

_HERE = os.path.dirname(os.path.abspath(__file__))
sys.path = [p for p in sys.path
            if os.path.abspath(p or os.getcwd()) != _HERE]
_bad = sys.modules.get("select")
if _bad is not None and getattr(_bad, "__file__", "").startswith(_HERE):
    del sys.modules["select"]

_spec = importlib.util.spec_from_file_location(
    "select_impl", os.path.join(_HERE, "select_impl.py"))
_mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_mod)

if __name__ == "__main__":
    _mod.main()
