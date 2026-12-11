"""Async BLE access to Mendi V4 optical frames and battery readings.

This module implements Bluetooth Low Energy discovery, GATT session management,
battery decoding, and bounded asynchronous frame streaming over the Mendi V4
custom GATT service (``fc3eabb0-c6c4-49e6-922a-6e551c455af5``).
"""

import asyncio
import logging
import sys
from collections.abc import AsyncIterator
from contextlib import AsyncExitStack, asynccontextmanager
from dataclasses import dataclass
from math import isfinite
from time import perf_counter_ns

from bleak import BleakClient, BleakScanner
from bleak.backends.characteristic import BleakGATTCharacteristic
from bleak.backends.device import BLEDevice
from bleak.backends.scanner import AdvertisementData

from .mendi_v4_pb2 import Adc, Frame


@dataclass(frozen=True, slots=True)
class TimedFrame:
    """One decoded notification with host-side metadata.

    Attributes:
        frame: Decoded ABB1 sensor message.
        received_ns: Host perf_counter_ns() at callback entry.
        sequence_number: One-based callback count for this subscription.
        queue_dropped_total: Cumulative host queue evictions at dequeue time.
    """

    frame: Frame
    received_ns: int
    sequence_number: int
    queue_dropped_total: int

SERVICE = "fc3eabb0-c6c4-49e6-922a-6e551c455af5"
"""Primary BLE GATT service UUID advertised and exposed by Mendi V4 headbands."""

FRAME = "fc3eabb1-c6c4-49e6-922a-6e551c455af5"
"""ABB1 GATT characteristic UUID carrying serialized :class:`Frame` messages (Read, Notify)."""

SENSOR = "fc3eabb2-c6c4-49e6-922a-6e551c455af5"
CALIBRATION = "fc3eabb6-c6c4-49e6-922a-6e551c455af5"

# Sensor protobuf writes captured during training with the Android app (FW 1.0.1).
# Field 2 is address 0x1e. Field 3 is fixed32 data, omitted for zero.
_START_OPTICAL = bytes.fromhex("10 1e 1d 00 01 00 00")
_STOP_OPTICAL = bytes.fromhex("10 1e")

ADC = "fc3eabb4-c6c4-49e6-922a-6e551c455af5"
"""ABB4 GATT characteristic UUID carrying serialized ``Adc`` battery telemetry (Read, Notify)."""

DIAGNOSTICS = "fc3eabb5-c6c4-49e6-922a-6e551c455af5"
"""ABB5 GATT characteristic UUID for diagnostics notifications used by the comparison tool."""


