"""Python imports this at start when this folder is on ``PYTHONPATH``: a child of the tests is guarded."""

import importlib.machinery
import importlib.util
import os
import sys

import netguard

netguard.install()

# a sitecustomize of the installation, which this one hides, runs as well
_others = [p for p in sys.path if os.path.abspath(p or ".") != netguard.HERE]
_spec = importlib.machinery.PathFinder.find_spec("sitecustomize", _others)
if _spec is not None:
    _spec.loader.exec_module(importlib.util.module_from_spec(_spec))
