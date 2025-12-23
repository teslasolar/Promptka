"""
PackML State Machine - ISA-88/PackML state model.

States:
  STOPPED ⟷ IDLE ⟷ STARTING → EXECUTE → COMPLETING → COMPLETE → RESETTING → IDLE
                ↓           ↓
            ABORTING → ABORTED → CLEARING → STOPPED
                ↓
            HOLDING → HELD → UNHOLDING → EXECUTE

Commands:
  start, stop, hold, unhold, abort, reset, clear
"""

from __future__ import annotations

import logging
from enum import Enum
from typing import Callable, Optional

log = logging.getLogger(__name__)


class PackMLState(str, Enum):
    """PackML state values."""
    # Base states
    STOPPED = "stopped"
    IDLE = "idle"

    # Starting states
    STARTING = "starting"
    EXECUTE = "execute"

    # Completing states
    COMPLETING = "completing"
    COMPLETE = "complete"
    RESETTING = "resetting"

    # Holding states
    HOLDING = "holding"
    HELD = "held"
    UNHOLDING = "unholding"

    # Abort states
    ABORTING = "aborting"
    ABORTED = "aborted"
    CLEARING = "clearing"


class PackMLCommand(str, Enum):
    """PackML commands."""
    START = "start"
    STOP = "stop"
    HOLD = "hold"
    UNHOLD = "unhold"
    ABORT = "abort"
    RESET = "reset"
    CLEAR = "clear"
    COMPLETE = "complete"  # Internal - signaled when phase completes


# Valid state transitions
TRANSITIONS: dict[PackMLState, dict[PackMLCommand, PackMLState]] = {
    PackMLState.STOPPED: {
        PackMLCommand.RESET: PackMLState.RESETTING,
    },
    PackMLState.IDLE: {
        PackMLCommand.START: PackMLState.STARTING,
        PackMLCommand.STOP: PackMLState.STOPPED,
    },
    PackMLState.STARTING: {
        PackMLCommand.COMPLETE: PackMLState.EXECUTE,
        PackMLCommand.HOLD: PackMLState.HOLDING,
        PackMLCommand.ABORT: PackMLState.ABORTING,
        PackMLCommand.STOP: PackMLState.STOPPED,
    },
    PackMLState.EXECUTE: {
        PackMLCommand.COMPLETE: PackMLState.COMPLETING,
        PackMLCommand.HOLD: PackMLState.HOLDING,
        PackMLCommand.ABORT: PackMLState.ABORTING,
        PackMLCommand.STOP: PackMLState.STOPPED,
    },
    PackMLState.COMPLETING: {
        PackMLCommand.COMPLETE: PackMLState.COMPLETE,
        PackMLCommand.ABORT: PackMLState.ABORTING,
    },
    PackMLState.COMPLETE: {
        PackMLCommand.RESET: PackMLState.RESETTING,
        PackMLCommand.STOP: PackMLState.STOPPED,
    },
    PackMLState.RESETTING: {
        PackMLCommand.COMPLETE: PackMLState.IDLE,
        PackMLCommand.ABORT: PackMLState.ABORTING,
        PackMLCommand.STOP: PackMLState.STOPPED,
    },
    PackMLState.HOLDING: {
        PackMLCommand.COMPLETE: PackMLState.HELD,
        PackMLCommand.ABORT: PackMLState.ABORTING,
    },
    PackMLState.HELD: {
        PackMLCommand.UNHOLD: PackMLState.UNHOLDING,
        PackMLCommand.ABORT: PackMLState.ABORTING,
        PackMLCommand.STOP: PackMLState.STOPPED,
    },
    PackMLState.UNHOLDING: {
        PackMLCommand.COMPLETE: PackMLState.EXECUTE,
        PackMLCommand.HOLD: PackMLState.HOLDING,
        PackMLCommand.ABORT: PackMLState.ABORTING,
    },
    PackMLState.ABORTING: {
        PackMLCommand.COMPLETE: PackMLState.ABORTED,
    },
    PackMLState.ABORTED: {
        PackMLCommand.CLEAR: PackMLState.CLEARING,
    },
    PackMLState.CLEARING: {
        PackMLCommand.COMPLETE: PackMLState.STOPPED,
        PackMLCommand.ABORT: PackMLState.ABORTING,
    },
}

