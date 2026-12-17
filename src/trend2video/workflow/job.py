from dataclasses import dataclass, field
from datetime import datetime, timezone
from uuid import uuid4

from .states import JobState, can_transition


@dataclass
class Job:
    trend: str
    product: dict
    id: str = field(default_factory=lambda: uuid4().hex[:12])
    state: JobState = JobState.DISCOVERED
    script: dict | None = None
    video_path: str | None = None
    updated_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))

    def transition(self, target: JobState) -> None:
        if not can_transition(self.state, target):
            raise ValueError(f"Invalid transition: {self.state} -> {target}")
        self.state = target
        self.updated_at = datetime.now(timezone.utc)

