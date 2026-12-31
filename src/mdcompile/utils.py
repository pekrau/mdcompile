"Various utilities."

import datetime as dt
import importlib.metadata
import string
import time
import unicodedata

SAFE_CHARACTERS = set(string.ascii_letters + string.digits + "-_")  # Blank is not safe.


def get_version():
    "Get the version for this package."
    return importlib.metadata.version("mdcompile")


def safe(s, casefold=True):
    "Make string safe: convert to ASCII and replace non-safe characters with '-'."
    result = unicodedata.normalize("NFKD", s).encode("ASCII", "ignore").decode("utf-8")
    if casefold:
        result = result.casefold()
    return "".join([c if c in SAFE_CHARACTERS else "-" for c in result])


def timeformat(datetime=None):
    "ISO format date without seconds."
    if datetime is None:
        datetime = dt.datetime.now()
    return datetime.strftime("%Y-%m-%d %H:%M")


class Timer:
    "CPU timer."

    def __init__(self):
        self.start = time.perf_counter()

    def __str__(self):
        return f"{round(1000 * (time.perf_counter() - self.start))} ms"
