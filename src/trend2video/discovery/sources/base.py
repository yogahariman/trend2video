from typing import Any, Protocol


class TrendSource(Protocol):
    name: str

    def collect(self) -> list[dict[str, Any]]:
        """Return normalized raw trend records."""
        ...
