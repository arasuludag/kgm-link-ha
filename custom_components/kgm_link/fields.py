"""Every field the KGM Link API returns, and where it ends up in Home Assistant.

Pure Python on purpose: the test suite checks this table against the field names seen on
the wire, so a field nobody handled fails a test instead of going unnoticed.

- `FIELDS` become sensors and binary sensors directly.
- `HANDLED_ELSEWHERE` are read by hand-written entities.
- `NOT_EXPOSED` are left out deliberately, each with its reason.

The API is undocumented. "Inferred" below means the meaning was worked out from the
field's name and its value next to known data, not confirmed by KG Mobility.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

# Which response a field comes from.
STATUS = "status"        # VehiclesChangeDetail (free poll), merged with the last wake
DETAIL = "detail"        # VehiclesFixDetail
VEHICLE = "vehicle"      # Vehicles, this car's entry
FEATURES = "features"    # VehicleRemoteGroup
HISTORY = "history"      # GetRemoteServicesHistoryCount
SCHEDULE = "schedule"    # QueryScheduleChargeCmd, only after its button is pressed
ACCOUNT = "account"      # Login, without the tokens

# ChargingGunType: 1 is confirmed by the server's own text ("AC Plug Connected"), the
# others follow the enum's declaration order in the app.
PLUG_TYPES = {0: "none", 1: "ac", 2: "dc"}
# "Invalid" in the server's own text. A Torres EVX sends it as the plug code whenever
# nothing is plugged in; other models are unknown, hence Field.fallback.
INVALID = 15
# SeatOption, by declaration order; matches a car with heated and ventilated front seats
# (3) and a heated second row (1).
SEAT_OPTIONS = {0: "none", 1: "heater", 2: "ventilation", 3: "heater_and_ventilation"}
# RemoteFeature, by declaration order (inferred).
REMOTE_FEATURES = {
    1: "climate", 2: "doors", 3: "lights and horn",
    4: "find parked car", 5: "vehicle status", 6: "charging",
}


@dataclass(frozen=True, kw_only=True)
class Field:
    """One API field shown as one entity."""

    key: str
    source: str
    field: str                              # dotted for nested values
    kind: str = "text"                      # text, number, timestamp, enum, flag, clock, list
    device_class: str | None = None
    unit: str | None = None
    measurement: bool = False
    diagnostic: bool = True
    # Off by default when this car reports nothing for it (fuel level on an EV).
    optional: bool = False
    choices: dict[Any, Any] | None = None   # raw value -> state
    minute_field: str | None = None         # second half of a "clock"
    fallback: str | None = None             # read this instead when the value is INVALID
    attributes: tuple[str, ...] = ()        # companion fields, under their API names


def _seat(key: str, name: str, *, optional: bool = False) -> Field:
    return Field(
        key=key, source=DETAIL, field=f"seatInfo.{name}St", kind="enum",
        choices=SEAT_OPTIONS, attributes=(f"seatInfo.{name}Lv",), optional=optional,
    )


SENSOR_FIELDS: tuple[Field, ...] = (
    # --- free poll ---
    # The car's own average, in whole numbers. Its unit is the detail's avgFuelEff.
    Field(key="average_consumption", source=STATUS, field="avgRof", kind="number",
          device_class="energy_distance", unit="kWh/100km", measurement=True, diagnostic=False),
    Field(key="average_trip_distance", source=STATUS, field="avgTrvgDist", kind="number",  # inferred
          device_class="distance", unit="km", measurement=True, diagnostic=False),
    Field(key="last_trip_distance", source=STATUS, field="grssTrvgDist", kind="number",
          device_class="distance", unit="km", measurement=True, diagnostic=False),
    Field(key="last_trip_speed", source=STATUS, field="grssAvgSpd", kind="number",
          device_class="speed", unit="km/h", measurement=True, diagnostic=False),
    Field(key="charge_type", source=STATUS, field="btcgType", kind="enum",
          choices=PLUG_TYPES, diagnostic=False),
    Field(key="plug_type", source=STATUS, field="cagg", kind="enum",
          choices=PLUG_TYPES, fallback="btcgType", diagnostic=False),
    # Unit unknown: it did not follow the battery % while charging.
    Field(key="battery_residual_quantity", source=STATUS, field="btrRsqt", kind="number",
          measurement=True),
    Field(key="fuel", source=STATUS, field="fuel", kind="number", optional=True),
    Field(key="status_checked", source=STATUS, field="carStatIqDtm", kind="timestamp"),
    Field(key="telematics_login", source=STATUS, field="tmsLstLginDtm", kind="timestamp"),
    Field(key="control_unit_restart", source=STATUS, field="ccuRbtDtm", kind="timestamp"),
    Field(key="dealer", source=STATUS, field="dlrNm"),
    Field(key="distributor", source=STATUS, field="dibNm"),
    # --- wake only ---
    Field(key="vehicle_state", source=STATUS, field="keyStatDesc",
          diagnostic=False, attributes=("keyStat",)),
    Field(key="last_wake", source=STATUS, field="pcktDtm", kind="timestamp"),
    Field(key="wake_result_code", source=STATUS, field="rctlStatCode", kind="number"),
    Field(key="tailgate_code", source=STATUS, field="tlgtYn"),
    # --- vehicle detail ---
    Field(key="model_code", source=DETAIL, field="saleMdlCode"),
    Field(key="model_name", source=DETAIL, field="saleMdlNm"),
    Field(key="trim", source=DETAIL, field="carTrim", optional=True),
    Field(key="colour", source=DETAIL, field="xrclNm"),
    Field(key="colour_code", source=DETAIL, field="xrclCode"),
    Field(key="transmission", source=DETAIL, field="tmType"),
    Field(key="transmission_code", source=DETAIL, field="tmTypeCode"),
    Field(key="drive_type", source=DETAIL, field="whlDrvType"),
    Field(key="engine_type", source=DETAIL, field="engType"),
    Field(key="engine_code", source=DETAIL, field="engCode"),
    Field(key="engine_displacement_code", source=DETAIL, field="engEngd"),
    Field(key="engine_fuel_code", source=DETAIL, field="engFuelCode", optional=True),
    Field(key="turbo_code", source=DETAIL, field="tubrCode", optional=True),
    Field(key="sunroof_code", source=DETAIL, field="srf"),
    Field(key="seat_heating_code", source=DETAIL, field="seatHeat"),
    Field(key="seat_ventilation_code", source=DETAIL, field="seatVent"),
    Field(key="vc_package_code", source=DETAIL, field="vcPgt"),
    Field(key="consumption_unit", source=DETAIL, field="avgFuelEff"),
    Field(key="speed_unit", source=DETAIL, field="speedUnit"),
    Field(key="distance_unit", source=DETAIL, field="drvDistUnit"),
    Field(key="monthly_closing_day", source=DETAIL, field="scdlClsDay", kind="number"),  # inferred
    Field(key="account_linked", source=DETAIL, field="mappDtm", kind="timestamp"),
    Field(key="activated", source=DETAIL, field="actvDtm", kind="timestamp"),
    _seat("seat_driver_features", "seatDrv"),
    _seat("seat_passenger_features", "seatPsg"),
    _seat("seat_second_left_features", "seat2ndL"),
    _seat("seat_second_right_features", "seat2ndR"),
    _seat("seat_third_left_features", "seat3rdL", optional=True),
    _seat("seat_third_right_features", "seat3rdR", optional=True),
    # --- vehicle list ---
    Field(key="subscription_status", source=VEHICLE, field="sbctStatCodeNm",
          attributes=("sbctStatCode",)),
    Field(key="subscribed", source=VEHICLE, field="sbctDtm", kind="timestamp"),
    Field(key="registered", source=VEHICLE, field="rgstDtm", kind="timestamp"),
    Field(key="activation_code", source=VEHICLE, field="actvStat", kind="number"),
    Field(key="digital_key_code", source=VEHICLE, field="dgtlKey.dgtlStat", kind="number"),
    # --- other reads ---
    Field(key="remote_features", source=FEATURES, field="dstnFclt", kind="list",
          choices=REMOTE_FEATURES),
    Field(key="unread_remote_history", source=HISTORY, field="unreadCount", kind="number"),
    # --- charge schedule, on demand ---
    Field(key="schedule_type", source=SCHEDULE, field="scdlType", kind="number",
          diagnostic=False, attributes=("isSuccess",)),
    Field(key="schedule_start", source=SCHEDULE, field="strtTimCity", kind="clock",
          minute_field="strtTimMinu", diagnostic=False),
    Field(key="schedule_finish", source=SCHEDULE, field="fnhTimCity", kind="clock",
          minute_field="fnhTimMinu", diagnostic=False),
    Field(key="schedule_days", source=SCHEDULE, field="days", kind="list", diagnostic=False),
    # --- account ---
    Field(key="login_reason_code", source=ACCOUNT, field="reasonCode", kind="number"),
)

BINARY_FIELDS: tuple[Field, ...] = (
    Field(key="charge_cable", source=STATUS, field="cagg", kind="flag",
          device_class="plug", diagnostic=False, choices={0: False, 1: True, 2: True},
          fallback="btcgType"),
    Field(key="range_valid", source=STATUS, field="isValDTEDisplay", kind="flag"),
    Field(key="location_consent", source=STATUS, field="locAgrmYn", kind="flag"),
    Field(key="smart_key", source=DETAIL, field="smrtKeyYn", kind="flag"),
    Field(key="remote_control", source=DETAIL, field="dstnYn", kind="flag"),  # inferred
    Field(key="digital_key", source=DETAIL, field="dgtlKeyYn", kind="flag"),
    Field(key="digital_key_applied", source=VEHICLE, field="dgtlKey.IsApplied", kind="flag"),
    Field(key="digital_key_nfc", source=VEHICLE, field="dgtlKey.isNfcUse", kind="flag"),
    Field(key="digital_key_bluetooth", source=VEHICLE, field="dgtlKey.isBtUse", kind="flag"),
    Field(key="account_is_owner", source=VEHICLE, field="isOwner", kind="flag"),
    Field(key="link_available", source=VEHICLE, field="linkYn", kind="flag"),
    Field(key="link_in_use", source=VEHICLE, field="linkUse", kind="flag"),
    Field(key="password_change_required", source=ACCOUNT, field="pwdChangeRequired", kind="flag"),
    Field(key="account_locked", source=ACCOUNT, field="lckYn", kind="flag"),
)

FIELDS: tuple[Field, ...] = SENSOR_FIELDS + BINARY_FIELDS

HANDLED_ELSEWHERE: dict[str, str] = {
    "btrSoc": "sensor: battery",
    "trvgPsblDist": "sensor: range",
    "evTrvgDist": "sensor: range (after a wake)",
    "acumTrvgDist": "sensor: odometer",
    "totalDrivingDistance": "sensor: odometer (after a wake)",
    "pcktUpdtDtm": "sensor: last updated",
    "btrChargingStat": "sensor: charging status; binary sensor: charging; switch: charge",
    "btcgCmplTimTim": "sensor: time to full",
    "btcgCmplTimMinu": "sensor: time to full",
    "btr80BtcgTimTim": "sensor: time to 80%",
    "btr80BtcgTimMinu": "sensor: time to 80%",
    **{
        name: "lock and door binary sensors"
        for stat in (
            "drvtDoorStat", "psstDoorStat", "rearDoorStat", "srfStat", "hdeLampStat",
            "drvtDoorOpndStat", "psstDoorOpndStat", "rearLeftDoorOpndStat",
            "rearRghtDoorOpndStat", "tlgtOpndStat", "hoodOpndStat",
        )
        for name in (stat, f"{stat}Desc")
    },
    "pcktGpsLae": "device tracker",
    "pcktGpsLoe": "device tracker",
    "locExYn": "device tracker attribute",
    "rctlStatCodeDesc": "device tracker attribute",
    "muasTmptMinVal": "climate: lowest temperature",
    "muasTmptMaxVal": "climate: highest temperature",
    "vehicleImgs": "images",
    "vin": "device serial number",
}

_ID = "internal id; only used in requests"
_PERSONAL = "personal data about an account holder"
_SECRET = "credential"
_KEY_HARDWARE = "digital-key hardware id"
_TEXT_COPY = "text copy of a code that is already exposed, and stale after the next poll"
NOT_EXPOSED: dict[str, str] = {
    "vehlId": _ID, "ownerId": _ID, "userId": _ID, "sbctPurMnId": _ID, "rctlMnId": _ID,
    "ownerNm": _PERSONAL, "nickNm": _PERSONAL,
    "token": _SECRET, "refreshToken": _SECRET,
    "expireAt": "session lifetime, handled by the client",
    "refreshExpireAt": "session lifetime, handled by the client",
    "dgtlKey.dkuSralNo": _KEY_HARDWARE, "dgtlKey.bleMac": _KEY_HARDWARE, "dgtlKey.nfc": _KEY_HARDWARE,
    "btrChargingStatDesc": _TEXT_COPY, "btcgTypeDesc": _TEXT_COPY, "caggDesc": _TEXT_COPY,
    "isEv": "always true: only EVs are set up", "evYn": "always true: only EVs are set up",
    "grssMvDist": "copy of the odometer",
    "carDist": "distance from the phone, which Home Assistant does not send",
    "retryFlag": "polling control, handled by the client",
}


def lookup(payload: dict[str, Any] | None, path: str) -> Any:
    """Follow a dotted path; None if any step is missing."""
    value: Any = payload
    for part in path.split("."):
        if not isinstance(value, dict):
            return None
        value = value.get(part)
    return value


def _flag(raw: Any) -> bool | None:
    if isinstance(raw, str):
        return {"Y": True, "N": False}.get(raw.strip().upper())
    return None if raw is None else bool(raw)


def read(field: Field, payload: dict[str, Any] | None) -> Any:
    """The entity state for `field`. Timestamps come back as the raw string."""
    raw = lookup(payload, field.field)
    if raw == INVALID and field.fallback:
        raw = lookup(payload, field.fallback)
    if raw is None or raw == "":
        return None
    if field.kind == "enum":
        return (field.choices or {}).get(raw, "unknown")
    if field.kind == "flag":
        return field.choices.get(raw) if field.choices else _flag(raw)
    if field.kind == "clock":
        minute = lookup(payload, field.minute_field) if field.minute_field else 0
        return f"{int(raw):02d}:{int(minute or 0):02d}"
    if field.kind == "list":
        return ", ".join(str((field.choices or {}).get(item, item)) for item in raw) or None
    return raw


def read_attributes(field: Field, payload: dict[str, Any] | None) -> dict[str, Any] | None:
    if not field.attributes:
        return None
    return {path.rsplit(".", 1)[-1]: lookup(payload, path) for path in field.attributes}


def adopt_wake(result: dict[str, Any]) -> dict[str, Any]:
    """Give a wake reading the names the free poll uses for the same three values.

    Without this, a wake would leave range, odometer and "last updated" showing older
    numbers than the battery % beside them until the next poll.
    """
    fresh = {
        "acumTrvgDist": result.get("totalDrivingDistance"),
        "pcktUpdtDtm": result.get("pcktDtm"),
    }
    if result.get("isValDTEDisplay") is not False:
        fresh["trvgPsblDist"] = result.get("evTrvgDist")
    return {**result, **{key: value for key, value in fresh.items() if value is not None}}
