import asyncio
import pickle
import sys
import unittest
from unittest.mock import AsyncMock, Mock, patch

from google.protobuf.message import DecodeError
from mendi_link import Battery, Frame, Mendi
from mendi_link.client import ADC, CALIBRATION, FRAME, SENSOR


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
    async def test_timing_precedes_dequeue_and_counts_queue_loss(self):
        client = Mock(is_connected=True, start_notify=AsyncMock(), stop_notify=AsyncMock())
        async with Mendi(client).timed_frames(capacity=2) as frames:
            receive = client.start_notify.await_args.args[1]
            with patch("mendi_link.client.perf_counter_ns", side_effect=[100, 200, 200]):
                for value in (1, 2, 3):
                    receive(None, Frame(ir_left=value).SerializeToString())
            for number in (2, 3):
                sample = await anext(frames)
                self.assertEqual(sample.frame.ir_left, number)
                self.assertEqual(sample.sequence_number, number)
                self.assertEqual(sample.received_ns, 200)
                self.assertEqual(sample.queue_dropped_total, 1)

    async def test_native_stream_matches_android_capture(self):
        client = Mock(is_connected=True, start_notify=AsyncMock(), stop_notify=AsyncMock(),
                      write_gatt_char=AsyncMock())
        async with Mendi(client).frames(request_optical=True) as frames:
            calls = client.start_notify.await_args_list
            self.assertEqual([call.args[0] for call in calls], [CALIBRATION, ADC, FRAME])
            client.write_gatt_char.assert_awaited_once_with(SENSOR, bytes.fromhex("101e1d00010000"), response=True)
            receive = calls[-1].args[1]
            for value in (1, 2):
                receive(None, Frame(ir_left=value).SerializeToString())
                self.assertEqual((await anext(frames)).ir_left, value)
        self.assertEqual(client.write_gatt_char.await_count, 2)
        client.write_gatt_char.assert_awaited_with(SENSOR, bytes.fromhex("101e"), response=True)
        if sys.platform == "win32":
            from winrt.windows.devices.bluetooth import BluetoothLEPreferredConnectionParameters

            native = client.services.get_characteristic.return_value.obj.service.device
            native.request_preferred_connection_parameters.assert_called_once()
            profile = native.request_preferred_connection_parameters.call_args.args[0]
            expected = BluetoothLEPreferredConnectionParameters.throughput_optimized
            self.assertEqual(profile.max_connection_interval, expected.max_connection_interval)
            native.request_preferred_connection_parameters.return_value.close.assert_called_once_with()

    async def test_invalid_request_pause(self):
        for pause in (0, -1, float("inf"), float("nan")):
            with self.subTest(pause=pause), self.assertRaises(ValueError):
                async with Mendi(Mock()).frames(request_optical=True, request_pause=pause):
                    pass

    async def test_frame_subscription_failure_stops_sampling(self):
        client = Mock(is_connected=True, write_gatt_char=AsyncMock(), stop_notify=AsyncMock(),
                      start_notify=AsyncMock(side_effect=[None, None, OSError("ABB1 unavailable")]))
        with self.assertRaisesRegex(OSError, "ABB1 unavailable"):
            async with Mendi(client).frames(request_optical=True):
                self.fail("Frame subscription should have failed")
        client.write_gatt_char.assert_awaited_with(SENSOR, bytes.fromhex("101e"), response=True)
        self.assertEqual([call.args[0] for call in client.stop_notify.await_args_list], [ADC, CALIBRATION])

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
