"""Statistics and historical aggregation helpers."""


def summarize_markers(markers: list[dict]) -> dict[str, int]:
    """Return basic counts for a list of marker dictionaries."""
    return {"total": len(markers)}