# Acting states (transient, require completion)
ACTING_STATES = {
    PackMLState.STARTING,
    PackMLState.COMPLETING,
    PackMLState.RESETTING,
    PackMLState.HOLDING,
    PackMLState.UNHOLDING,
    PackMLState.ABORTING,
    PackMLState.CLEARING,
}


class PackMLStateMachine:
    """
    PackML state machine implementation.

    Manages state transitions according to PackML/ISA-88 model.
    """

    def __init__(self) -> None:
        self._state = PackMLState.STOPPED
        self._prev_state: Optional[PackMLState] = None
        self._on_state_change: list[Callable[[PackMLState, PackMLState], None]] = []
        self._acting_timer: int = 0
        self._acting_duration: int = 10  # Ticks for acting states

    @property
    def state(self) -> PackMLState:
        """Current state."""
        return self._state

    @property
    def prev_state(self) -> Optional[PackMLState]:
        """Previous state."""
        return self._prev_state

    @property
    def is_acting(self) -> bool:
        """Check if in an acting (transient) state."""
        return self._state in ACTING_STATES

    def on_state_change(
        self, callback: Callable[[PackMLState, PackMLState], None]
    ) -> Callable[[], None]:
        """Subscribe to state changes. Returns unsubscribe function."""
        self._on_state_change.append(callback)
        return lambda: self._on_state_change.remove(callback)

    def _transition(self, new_state: PackMLState) -> bool:
        """Execute state transition."""
        old_state = self._state
        self._prev_state = old_state
        self._state = new_state

        log.info(f"State: {old_state.value} → {new_state.value}")

        # Reset acting timer for transient states
        if new_state in ACTING_STATES:
            self._acting_timer = 0

        # Notify subscribers
        for callback in self._on_state_change:
            try:
                callback(old_state, new_state)
            except Exception as e:
                log.error(f"State change callback error: {e}")

        return True

    def _try_command(self, command: PackMLCommand) -> bool:
        """Try to execute a command."""
        transitions = TRANSITIONS.get(self._state, {})
        new_state = transitions.get(command)

        if new_state:
            return self._transition(new_state)
        else:
            log.warning(
                f"Invalid command {command.value} in state {self._state.value}"
            )
            return False

    # Public command methods
    def start(self) -> bool:
        """Start command."""
        return self._try_command(PackMLCommand.START)

    def stop(self) -> bool:
        """Stop command."""
        return self._try_command(PackMLCommand.STOP)

    def hold(self) -> bool:
        """Hold command."""
        return self._try_command(PackMLCommand.HOLD)

    def unhold(self) -> bool:
        """Unhold command."""
        return self._try_command(PackMLCommand.UNHOLD)

    def abort(self) -> bool:
        """Abort command."""
        return self._try_command(PackMLCommand.ABORT)

    def reset(self) -> bool:
        """Reset command."""
        if self._state == PackMLState.STOPPED:
            return self._try_command(PackMLCommand.RESET)
        elif self._state == PackMLState.COMPLETE:
            return self._try_command(PackMLCommand.RESET)
        return False

    def clear(self) -> bool:
        """Clear command (from ABORTED)."""
        return self._try_command(PackMLCommand.CLEAR)

    def complete(self) -> bool:
        """Signal completion of acting state."""
        return self._try_command(PackMLCommand.COMPLETE)

    def tick(self) -> None:
        """
        Process one tick of the state machine.

        For acting states, automatically completes after duration.
        Override this in subclass for custom logic.
        """
        if self._state in ACTING_STATES:
            self._acting_timer += 1
            if self._acting_timer >= self._acting_duration:
                self.complete()

    def force_state(self, state: PackMLState) -> None:
        """Force state (for testing/recovery only)."""
        log.warning(f"Forcing state to {state.value}")
        self._transition(state)

    def get_available_commands(self) -> list[PackMLCommand]:
        """Get list of valid commands in current state."""
        transitions = TRANSITIONS.get(self._state, {})
        return list(transitions.keys())

    def to_dict(self) -> dict:
        """Serialize state machine."""
        return {
            "state": self._state.value,
            "prev_state": self._prev_state.value if self._prev_state else None,
            "is_acting": self.is_acting,
            "available_commands": [c.value for c in self.get_available_commands()],
        }
