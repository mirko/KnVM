# Runs the tests of the pure modules under MicroPython:
#   micropython tests/run_micropython.py     (from the repository root)

import sys

sys.path[:0] = ["src", "tests/mpshim", "tests"]

import test_pointer
import test_term

count = 0
for module in (test_pointer, test_term):
    for name in dir(module):
        if name.startswith("test_"):
            getattr(module, name)()
            count += 1
print(count, "tests passed")
