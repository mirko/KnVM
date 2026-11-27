# Subset of pytest used by test_term.py, for running it under MicroPython.


class raises:
    def __init__(self, exc):
        self.exc = exc

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, tb):
        if exc_type is None:
            raise AssertionError("did not raise")
        return issubclass(exc_type, self.exc)


class mark:
    @staticmethod
    def parametrize(name, values):
        def decorate(f):
            def run():
                for value in values:
                    f(value)

            return run

        return decorate
