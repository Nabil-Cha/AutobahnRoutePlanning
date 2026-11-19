"""Snapshot collector orchestrating API fetch, cleaning, and SQLite storage."""


def collect_once() -> int:
    """Fetch current Autobahn data, clean it, and persist it to storage.

    Returns the number of stored records.
    """
    raise NotImplementedError("collect_once is not implemented yet.")
