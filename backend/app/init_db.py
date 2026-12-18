"""Create tables for the local Podman demo stack only."""

from .db import Base, engine
from . import models  # noqa: F401 - registers models with Base


if __name__ == "__main__":
    Base.metadata.create_all(bind=engine)
