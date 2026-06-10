"""Placeholder test: the chronos package imports and reports a version."""

import chronos


def test_chronos_imports() -> None:
    """The package is importable and exposes a version string."""
    assert chronos.__version__
