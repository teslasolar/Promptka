"""
Standard Phase Implementations.

Each phase implements the async logic for controlling equipment
during batch execution.
"""

from __future__ import annotations

import asyncio
import logging
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from konomi_industrial.equipment.model import Equipment
    from konomi_industrial.recipe.model import PhaseParams

log = logging.getLogger(__name__)


async def FillPhase(equipment: Equipment, params: PhaseParams) -> None:
    """
    Fill phase - fill vessel to target level.

    Parameters:
        target_level: Target fill level (%)
        inlet_valve: Valve tag path
        level_tag: Level PV tag path
        timeout: Max fill time (seconds)
    """
    target = params.get("target_level", 80.0)
    timeout = params.get("timeout", 300)

    log.info(f"Fill: target={target}%")

    # Open inlet valve
    equipment.set_tag_value("cmd", "inlet_valve", True)

    # Wait for level
    elapsed = 0
    while elapsed < timeout:
        level = equipment.get_tag_value("pv", "level") or 0
        if level >= target:
            break
        await asyncio.sleep(1)
        elapsed += 1

    # Close inlet valve
    equipment.set_tag_value("cmd", "inlet_valve", False)
    log.info(f"Fill complete: {elapsed}s")


async def DrainPhase(equipment: Equipment, params: PhaseParams) -> None:
    """
    Drain phase - empty vessel.

    Parameters:
        target_level: Target level (%)
        outlet_valve: Valve tag path
        timeout: Max drain time (seconds)
    """
    target = params.get("target_level", 5.0)
    timeout = params.get("timeout", 300)

    log.info(f"Drain: target={target}%")

    # Open outlet valve
    equipment.set_tag_value("cmd", "outlet_valve", True)

    # Wait for level
    elapsed = 0
    while elapsed < timeout:
        level = equipment.get_tag_value("pv", "level") or 100
        if level <= target:
            break
        await asyncio.sleep(1)
        elapsed += 1

    # Close outlet valve
    equipment.set_tag_value("cmd", "outlet_valve", False)
    log.info(f"Drain complete: {elapsed}s")


async def HeatPhase(equipment: Equipment, params: PhaseParams) -> None:
    """
    Heat phase - heat to target temperature.

    Parameters:
        target_temp: Target temperature
        ramp_rate: Heating rate (deg/min)
        timeout: Max heat time (seconds)
    """
    target = params.get("target_temp", 80.0)
    timeout = params.get("timeout", 600)

    log.info(f"Heat: target={target}")

    # Set temperature setpoint
    equipment.set_tag_value("sp", "temperature", target)

    # Enable heating
    equipment.set_tag_value("cmd", "heater", True)

    # Wait for temperature
    elapsed = 0
    while elapsed < timeout:
        temp = equipment.get_tag_value("pv", "temperature") or 0
        if temp >= target - 1.0:  # 1 degree tolerance
            break
        await asyncio.sleep(1)
        elapsed += 1

    log.info(f"Heat complete: {elapsed}s")


async def CoolPhase(equipment: Equipment, params: PhaseParams) -> None:
    """
    Cool phase - cool to target temperature.

    Parameters:
        target_temp: Target temperature
        timeout: Max cool time (seconds)
    """
    target = params.get("target_temp", 25.0)
    timeout = params.get("timeout", 600)

    log.info(f"Cool: target={target}")

    # Disable heating
    equipment.set_tag_value("cmd", "heater", False)

    # Enable cooling
    equipment.set_tag_value("cmd", "cooler", True)

    # Wait for temperature
    elapsed = 0
    while elapsed < timeout:
        temp = equipment.get_tag_value("pv", "temperature") or 100
        if temp <= target + 1.0:
            break
        await asyncio.sleep(1)
        elapsed += 1

    # Disable cooling
    equipment.set_tag_value("cmd", "cooler", False)
    log.info(f"Cool complete: {elapsed}s")


async def MixPhase(equipment: Equipment, params: PhaseParams) -> None:
    """
    Mix phase - agitate for duration.

    Parameters:
        duration: Mix time (seconds)
        speed: Agitator speed (RPM)
    """
    duration = params.get("duration", 60)
    speed = params.get("speed", 100)

    log.info(f"Mix: duration={duration}s, speed={speed}")

    # Set agitator speed
    equipment.set_tag_value("sp", "agitator_speed", speed)

    # Start agitator
    equipment.set_tag_value("cmd", "agitator", True)

    # Wait for duration
    await asyncio.sleep(duration)

    # Stop agitator
    equipment.set_tag_value("cmd", "agitator", False)
    log.info("Mix complete")


async def TransferPhase(equipment: Equipment, params: PhaseParams) -> None:
    """
    Transfer phase - move material between units.

    Parameters:
        source_valve: Source valve tag
        dest_valve: Destination valve tag
        pump: Transfer pump tag
        volume: Transfer volume
        timeout: Max transfer time (seconds)
    """
    volume = params.get("volume", 100)
    timeout = params.get("timeout", 300)

    log.info(f"Transfer: volume={volume}")

    # Open valves
    equipment.set_tag_value("cmd", "source_valve", True)
    equipment.set_tag_value("cmd", "dest_valve", True)

    # Start pump
    equipment.set_tag_value("cmd", "transfer_pump", True)

    # Wait for transfer (simplified - would monitor flow totalizer)
    await asyncio.sleep(min(timeout, volume / 10))

    # Stop pump and close valves
    equipment.set_tag_value("cmd", "transfer_pump", False)
    equipment.set_tag_value("cmd", "source_valve", False)
    equipment.set_tag_value("cmd", "dest_valve", False)
    log.info("Transfer complete")


async def WaitPhase(equipment: Equipment, params: PhaseParams) -> None:
    """
    Wait phase - time delay.

    Parameters:
        duration: Wait time (seconds)
    """
    duration = params.get("duration", 60)
    log.info(f"Wait: {duration}s")
    await asyncio.sleep(duration)
    log.info("Wait complete")


async def CIPPhase(equipment: Equipment, params: PhaseParams) -> None:
    """
    CIP (Clean-in-Place) phase.

    Parameters:
        rinse_time: Rinse duration (seconds)
        wash_time: Wash duration (seconds)
        sanitize_time: Sanitize duration (seconds)
    """
    rinse_time = params.get("rinse_time", 60)
    wash_time = params.get("wash_time", 120)
    sanitize_time = params.get("sanitize_time", 60)

    log.info("CIP: starting")

    # Rinse cycle
    equipment.set_tag_value("cmd", "cip_rinse", True)
    await asyncio.sleep(rinse_time)
    equipment.set_tag_value("cmd", "cip_rinse", False)

    # Wash cycle
    equipment.set_tag_value("cmd", "cip_wash", True)
    await asyncio.sleep(wash_time)
    equipment.set_tag_value("cmd", "cip_wash", False)

    # Sanitize cycle
    equipment.set_tag_value("cmd", "cip_sanitize", True)
    await asyncio.sleep(sanitize_time)
    equipment.set_tag_value("cmd", "cip_sanitize", False)

    log.info("CIP complete")
