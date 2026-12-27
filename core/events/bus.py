"""Small in-process event bus."""
from collections import defaultdict
from collections.abc import Callable
from typing import Any


class EventBus:
    def __init__(self) -> None:
        self._subscribers: dict[str, list[Callable[[Any], None]]] = defaultdict(list)

    def subscribe(self, event_name: str, callback: Callable[[Any], None]) -> Callable[[], None]:
        self._subscribers[event_name].append(callback)

        def unsubscribe() -> None:
            if callback in self._subscribers[event_name]:
                self._subscribers[event_name].remove(callback)

        return unsubscribe

    def publish(self, event_name: str, payload: Any = None) -> None:
        for callback in tuple(self._subscribers[event_name]):
            callback(payload)
