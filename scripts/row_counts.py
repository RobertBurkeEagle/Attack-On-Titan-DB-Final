#!/usr/bin/env python3
"""Print per-table row counts and the total (evidence for the 2000+ rows requirement)."""
from common import *  # noqa: F401,F403  (sets sys.path)
from sqlalchemy import text
from app.db import engine
from app.models import Base


def main() -> None:
    total, low = 0, []
    with engine.connect() as c:
        ver = c.execute(text("SELECT VERSION()")).scalar()
        print(f"MySQL {ver}\n{'table':36s} rows")
        print("-" * 46)
        for t in sorted(Base.metadata.tables):
            n = c.execute(text(f"SELECT COUNT(*) FROM `{t}`")).scalar()
            total += n
            if n < 3:
                low.append(t)
            print(f"{t:36s} {n:>6d}")
        print("-" * 46)
        print(f"{'TOTAL':36s} {total:>6d}")
        print(f"tables: {len(Base.metadata.tables)}   tables with < 3 rows: {low or 'none'}")


if __name__ == "__main__":
    main()
