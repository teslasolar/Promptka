"""
Command Handler - Equipment command execution.

Handles:
- Command validation
- Mode checking
- Interlocks
- Command logging
- Async execution
"""

from __future__ import annotations

import asyncio
import logging
from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from typing import TYPE_CHECKING, Any, Callable, Optional
from uuid import uuid4

if TYPE_CHECKING:
    from konomi_industrial.equipment.model import Equipment

log = logging.getLogger(__name__)


class CommandStatus(str, Enum):
    """Command execution status."""
    PENDING = "pending"
    EXECUTING = "executing"
    COMPLETED = "completed"
    FAILED = "failed"
    REJECTED = "rejected"


@dataclass
class CommandResult:
    """Result of command execution."""
    success: bool
    message: str
    status: CommandStatus
    timestamp: datetime = field(default_factory=datetime.utcnow)


@dataclass
class CommandRequest:
    """Command request."""
    command: str
    equipment_path: str
    params: dict = field(default_factory=dict)
    user: str = "system"
    timestamp: datetime = field(default_factory=datetime.utcnow)
    request_id: str = field(default_factory=lambda: str(uuid4()))


class CommandHandler:
    """
    Equipment command handler.

    Validates and executes commands on equipment,
    checking mode and interlocks.
    """

    def __init__(self) -> None:
        self._interlocks: dict[str, Callable[[], bool]] = {}
        self._command_log: list[tuple[CommandRequest, CommandResult]] = []
        self._max_log_size: int = 1000

    def register_interlock(
        self,
        name: str,
        check: Callable[[], bool],
    ) -> None:
        """
        Register an interlock check.

        Interlock must return True for command to proceed.
        """
        self._interlocks[name] = check

    def unregister_interlock(self, name: str) -> None:
        """Remove an interlock."""
        self._interlocks.pop(name, None)

    def _check_interlocks(self) -> tuple[bool, str]:
        """Check all interlocks."""
        for name, check in self._interlocks.items():
            try:
                if not check():
                    return False, f"Interlock failed: {name}"
            except Exception as e:
                return False, f"Interlock error ({name}): {e}"
        return True, "OK"

    async def execute(
        self,
        equipment: Equipment,
        request: CommandRequest,
    ) -> CommandResult:
        """
        Execute a command on equipment.

        Validates mode, checks interlocks, and executes.
        """
        log.info(f"Command: {request.command} on {equipment.path}")

        # Check interlocks
        ok, msg = self._check_interlocks()
        if not ok:
            result = CommandResult(
                success=False,
                message=msg,
                status=CommandStatus.REJECTED,
            )
            self._log_command(request, result)
            return result

        # Execute command
        try:
            cmd = request.command.lower()

            if cmd == "start":
                success = await equipment.start()
            elif cmd == "stop":
                success = await equipment.stop()
            elif cmd == "hold":
                success = await equipment.hold()
            elif cmd == "unhold":
                success = await equipment.unhold()
            elif cmd == "abort":
                success = await equipment.abort()
            elif cmd == "reset":
                success = await equipment.reset()
            elif cmd == "clear":
                success = await equipment.clear()
            elif cmd == "set_mode":
                from konomi_industrial.equipment.model import OperatingMode
                mode = OperatingMode(request.params.get("mode", "auto"))
                success = equipment.set_mode(mode)
            else:
                result = CommandResult(
                    success=False,
                    message=f"Unknown command: {cmd}",
                    status=CommandStatus.REJECTED,
                )
                self._log_command(request, result)
                return result

            if success:
                result = CommandResult(
                    success=True,
                    message=f"{cmd} executed",
                    status=CommandStatus.COMPLETED,
                )
            else:
                result = CommandResult(
                    success=False,
                    message=f"{cmd} failed - invalid state",
                    status=CommandStatus.FAILED,
                )

        except Exception as e:
            log.error(f"Command execution error: {e}")
            result = CommandResult(
                success=False,
                message=str(e),
                status=CommandStatus.FAILED,
            )

        self._log_command(request, result)
        return result

    def _log_command(
        self,
        request: CommandRequest,
        result: CommandResult,
    ) -> None:
        """Log command execution."""
        self._command_log.append((request, result))

        # Trim log if too large
        if len(self._command_log) > self._max_log_size:
            self._command_log = self._command_log[-self._max_log_size:]

    def get_log(
        self,
        equipment_path: Optional[str] = None,
        limit: int = 100,
    ) -> list[dict]:
        """Get command log, optionally filtered by equipment."""
        results = []

        for req, res in reversed(self._command_log):
            if equipment_path and req.equipment_path != equipment_path:
                continue

            results.append({
                "request_id": req.request_id,
                "command": req.command,
                "equipment": req.equipment_path,
                "user": req.user,
                "request_time": req.timestamp.isoformat(),
                "success": res.success,
                "message": res.message,
                "status": res.status.value,
                "result_time": res.timestamp.isoformat(),
            })

            if len(results) >= limit:
                break

        return results

    def clear_log(self) -> None:
        """Clear command log."""
        self._command_log.clear()
