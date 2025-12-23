"""
Konomi Industrial Engine - CLI entry point.

Usage:
    konomi                  # Start engine with default config
    konomi --config path    # Start with custom config
    konomi --demo           # Start with demo configuration
"""

import argparse
import asyncio
import logging
import sys


def setup_logging(level: str = "INFO") -> None:
    """Configure logging."""
    logging.basicConfig(
        level=getattr(logging, level.upper()),
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )


def get_demo_config() -> dict:
    """Get demo configuration."""
    return {
        "providers": {
            0: {"type": 0}  # SIM provider
        },
        "tags": {
            "tags": [
                {
                    "path": "Demo/Plant1/Area1/Reactor1/Temperature/PV",
                    "type": "float",
                    "eng_unit": "°C",
                    "eng_lo": 0,
                    "eng_hi": 150,
                    "provider_id": 0,
                    "addr": "sine",
                    "alarm": {"enable": True, "hi": 100, "hihi": 120, "priority": 2},
                    "hist": {"enable": True, "deadband": 0.5},
                },
                {
                    "path": "Demo/Plant1/Area1/Reactor1/Pressure/PV",
                    "type": "float",
                    "eng_unit": "bar",
                    "eng_lo": 0,
                    "eng_hi": 10,
                    "provider_id": 0,
                    "addr": "random",
                },
                {
                    "path": "Demo/Plant1/Area1/Reactor1/Level/PV",
                    "type": "float",
                    "eng_unit": "%",
                    "eng_lo": 0,
                    "eng_hi": 100,
                    "provider_id": 0,
                    "addr": "ramp",
                },
                {
                    "path": "Demo/Plant1/Area1/Reactor1/Agitator/Running",
                    "type": "bool",
                    "provider_id": 0,
                    "addr": "static",
                },
            ]
        },
        "equipment": {
            "equipment": [
                {
                    "path": "Demo/Plant1",
                    "name": "Demo Plant",
                    "type": "site",
                },
                {
                    "path": "Demo/Plant1/Area1",
                    "name": "Process Area 1",
                    "type": "area",
                    "parent": "Demo/Plant1",
                },
                {
                    "path": "Demo/Plant1/Area1/Reactor1",
                    "name": "Reactor 1",
                    "type": "unit",
                    "parent": "Demo/Plant1/Area1",
                    "tags": {
                        "pv": {
                            "temperature": "Demo/Plant1/Area1/Reactor1/Temperature/PV",
                            "pressure": "Demo/Plant1/Area1/Reactor1/Pressure/PV",
                            "level": "Demo/Plant1/Area1/Reactor1/Level/PV",
                        },
                        "sts": {
                            "agitator": "Demo/Plant1/Area1/Reactor1/Agitator/Running",
                        },
                    },
                    "procedures": ["heat_cool", "batch_react"],
                },
            ]
        },
        "recipes": {
            "recipes": [
                {
                    "id": "demo_batch",
                    "name": "Demo Batch Process",
                    "product": "Widget",
                    "batch_size": 100,
                    "batch_size_unit": "kg",
                    "allocations": {
                        "reactor": "Demo/Plant1/Area1/Reactor1",
                    },
                },
            ]
        },
        "alarms": {
            "alarms": [
                {
                    "tag": "Demo/Plant1/Area1/Reactor1/Temperature/PV",
                    "type": "hi",
                    "priority": 2,
                    "setpoint": 100.0,
                    "deadband": 2.0,
                    "message": "Reactor temperature high",
                    "consequence": "Product quality impact",
                    "response": "Check cooling system",
                },
                {
                    "tag": "Demo/Plant1/Area1/Reactor1/Temperature/PV",
                    "type": "hihi",
                    "priority": 1,
                    "setpoint": 120.0,
                    "message": "Reactor temperature very high",
                    "consequence": "Safety risk",
                    "response": "Emergency shutdown if not decreasing",
                },
            ]
        },
        "historian": {
            "compression_deviation": 0.01,
            "buffer_size": 50,
        },
        "hmi": {
            "views": [
                {
                    "id": "overview",
                    "name": "Plant Overview",
                    "level": 1,
                    "path": "Demo/Plant1",
                },
                {
                    "id": "reactor1_faceplate",
                    "name": "Reactor 1",
                    "level": 3,
                    "path": "Demo/Plant1/Area1/Reactor1",
                    "navigation": {"parent": "overview"},
                },
            ]
        },
        "comm": {
            "opcua": {"enabled": False},
            "mqtt": {"enabled": False},
        },
    }


async def run_engine(config: dict) -> None:
    """Run the industrial engine."""
    from konomi_industrial.engine import boot, run

    # Boot the engine
    konomi = await boot(config)

    # Run forever
    print("\n🏭 Konomi Industrial Engine running. Press Ctrl+C to stop.\n")

    try:
        await run(konomi)
    except KeyboardInterrupt:
        print("\n\n🛑 Shutting down...")
        await konomi.stop()


def main() -> int:
    """Main entry point."""
    parser = argparse.ArgumentParser(
        description="Konomi Industrial Engine - ISA-compliant automation",
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument(
        "--config",
        type=str,
        help="Path to configuration file (JSON or YAML)",
    )
    parser.add_argument(
        "--demo",
        action="store_true",
        help="Run with demo configuration",
    )
    parser.add_argument(
        "--log-level",
        type=str,
        default="INFO",
        choices=["DEBUG", "INFO", "WARNING", "ERROR"],
        help="Logging level",
    )

    args = parser.parse_args()
    setup_logging(args.log_level)

    # Get configuration
    if args.demo:
        config = get_demo_config()
    elif args.config:
        import json
        with open(args.config) as f:
            config = json.load(f)
    else:
        config = get_demo_config()  # Default to demo

    # Run
    try:
        asyncio.run(run_engine(config))
    except KeyboardInterrupt:
        pass

    return 0


if __name__ == "__main__":
    sys.exit(main())
