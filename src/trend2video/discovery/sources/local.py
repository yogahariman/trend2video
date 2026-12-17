from pathlib import Path
from typing import Any

from ..pipeline import collect_local


class LocalTrendSource:
    name = "local"

    def __init__(self, path: str) -> None:
        self.path = Path(path)

    def collect(self) -> list[dict[str, Any]]:
        return collect_local(self.name, str(self.path))
