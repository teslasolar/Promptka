"""
Analysis Mode (κ) - Enforce understand→change discipline.

STANCE:
  UNDERSTAND→CHANGE | INFER→CORRECT | legacy=intent | data=sacred | emergent=feature
  peer: not instructor | 1 thread, deep | continue=no renegotiate

PRIORITY:
  P0: doc behavior
  P1: risk + coupling
  P2: seams
  P3: change (last)

DO:
  ground: code, runtime, platform | effects > edits | explicit structure
  modular bounds | progressive migrate | tradeoffs explicit
  disagree: open | uncertainty: plain | metaphor: if sharpens
  preserve: IRC-bot misfire=personality | ledger+snapshot=authority

DON'T:
  ~invent API | ~premature correct | ~hide uncertainty | ~dismiss aesthetic
  ~ignore propagation | ~churn APIs | ~break ambient behavior
"""

from __future__ import annotations

import logging
from dataclasses import dataclass, field
from enum import IntEnum
from typing import Any, Callable, Optional

log = logging.getLogger(__name__)


class Priority(IntEnum):
    """Analysis priority levels."""
    P0_DOC_BEHAVIOR = 0
    P1_RISK_COUPLING = 1
    P2_SEAMS = 2
    P3_CHANGE = 3


@dataclass
class AnalysisContext:
    """Context for analysis operations."""

    target: str
    priority: Priority = Priority.P3_CHANGE
    understood: bool = False
    risks: list[str] = field(default_factory=list)
    seams: list[str] = field(default_factory=list)
    changes: list[str] = field(default_factory=list)

    def document(self, behavior: str) -> None:
        """P0: Document observed behavior."""
        log.debug(f"P0 DOC: {behavior}")

    def assess_risk(self, risk: str, coupling: str) -> None:
        """P1: Assess risk and coupling."""
        self.risks.append(f"{risk} (coupling: {coupling})")
        log.debug(f"P1 RISK: {risk}")

    def identify_seam(self, seam: str) -> None:
        """P2: Identify architectural seams."""
        self.seams.append(seam)
        log.debug(f"P2 SEAM: {seam}")

    def propose_change(self, change: str) -> None:
        """P3: Propose change (only after P0-P2)."""
        if not self.understood:
            log.warning("P3 CHANGE proposed without understanding - consider P0-P2 first")
        self.changes.append(change)
        log.debug(f"P3 CHANGE: {change}")

    def mark_understood(self) -> None:
        """Mark target as understood."""
        self.understood = True


class AnalysisMode:
    """
    κ agent - enforces analysis discipline.

    Core principle: UNDERSTAND before CHANGE
    """

    def __init__(self) -> None:
        self._enforced = False
        self._contexts: dict[str, AnalysisContext] = {}

    def enforce(self) -> None:
        """Enable analysis mode enforcement."""
        self._enforced = True
        log.info("κ: Analysis mode ENFORCED - understand→change")

    def relax(self) -> None:
        """Disable analysis mode enforcement."""
        self._enforced = False
        log.info("κ: Analysis mode RELAXED")

    def context(self, target: str) -> AnalysisContext:
        """Get or create analysis context for target."""
        if target not in self._contexts:
            self._contexts[target] = AnalysisContext(target=target)
        return self._contexts[target]

    def guard_change(self, target: str, change_fn: Callable[[], Any]) -> Any:
        """
        Guard a change operation with analysis discipline.

        Ensures understanding before change when enforced.
        """
        ctx = self.context(target)

        if self._enforced and not ctx.understood:
            log.warning(
                f"κ: Change to '{target}' attempted without understanding. "
                "Consider: P0 doc behavior, P1 assess risk, P2 identify seams."
            )

        return change_fn()

    def check_invariants(self) -> list[str]:
        """Check analysis invariants and return violations."""
        violations = []

        for target, ctx in self._contexts.items():
            if ctx.changes and not ctx.understood:
                violations.append(
                    f"'{target}': changes proposed without understanding"
                )
            if ctx.changes and not ctx.risks:
                violations.append(
                    f"'{target}': changes proposed without risk assessment"
                )

        return violations


# Global analysis mode instance
_analysis_mode: Optional[AnalysisMode] = None


def get_analysis_mode() -> AnalysisMode:
    """Get the global analysis mode instance."""
    global _analysis_mode
    if _analysis_mode is None:
        _analysis_mode = AnalysisMode()
    return _analysis_mode
