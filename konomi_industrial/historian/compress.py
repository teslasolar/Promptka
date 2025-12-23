"""
Data Compression - Swinging Door algorithm.

Swinging Door compression reduces data points while maintaining
data integrity within a specified deviation tolerance.

Algorithm:
1. Keep first point
2. For each new point, calculate upper and lower "doors"
3. If new point falls outside doors, save last point and reset
4. Continue until all points processed
"""

from __future__ import annotations

import logging
from dataclasses import dataclass
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from konomi_industrial.historian.store import DataPoint

log = logging.getLogger(__name__)


class SwingingDoorCompressor:
    """
    Swinging Door Trending (SDT) compression.

    Commonly used in industrial historians like OSIsoft PI.
    """

    def __init__(self, deviation: float = 0.01) -> None:
        """
        Initialize compressor.

        Args:
            deviation: Compression deviation as fraction of value (0.01 = 1%)
        """
        self._deviation = deviation

    def compress(self, points: list[DataPoint]) -> list[DataPoint]:
        """
        Compress a list of data points.

        Returns a reduced list preserving data within deviation tolerance.
        """
        if len(points) <= 2:
            return points

        result = [points[0]]  # Always keep first point

        # Initialize doors
        anchor = points[0]
        last_point = points[0]

        upper_slope = float("inf")
        lower_slope = float("-inf")

        for point in points[1:]:
            dt = (point.timestamp - anchor.timestamp).total_seconds()
            if dt == 0:
                continue

            # Calculate deviation threshold
            threshold = abs(anchor.value) * self._deviation
            if threshold < 0.001:
                threshold = 0.001  # Minimum threshold

            # Calculate slopes to current point
            upper = (point.value + threshold - anchor.value) / dt
            lower = (point.value - threshold - anchor.value) / dt

            # Check if point is within doors
            if lower > upper_slope or upper < lower_slope:
                # Point is outside doors - save last point and reset
                result.append(last_point)
                anchor = last_point
                upper_slope = float("inf")
                lower_slope = float("-inf")

                # Recalculate for current point
                dt = (point.timestamp - anchor.timestamp).total_seconds()
                if dt > 0:
                    threshold = abs(anchor.value) * self._deviation
                    if threshold < 0.001:
                        threshold = 0.001
                    upper_slope = (point.value + threshold - anchor.value) / dt
                    lower_slope = (point.value - threshold - anchor.value) / dt
            else:
                # Update doors
                upper_slope = min(upper_slope, upper)
                lower_slope = max(lower_slope, lower)

            last_point = point

        # Always keep last point
        if result[-1] != points[-1]:
            result.append(points[-1])

        compression_ratio = len(points) / len(result) if result else 1.0
        log.debug(
            f"Compressed {len(points)} → {len(result)} points "
            f"(ratio: {compression_ratio:.2f}x)"
        )

        return result

    def set_deviation(self, deviation: float) -> None:
        """Set compression deviation."""
        self._deviation = deviation


class DeadbandCompressor:
    """
    Simple deadband compression.

    Only stores points where value changes by more than deadband.
    """

    def __init__(self, deadband: float = 0.0) -> None:
        self._deadband = deadband

    def compress(self, points: list[DataPoint]) -> list[DataPoint]:
        """Apply deadband filtering."""
        if not points or self._deadband <= 0:
            return points

        result = [points[0]]
        last_value = points[0].value

        for point in points[1:]:
            if abs(point.value - last_value) >= self._deadband:
                result.append(point)
                last_value = point.value

        # Always include last point
        if result[-1] != points[-1]:
            result.append(points[-1])

        return result


class BoxcarCompressor:
    """
    Boxcar/Backslash compression.

    Stores points when value exceeds threshold from last stored value.
    """

    def __init__(self, threshold: float = 0.0) -> None:
        self._threshold = threshold

    def compress(self, points: list[DataPoint]) -> list[DataPoint]:
        """Apply boxcar filtering."""
        if not points or self._threshold <= 0:
            return points

        result = [points[0]]
        last_stored = points[0]

        for point in points[1:]:
            if abs(point.value - last_stored.value) >= self._threshold:
                result.append(point)
                last_stored = point

        # Always include last point
        if result[-1] != points[-1]:
            result.append(points[-1])

        return result
