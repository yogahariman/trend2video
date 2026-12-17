from typing import Any


class CliApprovalChannel:
    """Current approval channel. Commands remain implemented in cli.py."""

    name = "cli"

    def present_opportunity(self, opportunity: dict[str, Any]) -> None:
        print(f"Opportunity: {opportunity.get('opportunity_id', '')}")

    def present_script(self, job: dict[str, Any]) -> None:
        print(f"Script job: {job.get('job_id', '')}")

    def approve(self, item_id: str, item_type: str) -> None:
        print(f"Approved {item_type}: {item_id}")

    def reject(self, item_id: str, item_type: str) -> None:
        print(f"Rejected {item_type}: {item_id}")
