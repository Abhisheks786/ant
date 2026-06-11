"""
systems/event_bus.py — Lightweight publish/subscribe event system.

Allows any game object to fire events and any other object to listen for
them without direct references.  This keeps modules decoupled.

Usage
-----
    bus = EventBus()

    # Subscribe
    bus.subscribe("player_landed", my_handler)

    # Publish (kwargs forwarded to all handlers)
    bus.publish("player_landed", velocity=380.0)

    # Unsubscribe when no longer needed (e.g. entity destroyed)
    bus.unsubscribe("player_landed", my_handler)
"""

from __future__ import annotations
from collections import defaultdict
from typing import Callable, Any


class EventBus:
    """Central message-passing hub.  One instance lives on GameContext."""

    def __init__(self) -> None:
        # event_name -> ordered list of callables
        self._listeners: dict[str, list[Callable]] = defaultdict(list)
        # Events queued this frame; dispatched at end of update
        self._queue: list[tuple[str, dict[str, Any]]] = []

    # ── Subscription ──────────────────────────────────────────────────────

    def subscribe(self, event: str, handler: Callable) -> None:
        """Register *handler* to be called when *event* fires."""
        listeners = self._listeners[event]
        if handler not in listeners:
            listeners.append(handler)

    def unsubscribe(self, event: str, handler: Callable) -> None:
        """Remove *handler* from *event*.  Safe to call even if not subscribed."""
        try:
            self._listeners[event].remove(handler)
        except ValueError:
            pass

    # ── Publishing ────────────────────────────────────────────────────────

    def publish(self, event: str, **kwargs: Any) -> None:
        """Immediately invoke all handlers registered for *event*."""
        for handler in list(self._listeners[event]):
            handler(**kwargs)

    def queue(self, event: str, **kwargs: Any) -> None:
        """Queue an event to be dispatched at the end of the current frame.

        Use this when you need to avoid re-entrant publish() calls during
        physics updates.
        """
        self._queue.append((event, kwargs))

    def flush(self) -> None:
        """Dispatch all queued events.  Call once per frame after update."""
        while self._queue:
            event, kwargs = self._queue.pop(0)
            self.publish(event, **kwargs)

    def clear(self) -> None:
        """Remove all listeners.  Used when transitioning game states."""
        self._listeners.clear()
        self._queue.clear()
