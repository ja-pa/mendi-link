import asyncio
import pickle
import unittest
from unittest.mock import AsyncMock, Mock

from google.protobuf.message import DecodeError
from mendi_link import Battery, Frame, Mendi
from mendi_link.client import ADC, DIAGNOSTICS, FRAME


class WireTests(unittest.TestCase):
    def test_recorded_battery(self):
        reading = Battery.decode(bytes.fromhex("08 b9 1c"))
        self.assertEqual(reading, Battery(3641, False, False))
        self.assertEqual(reading.percentage, 8)

    def test_charge_limits_and_flags(self):
        self.assertEqual(Battery.decode(bytes.fromhex("08902010011801")), Battery(4112, True, True))
        for mv, expected in [(3400, 0), (4101, 100), (3603, 1)]:
            self.assertEqual(Battery(mv, False, False).percentage, expected)

    def test_invalid_battery(self):
        with self.assertRaises(ValueError):
            Battery.decode(b"")
        with self.assertRaises(DecodeError):
            Battery.decode(b"\x80")

    def test_recorded_frame(self):
        frame = Frame.FromString(bytes.fromhex("0897eaffffffffffffff01108a7118c50220ca0f28adf6ffffffffffffff0130bdf3ffffffffffffff013d0000b741"))
        self.assertEqual((frame.acc_x, frame.acc_y, frame.temperature_c), (-2793, 14474, 22.875))

    def test_frame_pickle_round_trip(self):
        frame = Frame(ir_left=123)
        self.assertEqual(pickle.loads(pickle.dumps(frame)), frame)


class StreamTests(unittest.IsolatedAsyncioTestCase):
    async def test_optical_requests_repeat_and_cleanup(self):
        client = Mock(is_connected=True, start_notify=AsyncMock(), stop_notify=AsyncMock())
        notifications = {}
        request_count = 0

        async def subscribe(characteristic, callback):
            nonlocal request_count
            self.assertNotIn(characteristic, notifications)
            notifications[characteristic] = callback
            if characteristic == DIAGNOSTICS:
                self.assertIn(ADC, notifications)
                request_count += 1
                payload = Frame(ir_left=request_count).SerializeToString()
                notifications[FRAME](None, bytearray(payload))

        client.start_notify.side_effect = subscribe
        client.stop_notify.side_effect = notifications.pop
        async with asyncio.timeout(1), Mendi(client).frames(request_optical=True, request_pause=0.01) as frames:
            self.assertEqual((await anext(frames)).ir_left, 1)
            self.assertEqual((await anext(frames)).ir_left, 2)
        self.assertEqual(notifications, {})

    async def test_invalid_request_pause(self):
        for pause in (0, -1, float("inf"), float("nan")):
            with self.subTest(pause=pause), self.assertRaises(ValueError):
                async with Mendi(Mock()).frames(request_optical=True, request_pause=pause):
                    pass

    async def test_optical_request_error_reaches_consumer(self):
        client = Mock(
            is_connected=True,
            start_notify=AsyncMock(side_effect=[None, None, OSError("ABB5 unavailable")]),
            stop_notify=AsyncMock(),
        )
        async with asyncio.timeout(2), Mendi(client).frames(request_optical=True) as frames:
            with self.assertRaisesRegex(OSError, "ABB5 unavailable"):
                await anext(frames)
        self.assertEqual([item.args[0] for item in client.stop_notify.await_args_list], [ADC, FRAME])

    async def test_exit_wakes_pending_reader(self):
        client = Mock(is_connected=True, start_notify=AsyncMock(), stop_notify=AsyncMock())
        reading = asyncio.Event()

        async def read(frames):
            reading.set()
            return await anext(frames)

        async with Mendi(client).frames() as frames:
            reader = asyncio.create_task(read(frames))
            await reading.wait()
        with self.assertRaises(StopAsyncIteration):
            await asyncio.wait_for(reader, timeout=0.5)
        client.stop_notify.assert_awaited_once()

    async def test_overflow_and_cleanup(self):
        client = Mock(is_connected=True)
        client.start_notify = AsyncMock()
        client.stop_notify = AsyncMock()
        async with Mendi(client).frames(capacity=1) as frames:
            callback = client.start_notify.await_args.args[1]
            for value in (10, 20):
                callback(None, Frame(ir_left=value).SerializeToString())
            self.assertEqual((await anext(frames)).ir_left, 20)
        client.stop_notify.assert_awaited_once()
