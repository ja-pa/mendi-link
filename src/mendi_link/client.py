"""Async BLE access to Mendi V4 optical frames and battery readings."""
import asyncio
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager, suppress
from dataclasses import dataclass
from math import isfinite

from bleak import BleakClient, BleakScanner
from bleak.backends.characteristic import BleakGATTCharacteristic
from bleak.backends.device import BLEDevice
from bleak.backends.scanner import AdvertisementData

from .mendi_v4_pb2 import Adc, Frame

SERVICE = "fc3eabb0-c6c4-49e6-922a-6e551c455af5"
FRAME = "fc3eabb1-c6c4-49e6-922a-6e551c455af5"
ADC = "fc3eabb4-c6c4-49e6-922a-6e551c455af5"
DIAGNOSTICS = "fc3eabb5-c6c4-49e6-922a-6e551c455af5"


@dataclass(frozen=True, slots=True)
class Battery:
    """Battery voltage and charging status reported by the headband."""

    voltage_mv: int
    charging: bool
    usb_connected: bool

    @property
    def percentage(self) -> int:
        """Estimate charge by linear interpolation between 3600 and 4100 mV."""
        return min(100, max(0, (self.voltage_mv - 3600 + 2) // 5))

    @classmethod
    def decode(cls, payload: bytes) -> "Battery":
        """Decode an ABB4 payload. Raise ValueError if voltage is zero or absent."""
        adc = Adc.FromString(payload)
        if not adc.voltage_mv:
            raise ValueError("Battery message contains no usable voltage")
        return cls(adc.voltage_mv, adc.charging, adc.usb_connected)


def _matches(device: BLEDevice, adv: AdvertisementData) -> bool:
    name = adv.local_name or device.name or ""
    return SERVICE in adv.service_uuids or name.casefold().startswith("mendi")


async def discover(timeout: float = 10.0) -> list[BLEDevice]:
    """Find nearby Mendi devices by advertised service or name."""
    found = await BleakScanner.discover(timeout=timeout, return_adv=True)
    return [device for device, adv in found.values() if _matches(device, adv)]


class Mendi:
    """A connected headband. Obtain a session using connect()."""

    def __init__(self, client: BleakClient):
        self._client = client
        self._streaming = False

    async def battery(self) -> Battery:
        """Read the headband's current battery voltage and charging status."""
        return Battery.decode(bytes(await self._client.read_gatt_char(ADC)))

    async def frame(self) -> Frame:
        """Read the latest raw optical, motion and temperature frame."""
        return Frame.FromString(bytes(await self._client.read_gatt_char(FRAME)))

    @asynccontextmanager
    async def frames(
        self, capacity: int = 128, *, request_optical: bool = False, request_pause: float = 2.0
    ) -> AsyncIterator[AsyncIterator[Frame]]:
        """Subscribe to ABB1 frames, optionally requesting them via ABB5.

        Use request_optical on devices that emit an optical frame when ABB5
        notifications are enabled. request_pause is the delay in seconds between requests.
        A slow consumer receives the newest buffered frames.
        """
        if not isfinite(request_pause) or request_pause <= 0:
            raise ValueError("request_pause must be finite and positive")
        if capacity < 1:
            raise ValueError("capacity must be positive")
        if self._streaming:
            raise RuntimeError("A frame subscription is already active")
        queue: asyncio.Queue[bytes | Exception | None] = asyncio.Queue(capacity)
        closed = asyncio.Event()
        frame_received = asyncio.Event()
        request_failed = False

        def enqueue(payload: bytes | Exception | None) -> None:
            if queue.full():
                queue.get_nowait()
            queue.put_nowait(payload)

        def receive(_sender: BleakGATTCharacteristic, data: bytearray) -> None:
            if not closed.is_set() and not request_failed:
                enqueue(bytes(data))
                frame_received.set()

        def ignore_notification(_sender: BleakGATTCharacteristic, _data: bytearray) -> None:
            pass

        async def request_frames() -> None:
            nonlocal request_failed
            try:
                while self._client.is_connected and not closed.is_set():
                    frame_received.clear()
                    await self._client.start_notify(DIAGNOSTICS, ignore_notification)
                    try:
                        with suppress(TimeoutError):
                            async with asyncio.timeout(3):
                                await frame_received.wait()
                    finally:
                        if self._client.is_connected:
                            await self._client.stop_notify(DIAGNOSTICS)

                    with suppress(TimeoutError):
                        async with asyncio.timeout(request_pause):
                            await closed.wait()
            except Exception as exc:
                if self._client.is_connected:
                    request_failed = True
                    enqueue(exc)

        async def iterate() -> AsyncIterator[Frame]:
            while self._client.is_connected and not closed.is_set():
                try:
                    async with asyncio.timeout(1):
                        payload = await queue.get()
                except TimeoutError:
                    continue
                if payload is None or closed.is_set() or not self._client.is_connected:
                    return
                if isinstance(payload, Exception):
                    raise payload
                yield Frame.FromString(payload)

        self._streaming = True
        try:
            await self._client.start_notify(FRAME, receive)
            adc_subscribed = False
            requester = None
            try:
                if request_optical:
                    await self._client.start_notify(ADC, ignore_notification)
                    adc_subscribed = True
                    requester = asyncio.create_task(request_frames())
                yield iterate()
            finally:
                closed.set()
                frame_received.set()
                enqueue(None)
                try:
                    if requester is not None:
                        await requester
                finally:
                    try:
                        if adc_subscribed and self._client.is_connected:
                            await self._client.stop_notify(ADC)
                    finally:
                        if self._client.is_connected:
                            await self._client.stop_notify(FRAME)
        finally:
            closed.set()
            self._streaming = False


@asynccontextmanager
async def connect(device: BLEDevice | str | None = None, *, timeout: float = 10.0) -> AsyncIterator[Mendi]:
    """Connect to a selected device, or the first matching advertisement."""
    if device is None:
        device = await BleakScanner.find_device_by_filter(_matches, timeout=timeout)
        if device is None:
            raise TimeoutError("No Mendi advertisement found within the scan timeout")
    async with BleakClient(device, timeout=timeout) as client:
        if client.services.get_service(SERVICE) is None:
            raise ValueError("The connected device does not expose the Mendi V4 service")
        yield Mendi(client)
