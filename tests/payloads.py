"""The API's responses, by the exact field names seen on the wire (2026-12-22).

Every value is made up or generic. Never paste a real response in here: they carry the
VIN, account ids, names and the car's position.
"""

IMAGE = {"vehlImgId": "10", "imgUrl": "/x", "imgStgNm": "20260102030405678CAR.jpg",
         "imgOgcNm": "CAR.jpg", "imgtype": "2", "imgUseType": "1", "imgVerNo": 1, "carCn": None}

LOGIN = {
    "userId": 1, "lckYn": False, "pwdChangeRequired": True, "reasonCode": 2,
    "token": "t", "expireAt": "2026-01-01T00:30:00.000+03:00",
    "refreshToken": "r", "refreshExpireAt": "2026-01-08T00:00:00.000+03:00", "nickNm": "x",
}
VEHICLE = {
    "vehlId": 42, "vin": "TESTVIN0000000000", "isOwner": False,
    "mappDtm": "2026-01-01T12:00:00.000+03:00", "saleMdlCode": "FL5", "saleMdlNm": "TORRES EVX",
    "xrclCode": "GAO", "xrclNm": "FOREST GREEN", "ownerId": 2, "ownerNm": "x", "isEv": True,
    "dgtlKeyYn": True, "linkYn": True, "linkUse": True,
    "vehicleImgs": [IMAGE, {**IMAGE, "vehlImgId": "11", "imgtype": "1"},
                    {**IMAGE, "vehlImgId": "12", "imgUseType": "5"}],
    "dgtlKey": {"dgtlStat": 0, "dkuSralNo": None, "bleMac": None, "IsApplied": True,
                "isNfcUse": False, "isBtUse": False, "nfc": None},
    "sbctPurMnId": 3, "sbctDtm": "2026-01-01T12:00:00.000+03:00",
    "rgstDtm": "2026-01-01T12:00:00.000+03:00", "sbctStatCode": 2, "sbctStatCodeNm": "Normal",
    "actvDtm": "2026-01-01T12:00:00.000+03:00", "actvStat": 2, "locAgrmYn": True,
    "avgFuelEff": "kWh/100km", "speedUnit": "km/h", "drvDistUnit": "km",
    "dibNm": "DISTRIBUTOR", "dlrNm": "DEALER",
}
CACHED = {
    "vehlId": 42, "avgTrvgDist": 30, "avgRof": 16, "grssTrvgDist": 20, "trvgPsblDist": 300.0,
    "grssAvgSpd": 35.0, "fuel": None, "tmsLstLginDtm": "2026-01-02T10:00:00.000+03:00",
    "acumTrvgDist": 5000.0, "ccuRbtDtm": "2026-01-01T10:00:00.000+03:00",
    "pcktUpdtDtm": "2026-01-02T11:00:00.000+03:00", "carStatIqDtm": "2026-01-02T11:00:00.000+03:00",
    "btrRsqt": 30000.0, "btrSoc": 60.5, "btrChargingStat": 1, "btcgCmplTimTim": 9,
    "btcgCmplTimMinu": 30, "btcgType": 1, "cagg": 1, "btr80BtcgTimTim": 3, "btr80BtcgTimMinu": 45,
    "evYn": 1, "dibNm": "DISTRIBUTOR", "dlrNm": "DEALER", "locAgrmYn": True,
}
DETAIL = {
    "vehlId": 42, "vin": "TESTVIN0000000000", "saleMdlCode": "FL5", "saleMdlNm": "TORRES EVX",
    "mappDtm": "2026-01-01T12:00:00.000+03:00", "vehicleImgs": [IMAGE], "carTrim": None,
    "smrtKeyYn": True, "dstnYn": True, "dgtlKeyYn": True, "xrclCode": "GAO",
    "xrclNm": "FOREST GREEN", "tmType": "EV", "tmTypeCode": "S", "whlDrvType": "2WD",
    "engType": "E", "engCode": "9", "engEngd": "0", "engFuelCode": None, "tubrCode": None,
    "srf": "P", "seatHeat": "R", "seatVent": "V", "vcPgt": "Y", "evYn": True,
    "avgFuelEff": "kWh/100km", "speedUnit": "km/h", "drvDistUnit": "km", "scdlClsDay": 12,
    "grssMvDist": 5000, "actvDtm": "2026-01-01T12:00:00.000+03:00",
    "seatInfo": {"seatDrvSt": 3, "seatPsgSt": 3, "seat2ndLSt": 1, "seat2ndRSt": 1,
                 "seat3rdLSt": 0, "seat3rdRSt": 0, "seatDrvLv": 3, "seatPsgLv": 3,
                 "seat2ndLLv": 2, "seat2ndRLv": 2, "seat3rdLLv": 0, "seat3rdRLv": 0},
    "muasTmptMinVal": 18.0, "muasTmptMaxVal": 28.0,
}
FEATURES = {"dstnFclt": [1, 2, 3, 4, 5, 6]}
HISTORY = {"unreadCount": 7}
WAKE = {
    "vehlId": 42, "vin": "TESTVIN0000000000", "rctlStatCode": 3, "keyStat": 3,
    "keyStatDesc": "Charging", "drvtDoorStat": 0, "drvtDoorStatDesc": "Driver's Door Locked",
    "psstDoorStat": 0, "psstDoorStatDesc": "Passenger Door Lock Status",
    "rearDoorStat": 0, "rearDoorStatDesc": "2nd Row L/R Doors Locked",
    "srfStat": 0, "srfStatDesc": "Sunroof Closed", "hdeLampStat": 0, "hdeLampStatDesc": "Off",
    "drvtDoorOpndStat": 0, "drvtDoorOpndStatDesc": "Driver's door closed",
    "psstDoorOpndStat": 0, "psstDoorOpndStatDesc": "Passenger door closed",
    "rearLeftDoorOpndStat": 0, "rearLeftDoorOpndStatDesc": "2nd row left door closed",
    "rearRghtDoorOpndStat": 0, "rearRghtDoorOpndStatDesc": "2nd Row Right Door Closed",
    "tlgtOpndStat": 0, "tlgtOpndStatDesc": "Tailgate Closed",
    "hoodOpndStat": 0, "hoodOpndStatDesc": "Hood Closed",
    "srf": "P", "vcPgt": "Y", "tlgtYn": "T", "evTrvgDist": 310, "isValDTEDisplay": True,
    "pcktDtm": "2026-01-02T11:05:00.000+03:00", "isEv": True, "btrSoc": 61.0,
    "btrChargingStat": 1, "btrChargingStatDesc": "Charging", "btcgCmplTimTim": 9,
    "btcgCmplTimMinu": 20, "btcgType": 1, "btcgTypeDesc": "Normal(AC)Charging Mode",
    "cagg": 1, "caggDesc": "AC Plug Connected", "btr80BtcgTimTim": 3, "btr80BtcgTimMinu": 40,
    "totalDrivingDistance": 5001.0, "retryFlag": False,
}
LOCATION = {
    "vehlId": 42, "vin": "TESTVIN0000000000", "pcktGpsLae": 1.5, "pcktGpsLoe": 2.5,
    "locExYn": False, "rctlStatCode": 3, "rctlStatCodeDesc": "Success", "carDist": 1.0,
    "retryFlag": False,
}
SCHEDULE = {
    "vehlId": 42, "vin": "TESTVIN0000000000", "scdlType": 1, "strtTimCity": None,
    "strtTimMinu": None, "fnhTimCity": None, "fnhTimMinu": None, "days": None,
    "isSuccess": True, "retryFlag": False,
}
ALL = {
    "account": LOGIN, "vehicle": VEHICLE, "status": CACHED, "detail": DETAIL,
    "features": FEATURES, "history": HISTORY, "wake": WAKE, "location": LOCATION,
    "schedule": SCHEDULE,
}
