"""Prelo: an open-source facsimile engine. From a folder of scanned book pages to a text facsimile that keeps the
period spelling, a searchable PDF, and a 3D book to leaf through, with period, language and collection plugins.
The Python package is ``fac_simile``; the command is ``prelo`` (``fac-simile`` is kept as an alias)."""
__version__ = "0.2.4"


class Erro(Exception):
    """A problem the person can fix (a missing reading, file or program): the command line prints its message
    without a traceback."""
