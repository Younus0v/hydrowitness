"""Read-only adapters that turn a plant's own protocol into the ScadaSnapshot HydroWitness reads.

Every adapter here can only READ. The Modbus client implements function codes 1 to 4 and nothing else, so there is no code path
that could write a register or a coil. OPC UA only calls read. The historian adapter only opens a file for reading.

Built and tested against SIMULATED servers (a local Modbus TCP server, a local OPC UA server, a CSV file). None has been run
against a real PLC, SCADA product or historian. DNP3 is not built: no usable Python library could be installed here.
"""
from .base import AdapterError, load_adapter, snapshot_to_payload   # noqa: F401
