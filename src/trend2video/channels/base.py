from typing import Any, Protocol


class ApprovalChannel(Protocol):
    """Interface shared by CLI, web, Telegram, and future Hermes adapters."""

    name: str

    def present_opportunity(self, opportunity: dict[str, Any]) -> None:
        ...

    def present_script(self, job: dict[str, Any]) -> None:
        ...

    def approve(self, item_id: str, item_type: str) -> None:
        ...

    def reject(self, item_id: str, item_type: str) -> None:
        ...