@dataclass(frozen=True, slots=True)
class Battery:
    """Battery voltage and charging status reported by the headband on ABB4.

    Attributes:
        voltage_mv: Measured battery potential in millivolts (mV). Always positive
            when decoded via :meth:`decode`.
        charging: ``True`` when the onboard charger is actively charging the cell.
        usb_connected: ``True`` when external USB power is detected.
    """

    voltage_mv: int
    charging: bool
    usb_connected: bool

    @property
    def percentage(self) -> int:
        """Estimated state of charge (0 to 100%) from linear voltage interpolation.

        Interpolates linearly between ``3600`` mV (``0%``) and ``4100`` mV (``100%``),
        rounding to the nearest integer percent via ``(voltage_mv - 3600 + 2) // 5``
        and clamping outside ``[0, 100]``.

        Returns:
            Rounded integer charge estimate between ``0`` and ``100`` inclusive.
        """
        return min(100, max(0, (self.voltage_mv - 3600 + 2) // 5))

    @classmethod
    def decode(cls, payload: bytes) -> "Battery":
        """Decode a raw ABB4 Protocol Buffers payload into a :class:`Battery` record.

        Args:
            payload: Raw wire bytes read from or notified by characteristic ``ABB4``.

        Returns:
            Immutable :class:`Battery` instance populated from the ``Adc`` message.

        Raises:
            ValueError: If ``voltage_mv`` is omitted or ``0`` in the decoded message.
            google.protobuf.message.DecodeError: If ``payload`` is not valid wire data.
        """
        adc = Adc.FromString(payload)
        if not adc.voltage_mv:
            raise ValueError("Battery message contains no usable voltage")
        return cls(adc.voltage_mv, adc.charging, adc.usb_connected)


def _matches(device: BLEDevice, adv: AdvertisementData) -> bool:
    """Return True if a BLE advertisement matches the Mendi V4 service or name prefix."""
    name = adv.local_name or device.name or ""
    return SERVICE in adv.service_uuids or name.casefold().startswith("mendi")


async def discover(timeout: float = 10.0) -> list[BLEDevice]:
    """Scan for nearby Mendi V4 headbands over Bluetooth LE.

    Matches peripherals that either advertise the Mendi V4 GATT service UUID
    (:data:`SERVICE`) or broadcast a local/device name starting with ``"Mendi"``
    (case-insensitive).

    Args:
        timeout: Scan duration in seconds before returning collected matches.

    Returns:
        List of matching :class:`bleak.backends.device.BLEDevice` records. Returns
        an empty list when no matching advertisements are observed during the scan.

    Raises:
        bleak.exc.BleakError: If the host Bluetooth adapter is unavailable, powered
            off, or lacks OS permissions.
    """
    found = await BleakScanner.discover(timeout=timeout, return_adv=True)
    return [device for device, adv in found.values() if _matches(device, adv)]


class Mendi:
    """Active BLE session with a connected Mendi V4 headband.

    Obtain a managed :class:`Mendi` instance using the :func:`connect` asynchronous
    context manager rather than instantiating this class directly, unless injecting
    a mock ``BleakClient`` in unit tests.

    Args:
        client: Connected :class:`bleak.BleakClient` exposing :data:`SERVICE`.
    """

    def __init__(self, client: BleakClient):
        self._client = client
        self._streaming = False

    async def battery(self) -> Battery:
        """Read the headband's current battery voltage and charging flags from ABB4.

        Returns:
            Decoded :class:`Battery` snapshot.

        Raises:
            ValueError: If the ABB4 payload reports zero or missing voltage.
            google.protobuf.message.DecodeError: If the wire payload is malformed.
            bleak.exc.BleakError: If the GATT read fails or the device disconnects.
        """
        return Battery.decode(bytes(await self._client.read_gatt_char(ADC)))

    async def frame(self) -> Frame:
        """Read a single sensor snapshot from characteristic ABB1.

        An idle optical frontend commonly returns a snapshot where motion
        (``acc_*``, ``ang_*``) and ``temperature_c`` are populated while optical
        counts (``ir_*``, ``red_*``, ``ambient_*``) default to ``0``. Use
        :meth:`frames` with ``request_optical=True`` when active optical sampling
        is needed.

        Returns:
            Decoded Protocol Buffers :class:`Frame` message.

        Raises:
            google.protobuf.message.DecodeError: If the ABB1 payload is malformed.
            bleak.exc.BleakError: If the GATT read fails or the device disconnects.
        """
        return Frame.FromString(bytes(await self._client.read_gatt_char(FRAME)))

    @asynccontextmanager
    async def frames(
        self, capacity: int = 128, *, request_optical: bool = False, request_pause: float = 2.0
    ) -> AsyncIterator[AsyncIterator[Frame]]:
        """Subscribe to ABB1 sensor notifications, optionally starting continuous optical sampling.

        Incoming BLE notifications are buffered as raw bytes inside a bounded
        ``asyncio.Queue`` of size ``capacity`` and decoded into :class:`Frame`
        objects as the caller iterates. When the buffer is full, the oldest
        unconsumed payload is dropped so a slower consumer always observes the
        freshest measurements.

        Only one subscription (frames or timed_frames) and single consumer task may be active
        per :class:`Mendi` connection at a time. Exiting the ``async with`` block
        stops active optical sampling and unsubscribes GATT notifications
        cleanly in reverse order.

        Args:
            capacity: Maximum number of raw frame payloads buffered in memory before
                dropping the oldest item. Must be ``>= 1``.
            request_optical: Start native optical sampling via ABB2 before subscribing
                to ABB1. Stop sampling when the stream context exits.
            request_pause: Retained for compatibility. Must be finite and positive.
                The device determines the continuous sampling rate.

        Yields:
            Asynchronous iterator yielding decoded :class:`Frame` instances until
            the caller breaks out of the loop, the context exits, or the headband
            disconnects.

        Raises:
            ValueError: If ``capacity < 1`` or ``request_pause`` is non-positive or
                not finite.
            RuntimeError: If another frame subscription is already active
                on this :class:`Mendi` session.
            google.protobuf.message.DecodeError: During iteration, if a notification
                contains invalid Protocol Buffers wire bytes.
            bleak.exc.BleakError: If a GATT subscription or sensor command fails.

        Examples:
            ```python
            import asyncio
            from mendi_link import connect


            async def sample_three_frames() -> None:
                async with asyncio.timeout(20):
                    async with connect() as headband:
                        async with headband.frames(request_optical=True) as stream:
                            for _ in range(3):
                                frame = await anext(stream)
                                print(frame.ir_left, frame.red_left, frame.ambient_left)
            ```
        """
        async def decoded(stream: AsyncIterator[TimedFrame]) -> AsyncIterator[Frame]:
            async for sample in stream:
                yield sample.frame

        async with self.timed_frames(capacity, request_optical=request_optical,
                                     request_pause=request_pause) as stream:
            yield decoded(stream)

    @asynccontextmanager
    async def timed_frames(
        self, capacity: int = 128, *, request_optical: bool = False, request_pause: float = 2.0
    ) -> AsyncIterator[AsyncIterator[TimedFrame]]:
        """Stream TimedFrame objects with the same options and errors as frames().

        Use request_optical=True for continuous sampling. The sequence and drop
        counters reset with each subscription. The receipt clock is monotonic
        and independent of the headband clock.
        """
        if not isfinite(request_pause) or request_pause <= 0:
            raise ValueError("request_pause must be finite and positive")
        if capacity < 1:
            raise ValueError("capacity must be positive")
        if self._streaming:
            raise RuntimeError("A frame subscription is already active")
        queue: asyncio.Queue[tuple[int, int, bytes] | None] = asyncio.Queue(capacity)
        closed = asyncio.Event()
        sequence = dropped = 0

        def receive(_sender: BleakGATTCharacteristic, data: bytearray) -> None:
            nonlocal sequence, dropped
            received_ns = perf_counter_ns()
            if closed.is_set():
                return
            sequence += 1
            if queue.full():
                queue.get_nowait()
                dropped += 1
            queue.put_nowait((received_ns, sequence, bytes(data)))

        def ignore_notification(_sender: BleakGATTCharacteristic, _data: bytearray) -> None:
            pass

        async def iterate() -> AsyncIterator[TimedFrame]:
            while self._client.is_connected and not closed.is_set():
                try:
                    async with asyncio.timeout(1):
                        payload = await queue.get()
                except TimeoutError:
                    continue
                if payload is None or closed.is_set() or not self._client.is_connected:
                    return
                stamp, number, data = payload
                yield TimedFrame(Frame.FromString(data), stamp, number, dropped)

        async def unsubscribe(uuid: str) -> None:
            if self._client.is_connected:
                await self._client.stop_notify(uuid)

        async def stop_sampling() -> None:
            if self._client.is_connected:
                await self._client.write_gatt_char(SENSOR, _STOP_OPTICAL, response=True)

        self._streaming = True
        try:
            async with AsyncExitStack() as cleanup:
                if request_optical:
                    if sys.platform == "win32":
                        from winrt.windows.devices.bluetooth import BluetoothLEPreferredConnectionParameters

                        try:
                            characteristic = self._client.services.get_characteristic(FRAME)
                            device = characteristic.obj.service.device
                            preference = device.request_preferred_connection_parameters(
                                BluetoothLEPreferredConnectionParameters.throughput_optimized
                            )
                        except (AttributeError, OSError) as exc:
                            # Older Windows versions can still stream with the default parameters.
                            logging.getLogger(__name__).debug("BLE throughput preference unavailable: %s", exc)
                        else:
                            cleanup.callback(preference.close)
                    for uuid in (CALIBRATION, ADC):
                        await self._client.start_notify(uuid, ignore_notification)
                        cleanup.push_async_callback(unsubscribe, uuid)
                # Register the stop before sending start: the device may have applied
                # the write even if the host times out waiting for its response.
                async with AsyncExitStack() as sensor_cleanup:
                    if request_optical:
                        sensor_cleanup.push_async_callback(stop_sampling)
                        await self._client.write_gatt_char(SENSOR, _START_OPTICAL, response=True)
                    await self._client.start_notify(FRAME, receive)
                    cleanup.push_async_callback(unsubscribe, FRAME)
                    try:
                        yield iterate()
                    finally:
                        closed.set()
                        if queue.empty():
                            queue.put_nowait(None)
        finally:
            self._streaming = False



@asynccontextmanager
async def connect(device: BLEDevice | str | None = None, *, timeout: float = 10.0) -> AsyncIterator[Mendi]:
    """Connect to a Mendi V4 headband and yield a managed :class:`Mendi` session.

    When ``device`` is ``None``, scans for the first advertisement matching the V4
    service UUID or ``"Mendi"`` name prefix before opening the GATT connection.
    Validates that the connected peripheral exposes :data:`SERVICE` before yielding,
    and disconnects automatically when exiting the ``async with`` block.

    Args:
        device: Target peripheral from :func:`discover`, a platform Bluetooth
            identifier string (MAC address such as ``"AA:BB:CC:DD:EE:FF"`` on
            Windows/Linux, or a CoreBluetooth UUID string on macOS), or ``None``
            to connect to the first discovered headband.
        timeout: Timeout in seconds applied first to automatic discovery (when
            ``device`` is ``None``) and then to ``BleakClient`` connection setup.
            Wrap the ``async with`` block in ``asyncio.timeout()`` to bound the
            combined operation and subsequent reads.

    Yields:
        Connected :class:`Mendi` session ready for :meth:`Mendi.battery`,
        :meth:`Mendi.frame`, and :meth:`Mendi.frames` calls.

    Raises:
        TimeoutError: If ``device`` is ``None`` and no matching advertisement is
            seen within ``timeout`` seconds, or if GATT connection setup times out.
        ValueError: If the connected peripheral does not expose the Mendi V4
            GATT service (:data:`SERVICE`).
        bleak.exc.BleakError: If the Bluetooth adapter or GATT connection fails.

    Examples:
        ```python
        import asyncio
        from mendi_link import connect


        async def check_headband() -> None:
            async with connect(timeout=10.0) as headband:
                battery = await headband.battery()
                print(f"{battery.voltage_mv} mV ({battery.percentage}%)")
        ```
    """
    if device is None:
        device = await BleakScanner.find_device_by_filter(_matches, timeout=timeout)
        if device is None:
            raise TimeoutError("No Mendi advertisement found within the scan timeout")
    async with BleakClient(device, timeout=timeout) as client:
        if client.services.get_service(SERVICE) is None:
            raise ValueError("The connected device does not expose the Mendi V4 service")
        yield Mendi(client)
