from dataclasses import dataclass


@dataclass(frozen=True)
class TaskRoute:
    task: str
    provider: str
    model: str | None = None
    fallback: str | None = None


class LLMRouter:
    """Routes each workflow task to its configured provider and model.

    Provider implementations are intentionally injected later, so the workflow
    does not depend on one vendor's SDK or billing model.
    """

    def __init__(self, providers: dict[str, object] | None = None) -> None:
        self.providers = providers or {}

    def register(self, name: str, provider: object) -> None:
        self.providers[name] = provider

    def get_provider(self, route: TaskRoute) -> object:
        provider = self.providers.get(route.provider)
        if provider is not None:
            return provider
        if route.fallback:
            fallback = self.providers.get(route.fallback)
            if fallback is not None:
                return fallback
        raise RuntimeError(
            f"No provider registered for task={route.task!r}: "
            f"provider={route.provider!r}, fallback={route.fallback!r}"
        )
