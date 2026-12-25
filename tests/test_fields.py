"""Nothing the API returns may go missing, and what is shown must be read correctly."""

from __future__ import annotations

import json

import conftest
import payloads

from kgm import fields


def leaves(value, path=""):
    for key, item in value.items():
        name = f"{path}.{key}" if path else key
        if isinstance(item, dict):
            yield from leaves(item, name)
        else:
            yield name


def by_key(key):
    return next(f for f in fields.FIELDS if f.key == key)


def shown(key, payload):
    return fields.read(by_key(key), payload)


def test_every_api_field_is_accounted_for():
    exposed = {f.field for f in fields.FIELDS}
    exposed |= {f.minute_field for f in fields.FIELDS if f.minute_field}
    exposed |= {name for f in fields.FIELDS for name in f.attributes}
    known = exposed | set(fields.HANDLED_ELSEWHERE) | set(fields.NOT_EXPOSED)
    missing = {
        f"{response}: {name}"
        for response, payload in payloads.ALL.items()
        for name in leaves(payload)
        if name not in known
    }
    assert not missing, sorted(missing)


def test_every_table_field_really_exists_in_its_response():
    """Catches a typo in the table, which would show as "unknown" forever."""
    for field in fields.FIELDS:
        names = set(leaves(payloads.ALL[field.source]))
        if field.source == fields.STATUS:
            names |= set(leaves(payloads.WAKE))
        wanted = {field.field, *field.attributes} | ({field.minute_field} - {None})
        assert wanted <= names, (field.key, wanted - names)


def test_keys_are_unique_and_named():
    keys = [f.key for f in fields.FIELDS]
    assert len(keys) == len(set(keys))
    for path in ("strings.json", "translations/en.json"):
        entity = json.loads((conftest.PKG_DIR / path).read_text())["entity"]
        for platform, table in (
            ("sensor", fields.SENSOR_FIELDS), ("binary_sensor", fields.BINARY_FIELDS)
        ):
            for field in table:
                text = entity[platform][field.key]
                assert text["name"], field.key
                if field.kind == "enum":
                    assert set(text["state"]) == {*field.choices.values(), "unknown"}, field.key


def test_secrets_and_people_are_never_shown():
    exposed = {f.field for f in fields.FIELDS}
    assert not exposed & {"token", "refreshToken", "ownerNm", "nickNm", "vin", "userId"}


def test_values():
    assert shown("average_consumption", payloads.CACHED) == 16
    assert shown("charge_type", payloads.CACHED) == "ac"
    assert shown("plug_type", {"cagg": 9}) == "unknown"
    assert shown("charge_cable", {"cagg": 1}) is True
    assert shown("charge_cable", {"cagg": 0}) is False
    assert shown("charge_cable", {"cagg": 9}) is None
    assert shown("fuel", payloads.CACHED) is None
    assert shown("seat_driver_features", payloads.DETAIL) == "heater_and_ventilation"
    assert fields.read_attributes(by_key("seat_driver_features"), payloads.DETAIL) == {"seatDrvLv": 3}
    assert shown("digital_key_applied", payloads.VEHICLE) is True
    assert shown("remote_features", {"dstnFclt": [2, 6, 99]}) == "doors, charging, 99"
    assert shown("smart_key", {}) is None
    assert shown("smart_key", None) is None


def test_an_invalid_plug_code_falls_back_to_the_charge_type():
    unplugged = {"cagg": 15, "btcgType": 0}
    assert shown("plug_type", unplugged) == "none"
    assert shown("charge_cable", unplugged) is False
    # A car that never sends a valid plug code must still read as plugged in while charging.
    for code, name in ((1, "ac"), (2, "dc")):
        assert shown("plug_type", {"cagg": 15, "btcgType": code}) == name
        assert shown("charge_cable", {"cagg": 15, "btcgType": code}) is True
    # Nothing to fall back to: say so instead of guessing.
    for charge_type in ({}, {"btcgType": None}):
        assert shown("plug_type", {"cagg": 15, **charge_type}) is None
        assert shown("charge_cable", {"cagg": 15, **charge_type}) is None
    assert shown("charge_cable", {"cagg": 15, "btcgType": 15}) is None


def test_a_valid_plug_code_wins_over_the_charge_type():
    """Plugged in but finished charging: the charge type is already back to standby."""
    assert shown("plug_type", {"cagg": 1, "btcgType": 0}) == "ac"
    assert shown("charge_cable", {"cagg": 1, "btcgType": 0}) is True


def test_zero_is_a_value_not_a_gap():
    assert shown("last_trip_distance", {"grssTrvgDist": 0}) == 0
    assert shown("digital_key_code", payloads.VEHICLE) == 0


def test_charge_schedule():
    assert shown("schedule_start", payloads.SCHEDULE) is None
    assert shown("schedule_start", {"strtTimCity": 7, "strtTimMinu": 5}) == "07:05"
    assert shown("schedule_start", {"strtTimCity": 0, "strtTimMinu": 0}) == "00:00"
    assert shown("schedule_days", {"days": [1, 3]}) == "1, 3"


def test_a_wake_also_updates_range_odometer_and_time():
    fresh = fields.adopt_wake(payloads.WAKE)
    assert fresh["trvgPsblDist"] == 310
    assert fresh["acumTrvgDist"] == 5001.0
    assert fresh["pcktUpdtDtm"] == payloads.WAKE["pcktDtm"]


def test_a_wake_does_not_adopt_an_invalid_or_missing_value():
    assert "trvgPsblDist" not in fields.adopt_wake({**payloads.WAKE, "isValDTEDisplay": False})
    assert "acumTrvgDist" not in fields.adopt_wake({"totalDrivingDistance": None})
