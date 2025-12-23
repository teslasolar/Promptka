"""
Calculated Provider - Expression-based virtual tags.

Provider ID: 5
Purpose: Derived values, unit conversions, aggregations

Features:
- Expression evaluation
- Multiple input tags
- Configurable update rate
- Math operations
"""

from __future__ import annotations

import logging
import math
import operator
from typing import TYPE_CHECKING, Any, Callable, Optional

from konomi_industrial.tags.providers.base import Provider

if TYPE_CHECKING:
    from konomi_industrial.tags.tagdb import Tag, TagDB

log = logging.getLogger(__name__)


# Safe math operations
SAFE_OPS: dict[str, Callable] = {
    # Arithmetic
    "+": operator.add,
    "-": operator.sub,
    "*": operator.mul,
    "/": operator.truediv,
    "//": operator.floordiv,
    "%": operator.mod,
    "**": operator.pow,
    # Comparison
    "==": operator.eq,
    "!=": operator.ne,
    "<": operator.lt,
    "<=": operator.le,
    ">": operator.gt,
    ">=": operator.ge,
    # Logic
    "and": operator.and_,
    "or": operator.or_,
    "not": operator.not_,
    # Math functions
    "abs": abs,
    "min": min,
    "max": max,
    "round": round,
    "sqrt": math.sqrt,
    "sin": math.sin,
    "cos": math.cos,
    "tan": math.tan,
    "log": math.log,
    "log10": math.log10,
    "exp": math.exp,
    "pow": math.pow,
    "floor": math.floor,
    "ceil": math.ceil,
}


class CalcProvider(Provider):
    """Calculated/expression-based data provider."""

    def __init__(self, provider_id: int, config: dict) -> None:
        super().__init__(provider_id, config)
        self._tagdb: Optional[TagDB] = None
        self._expressions: dict[str, dict] = {}
        self._rate_ms = config.get("rate_ms", 1000)

    def bind_tagdb(self, tagdb: TagDB) -> None:
        """Bind to TagDB for input resolution."""
        self._tagdb = tagdb

    def register_tag(self, tag: Tag) -> None:
        """Register tag and parse its expression."""
        super().register_tag(tag)
        self._expressions[tag.path] = self._parse_expression(tag.addr)

    def _parse_expression(self, addr: str) -> dict:
        """
        Parse calculation expression.

        Format: expression;input1,input2,...
        Examples:
            $input1 + $input2;Tank1/Level/PV,Tank2/Level/PV
            ($temp - 32) * 5/9;Reactor/Temp/PV
            max($a, $b, $c);Tag1,Tag2,Tag3
        """
        if not addr:
            return {"expr": "0", "inputs": []}

        parts = addr.split(";")
        expr = parts[0] if len(parts) > 0 else "0"
        inputs = parts[1].split(",") if len(parts) > 1 else []

        return {
            "expr": expr,
            "inputs": [inp.strip() for inp in inputs],
        }

    async def connect(self) -> bool:
        """No connection needed for calculations."""
        self._connected = True
        return True

    async def disconnect(self) -> None:
        """No disconnection needed."""
        self._connected = False

    async def read(self, tag: Tag) -> Any:
        """Evaluate expression to get current value."""
        expr_info = self._expressions.get(tag.path)
        if not expr_info or not self._tagdb:
            return None

        try:
            # Resolve input values
            variables = {}
            for i, input_path in enumerate(expr_info["inputs"]):
                input_tag = self._tagdb.get(input_path)
                if input_tag:
                    var_name = f"input{i + 1}"
                    variables[var_name] = input_tag.value or 0
                    # Also support named variables like $a, $b, $c
                    if i < 26:
                        variables[chr(ord('a') + i)] = input_tag.value or 0

            # Evaluate expression
            value = self._evaluate(expr_info["expr"], variables)
            return value

        except Exception as e:
            log.error(f"Calc expression error for {tag.path}: {e}")
            return None

    async def write(self, tag: Tag, value: Any) -> bool:
        """Calculated tags are read-only."""
        log.warning(f"Cannot write to calculated tag: {tag.path}")
        return False

    def _evaluate(self, expr: str, variables: dict) -> Any:
        """
        Safely evaluate expression.

        Supports:
        - Variables: $varname or just varname
        - Operators: +, -, *, /, //, %, **
        - Functions: abs, min, max, sqrt, sin, cos, etc.
        """
        # Replace $variable with variable value
        for var, val in variables.items():
            expr = expr.replace(f"${var}", str(val))
            expr = expr.replace(f"${var.upper()}", str(val))

        # Safe evaluation with limited namespace
        safe_namespace = {
            **SAFE_OPS,
            **variables,
            "pi": math.pi,
            "e": math.e,
            "true": True,
            "false": False,
            "True": True,
            "False": False,
        }

        try:
            # Use eval with restricted namespace
            # Note: In production, use a proper expression parser
            result = eval(expr, {"__builtins__": {}}, safe_namespace)
            return result
        except Exception as e:
            log.error(f"Expression eval error '{expr}': {e}")
            return None

    async def poll(self) -> None:
        """Update all calculated tags."""
        for tag in self._tags.values():
            try:
                value = await self.read(tag)
                if value is not None:
                    from konomi_industrial.tags.tagdb import Quality
                    tag.update(value, Quality.GOOD)
            except Exception as e:
                log.error(f"Calc poll error for {tag.path}: {e}")
