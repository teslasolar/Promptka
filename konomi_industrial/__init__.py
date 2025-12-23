"""
🏭 KONOMI INDUSTRIAL ENGINE 🏭

ISA-compliant industrial automation framework.

Standards:
- ISA-95: Enterprise-Control Integration
- ISA-88: Batch Control (S88)
- ISA-101: HMI Design
- ISA-18.2: Alarm Management
- OPC-UA: Industrial Communication
- MQTT: Lightweight Messaging
- PackML: State Machine Model
"""

from konomi_industrial.engine import Konomi, boot, run, query

__version__ = "0.1.0"
__all__ = ["Konomi", "boot", "run", "query"]
