from importlib import import_module
import sys

sys.dont_write_bytecode = True

app = import_module("app.main").app

__all__ = ["app"]
