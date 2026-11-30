from google.protobuf import descriptor as _descriptor
from google.protobuf import message as _message
from typing import ClassVar as _ClassVar, Optional as _Optional

DESCRIPTOR: _descriptor.FileDescriptor

class Frame(_message.Message):
    __slots__ = ("acc_x", "acc_y", "acc_z", "ang_x", "ang_y", "ang_z", "temperature_c", "ir_left", "red_left", "ambient_left", "ir_right", "red_right", "ambient_right", "ir_pulse", "red_pulse", "ambient_pulse")
    ACC_X_FIELD_NUMBER: _ClassVar[int]
    ACC_Y_FIELD_NUMBER: _ClassVar[int]
    ACC_Z_FIELD_NUMBER: _ClassVar[int]
    ANG_X_FIELD_NUMBER: _ClassVar[int]
    ANG_Y_FIELD_NUMBER: _ClassVar[int]
    ANG_Z_FIELD_NUMBER: _ClassVar[int]
    TEMPERATURE_C_FIELD_NUMBER: _ClassVar[int]
    IR_LEFT_FIELD_NUMBER: _ClassVar[int]
    RED_LEFT_FIELD_NUMBER: _ClassVar[int]
    AMBIENT_LEFT_FIELD_NUMBER: _ClassVar[int]
    IR_RIGHT_FIELD_NUMBER: _ClassVar[int]
    RED_RIGHT_FIELD_NUMBER: _ClassVar[int]
    AMBIENT_RIGHT_FIELD_NUMBER: _ClassVar[int]
    IR_PULSE_FIELD_NUMBER: _ClassVar[int]
    RED_PULSE_FIELD_NUMBER: _ClassVar[int]
    AMBIENT_PULSE_FIELD_NUMBER: _ClassVar[int]
    acc_x: int
    acc_y: int
    acc_z: int
    ang_x: int
    ang_y: int
    ang_z: int
    temperature_c: float
    ir_left: int
    red_left: int
    ambient_left: int
    ir_right: int
    red_right: int
    ambient_right: int
    ir_pulse: int
    red_pulse: int
    ambient_pulse: int
    def __init__(self, acc_x: _Optional[int] = ..., acc_y: _Optional[int] = ..., acc_z: _Optional[int] = ..., ang_x: _Optional[int] = ..., ang_y: _Optional[int] = ..., ang_z: _Optional[int] = ..., temperature_c: _Optional[float] = ..., ir_left: _Optional[int] = ..., red_left: _Optional[int] = ..., ambient_left: _Optional[int] = ..., ir_right: _Optional[int] = ..., red_right: _Optional[int] = ..., ambient_right: _Optional[int] = ..., ir_pulse: _Optional[int] = ..., red_pulse: _Optional[int] = ..., ambient_pulse: _Optional[int] = ...) -> None: ...

class Adc(_message.Message):
    __slots__ = ("voltage_mv", "charging", "usb_connected")
    VOLTAGE_MV_FIELD_NUMBER: _ClassVar[int]
    CHARGING_FIELD_NUMBER: _ClassVar[int]
    USB_CONNECTED_FIELD_NUMBER: _ClassVar[int]
    voltage_mv: int
    charging: bool
    usb_connected: bool
    def __init__(self, voltage_mv: _Optional[int] = ..., charging: bool = ..., usb_connected: bool = ...) -> None: ...
