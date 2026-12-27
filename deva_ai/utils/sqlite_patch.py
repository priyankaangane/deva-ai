"""Use a newer SQLite on Streamlit Community Cloud.

Community Cloud (Debian 11) ships an SQLite version older than ChromaDB requires.
pysqlite3-binary is installed only on Linux (see requirements.txt), so on
Windows/macOS this function does nothing and the system SQLite is used.

Must be called BEFORE anything imports crewai or chromadb.
"""
import sys


def apply_sqlite_patch() -> bool:
    """Swap the sqlite3 module for pysqlite3 if available. Returns True if patched."""
    try:
        import pysqlite3  # type: ignore[import-not-found]
    except ImportError:
        return False
    sys.modules["sqlite3"] = pysqlite3
    return True