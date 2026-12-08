import os
import pandas as pd
from database import db


def view_architecture_map():
    raise RuntimeError(
        "This utility uses an obsolete SQLite schema. Query PostgreSQL through DBeaver or SQLAlchemy instead."
    )


if __name__ == "__main__":
    view_architecture_map()
