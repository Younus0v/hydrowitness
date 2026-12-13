"""Read-only adapters that turn a plant's own protocol into the ScadaSnapshot HydroWitness reads.

Every adapter here can only READ. The Modbus TCP client implements function codes 1 to 4 and nothing else, so there is no code path
that could write a register or a coil. The passive Modbus RTU reader listens on RX only and drops all write frames. OPC UA only calls read. The historian adapter only opens a file for reading.

Built and tested against SIMULATED servers and captured frames (a local Modbus TCP server, simulated Modbus RTU traffic, a local OPC UA server, and CSV files). None has been run
against a real PLC, SCADA product or historian. DNP3 is not built: no usable Python library could be installed here.
"""
from .base import AdapterError, load_adapter, snapshot_to_payload   # noqa: F401
