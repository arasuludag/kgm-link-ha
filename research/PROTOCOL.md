# KGM Link API — Protocol Notes

Reverse-engineering record for the `tr-open-api.kgm-link.com` API used by the
**KGM LINK** iOS app (bundle `com.kgm.link.turkey`, app version `1.0.7.4`,
process name `Ccs`). Turkey region host prefix is `tr-`; other regions likely
mirror the path structure on a different host.

**No secrets in this file.** Header names, byte sizes, and algorithms only — never
captured nonces, signatures, tokens, keys, or personal identifiers.

---

## 1. Transport envelope (VERIFIED against the live server)

### 1.1 Session key
```
K = SecRandomCopyBytes(32);  S = uppercase_hex(K)   # 64-char hex string ("the session key")
```

### 1.2 Server public key — FETCHED (not embedded)
`POST /Common/V1/PublicKey` (unauth, no envelope) -> `{"PublicKey":"<b64 SPKI DER>"}`, an
RSA-2048 key, cached by `TwoWayCryptoManager.fetchPublicKey()`. Can rotate / is region-
specific, so the client fetches it. (The 4 RSA keys first carved from the binary were the
EC digital-key certs, unrelated.)

### 1.3 Envelope — CONFIRMED LIVE (server accepts RSA + HMAC)
```
X-Timestamp = ISO8601 UTC  "yyyy-MM-dd'T'HH:mm:ss'Z'"
X-Nonce     = base64( RSA-2048 PKCS#1 v1.5 ( S.utf8 ) )   # plaintext is S — proven: sending K -> "HMAC failed"
X-Signature = base64( HMAC-SHA256( key=S.utf8, msg=(X-Timestamp + X-Nonce + S).utf8 ) )
+ X-Encrypted:True · IsMobile:True · LangCode:en · Offset:<tz> · Authorization: Bearer <HS256 JWT>
```
Server error codes seen (unencrypted) while probing: `20906 RSA decryption failed`,
`20909 HMAC signature verification failed`. Once both pass the server replies with an
**encrypted** body — proving the envelope is accepted.

### 1.3b THE BYPASS — plaintext bodies (this is what the integration uses)
The body cipher is **not needed**. Send `X-Encrypted: False` with a **plaintext JSON body**
and the server accepts it (the signature covers only `ts+nonce+S`, not the body). Responses
come back as plaintext JSON. Confirmed end-to-end: login, vehicle list, and EV status all work
this way. `makeKeyAndIV` (below) is documented only for completeness.

### 1.4 Body cipher — static secret RECOVERED; KDF shape mapped; exact bytes need a hook
Bodies are **AES-CBC** (80-byte error responses are 5x16), key+IV from
`TwoWayCryptoManager.makeKeyAndIV(key: S)`. Disassembly of `func_100024104`:
```
guard S.count >= 40
arr30 = func_1000238a0()                 # 30-element STATIC array of Swift string fragments
                                         #   (relative-ptr descriptors @ 0x1010395a8)
combined = func_100023c04(arr30, S)      # generic combine of the static array with S
p0 = combined[range0]; p1 = combined[range1]; p2 = combined[range2]   # 3 fixed-range slices
                                         #   bounds seen: 10, 20, 30; Range consts @ 0x101039580/590
built = p0 + p1 + p2                     # append into one hex string
raw   = hexDecode(built)                 # func_100023cc8 ("hex to binary fail")
material = SHA256(raw)                    # CryptoSwift Array<UInt8>.sha256()  -> 32 bytes
# key (32) + iv (16) derived from `material` / `raw`
```
Static secret (recovered, but the integration does not use it — the plaintext bypass
makes it unnecessary): the Info.plist `ENCRYPTED_SECRET_KEY` XOR'd with the bundle id
(repeating), then hex-decoded, yields a 32-byte AES key; `IV_VALUE` deobfuscates the same
way. The literal value is withheld from this repo — it is the vendor's key and is not
needed here.

UNRESOLVED: the 30-element static array's contents + the exact combine/slice order. ~400
brute-force key derivations (S, secret, and combinations) all failed against a known-plaintext
oracle. This is deliberately layered obfuscation; the reliable finish is a **runtime hook** of
`makeKeyAndIV` (Ccs + 0x24104) or CommonCrypto `CCCrypt` to dump the 32-byte key + 16-byte IV
for a known `S` (blocked here by macOS SIP on the hardened app).

## 2. Observed endpoints (base `https://tr-open-api.kgm-link.com`)

Login / account:
- `POST /Customer/V1/Login` — credentials in body → returns JWT + profile
- `POST /Customer/V1/Vehicles` — vehicle list
- `POST /Customer/V1/VehiclesChangeDetail`
- `POST /Customer/V1/VehiclesFixDetail` — static vehicle detail (largish)
- `POST /Customer/V1/VehicleRemoteGroup`
- `POST /Customer/V1/NoticesForApp`
- `POST /Customer/V1/GetImageContents` — vehicle render PNG (see §6.1)
- `POST /DigitalKey/V1/VehicleDetails`
- `POST /Common/V1/BannerImages`

EV status (the important loop):
- `POST /Customer/V1/VehicleStatusCheckCmdEv` — **wakes the car** / requests a fresh
  telemetry pull (small resp, ~216 B → a job/ticket)
- `POST /Customer/V1/VehicleStatusCheckResultEv` — **polled** every ~3–4 s until the
  result is fresh (resp grows 1344 B → 1772 B when the real payload lands)

### Status poll pattern (from capture, 14:47:45 → 14:48:02)
```
CmdEv                -> 216 B   (issue wake/refresh)
ResultEv  (t+3s)     -> 1344 B  (pending)
ResultEv  (t+6s)     -> 1344 B  (pending)
ResultEv  (t+9s)     -> 1344 B  (pending)
ResultEv  (t+12s)    -> 1344 B  (pending)
ResultEv  (t+16s)    -> 1772 B  (fresh telemetry)
```

### HA polling strategy implication
`CmdEv` wakes the car — cheap for the app, expensive for the 12 V battery if HA
does it on a tight schedule. The coordinator MUST distinguish:
- **passive read** — call `ResultEv` only (last cached telemetry, no wake), for the
  frequent poll.
- **active refresh** — `CmdEv` + poll `ResultEv`, only on explicit user request or a
  slow cadence, ideally gated on charging/ignition state.

---

## 3. Response schemas

Unknown until the envelope is decrypted. Fill per endpoint here once `crypto.py`
can round-trip. Do not paste decrypted bodies containing VIN / account id / location.

## 4. Reproduction

Bundle inspected at `/Applications/KGM LINK.app/Wrapper/Ccs.app` (iOS-on-Mac build).
Capture via Proxyman with the cert trusted on macOS; filter process `Ccs`.
`NSAllowsArbitraryLoads=true`, no TrustKit/pinning → MITM works without patching.

---

## 5. API surface & scope (from binary data models)

### Multiple vehicles — YES
`/Customer/V1/Vehicles` returns `vehicleList`; each item has `vehicleId`, `nickname`,
`modelName`, `vin`, `isDefault`. The app is multi-car (a default vehicle + a picker).
The integration creates **one HA device per vehicle** (coordinator per `vehicleId`),
named by `nickname`, with `modelName` as model and `vin` as serial.

### EV status models (response fields to map once decrypted)
`EvBattRsoc` (state of charge %), `BatteryChargingStatus`, `BatteryState`, `BatteryUsage`,
`DrivingSummary*`, `DrivingInfo*`. These live in the `VehicleStatusCheckResultEv` payload.

### Remote commands (present, not yet wired)
`RemoteDoorLockBody` (lock/unlock), `RemoteCharge` + `ChargeAction` (start/stop charge),
`RemoteEngineStartEv`/`RemoteEngineStopEv` + `RemoteHvacStop` (climate/precondition),
`RemoteLampHornOn`/`Off`. Paths are built in-app — capture each action once to confirm
its endpoint, then expose as HA lock/switch/button.

### Vehicle location — RESOLVED (separate endpoint pair)
Car location is its own Cmd/poll-Result pair, same shape as EV status:
`/Customer/V1/LocationFinderCmd` (wakes/locates, ~216 B) then
`/Customer/V1/LocationFinderResult` polled ~3 s until the fix lands (280 B pending ->
300 B fresh). Same envelope + Bearer. Exposed as a HA `device_tracker`. Passive
`LocationFinderResult` returns last-known position without waking the car.

### Session / token refresh
`/Customer/V1/RefreshToken` (Bearer + refresh token in the encrypted body) returns a new
JWT (~2156 B, like Login). Observed flow on token expiry:
`request -> 401 -> RefreshToken -> retry -> 200`. The client implements
401 -> refresh -> retry-once (except on Login/RefreshToken themselves).

### Regions — only `tr`
This app ships `tr-open-api.kgm-link.com` (prod) and `dev-open-api...` (staging) only.
Other countries are separate apps with their own host **and their own embedded server
RSA key**, so only `tr` can be verified here. Region is a config option defaulting to
`tr`; supporting another region means contributing that region's host + public key,
extracted from that region's app the same way (`research/keys/`).


---

## 6. Plaintext schemas (discovered live)

All POST, `X-Encrypted: False`, signed envelope. Auth endpoints need `Authorization: Bearer`.

`/Customer/V1/Login`  body `{eml, password, cnncScn:"1"}`
  -> `{userId, token, expireAt, refreshToken, refreshExpireAt, nickNm, lckYn, pwdChangeRequired}`

`/Customer/V1/Vehicles`  body `{}`  -> `{vehicles:[{vehlId, vin, isEv, saleMdlNm, xrclNm, ownerId, ...}]}`

`/Customer/V1/VehiclesFixDetail`  body `{vehlId}`  -> static detail (model, engine, seats; no SoC)

`/Customer/V1/VehiclesChangeDetail`  body `{vehlId}`  — **CACHED status, NO PIN, NO wake**
  (this is what the app shows on open; poll this for the regular update)
  -> `{btrSoc(%), trvgPsblDist(range), acumTrvgDist(odometer), btrChargingStat, btcgType,
       btcgCmplTimTim/Minu, btr80BtcgTimTim/Minu, btrRsqt, pcktUpdtDtm(last-updated),
       carStatIqDtm, avgTrvgDist, grssTrvgDist, grssAvgSpd, evYn, ...}`

EV status = **two-step** (needs remote PIN; wakes the car):
  `/Customer/V1/VehicleStatusCheckCmdEv`  body `{vehlId, pin}`
     -> `{rctlMnId, isPinLocked, failCount, maxRetryCount, errorCode, errorMessage}`
  `/Customer/V1/VehicleStatusCheckResultEv`  body `{rctlMnId, vehlId}`  (poll every ~4s; `retryFlag`)
     -> `{btrSoc(%), evTrvgDist(range), btrChargingStat, btcgType, btcgCmplTimTim/Minu,
          btr80BtcgTimTim/Minu, totalDrivingDistance, keyStat, drvtDoorStat, srfStat,
          hdeLampStat, *OpndStat (doors/hood/tailgate), isEv, retryFlag}`

Location = same two-step shape:
  `/Customer/V1/LocationFinderCmd`  body `{vehlId, pin, userLatitude, userLongitude}` -> `{rctlMnId, ...}`
  `/Customer/V1/LocationFinderResult`  body `{rctlMnId, vehlId}`
     -> `{pcktGpsLae(lat), pcktGpsLoe(lon), locExYn, carDist, rctlStatCode, retryFlag}`

Notes: only ONE remote command runs at a time ("previous command has not ended yet"); space
Cmd calls out. The PIN is the remote-control PIN with a lockout (`failCount`/`maxRetryCount`).

### 6.1 Complete field lists (live, 2026-12-22)

`tests/payloads.py` holds every response with its exact field names and made-up values;
`custom_components/kgm_link/fields.py` says what each one is taken to mean. New there:

- **`cagg`** — charge plug: `1` = "AC Plug Connected", `15` = "Invalid" (`caggDesc`). In the
  FREE read too. `15` is what an unplugged car sends: it appeared when the cable came out
  and stayed while driving; `0` has not been seen. It stays `1` when
  charging has finished but the cable is still in. Seen on one Torres EVX, so on `15` the
  integration goes by `btcgType` rather than assuming "unplugged" for every model.
- **`btcgType`** — charge type: `0` = "StandBy", `1` = "Normal(AC)Charging Mode"
  (`btcgTypeDesc`). Back to `0` as soon as charging ends, plugged in or not.
- **`avgRof`** — the car's own average consumption, whole numbers, unit in `avgFuelEff`
  ("kWh/100km"). Inferred: it matched battery % / range.
- **`grssTrvgDist` / `grssAvgSpd`** — last trip: distance and average speed. Matched the
  odometer across one real trip.
- **`muasTmptMinVal` / `muasTmptMaxVal`** — the HVAC bounds on the wire. `hvactempMin` /
  `hvactempMax` (§7.4) are only the Swift property names and never appear.
- **`psstDoorStatDesc`** is a bare label ("Passenger Door Lock Status"), not a state. Lock,
  open and lamp codes: `0` = locked / closed / off. No other value has been seen.
- **`rctlStatCode`** `3` = "Success".

`/Customer/V1/VehicleRemoteGroup` `{vehlId}` -> `{dstnFclt: [1..6]}` — supported
`RemoteFeature`s (§7.4).

`/Customer/V1/GetRemoteServicesHistoryCount` `{vehlId}` -> `{unreadCount}` — answers
**HTTP 400** with a valid body and no `returnCode`.

`/Customer/V1/GetImageContents` `{imageId}` -> `{image: <base64 PNG>, imgSz, ...}` —
`imageId` is `vehlImgId` from `vehicleImgs`. About 0.5 MB each. `imgUseType` 1 = the car at
an angle, 5 = from above; `imgtype` 1 and 2 were byte-identical.

`/Customer/V1/QueryScheduleChargeCmd` `{vehlId, pin}` -> `rctlMnId`, then
`/Customer/V1/QueryOverwriteScheduleChargeResult` `{rctlMnId, vehlId}` ->
`{scdlType, strtTimCity, strtTimMinu, fnhTimCity, fnhTimMinu, days, isSuccess, retryFlag}`.
With no schedule set: `scdlType` 1 and the rest null.

`/DigitalKey/V1/VehicleDetails` repeats the vehicle's `dgtlKey` and adds the names of the
people the key is shared with, so the integration does not read it.

---

## 7. Remote commands — FULL SCHEMAS (recovered 2026-08-30, no capture needed)

Recovered **statically** from the app binary's Swift reflection metadata
(`__swift5_fieldmd` field descriptors + `__swift5_reflstr` strings), not from traffic.
See §7.4 for the technique. Every body below is the app's exact `Codable` struct.

### 7.1 Endpoints (all POST, same signed envelope + Bearer, `X-Encrypted: False`)

| Action | Path | Body type |
|---|---|---|
| Lock / unlock doors | `/Customer/V1/RemoteDoor` | `RemoteDoorLockBody` |
| Climate/engine START (EV) | `/Customer/V1/RemoteEngineStartEv` | `RemoteEngineStartV1Body` |
| Climate/engine STOP (EV) | `/Customer/V1/RemoteEngineStopEv` | `RemoteBasicBody` |
| Climate STOP (HVAC only) | `/Customer/V1/RemoteHvacStop` | `RemoteBasicBody` |
| Engine start/stop (ICE) | `/Customer/V1/RemoteEngineStart` / `RemoteEngineStop` | as above |
| Charge START now | `/Customer/V1/ImmediateChargeStartCmd` | `RemoteBasicBody` |
| Charge STOP now | `/Customer/V1/ImmediateChargeCancelCmd` | `RemoteBasicBody` |
| Lights+horn ON | `/Customer/V1/RemoteLampHornOn` | `RemoteLampHornOnBody` |
| Lights+horn OFF | `/Customer/V1/RemoteLampHornOff` | `RemoteBasicBody` |
| Set charge schedule | `/Customer/V1/OverwriteScheduleChargeCmd` | `OverWriteScheduleChargeCmdBody` |
| Read charge schedule | `/Customer/V1/QueryScheduleChargeCmd` | `RemoteBasicBody` |
| Charge-schedule result | `/Customer/V1/QueryOverwriteScheduleChargeResult` | `RemoteControlBody` |
| Remote-service history | `/Customer/V1/GetRemoteServicesHistoryCount` | — |
| Live location (alt) | `/Customer/V1/CurrentVehicleLocation` | — |

**Remote commands take `vehlId`, the same key as every other endpoint.** (An earlier
revision of this file claimed they took `vehicleId` — that came from the Swift property
name and is wrong. The server asks for `vehlId` on all eight command endpoints.)

### 7.2 Request bodies — ⚠️ THESE ARE CodingKeys *PROPERTY* NAMES, NOT WIRE NAMES

**CORRECTION (2026-08-31, proven against the live server.)** The names below are the Swift
property names of each body's `CodingKeys` enum. That enum's **raw values** — the actual JSON
keys — are different and heavily abbreviated. Sending `rearWindowHeatOn` got:

```
/Customer/V1/RemoteEngineStartEv -> 10001 rearWndoHtln is required
```

So `case rearWindowHeatOn = "rearWndoHtln"`. The reflection metadata gives the case *names*;
the raw values are Swift **small strings** (<= 15 UTF-8 bytes), which the compiler materialises
as `movz`/`movk` immediates inside the instruction stream rather than as literals — they are NOT
in `__cstring`, NOT in `__swift5_reflstr`, and NOT findable by a raw byte search. Verified: zero
hits for `rearWndoHtln`, `WndoHtln`, `Wndo`, `Htln` anywhere in the 27 MB binary.

**The structure below is still correct** — the field count, order, and Swift types are right,
and `vehicleId` + `pin` are confirmed correct on the wire (the server accepted both and moved
on to complain about a later field). Only the abbreviated key spellings are unknown.

**How to get the real names — the server spells them out.** It returns `10001 <name> is required`
for the first missing required field, so adding fields one at a time walks the whole body out.
A rejected body is refused at validation and **never reaches the car** — no wake, no 12 V cost —
and it costs no PIN attempts as long as the real PIN is sent. `research/probe_commands.py` runs
this loop for every command endpoint, using a bogus `vehicleId` so a complete body can never
actuate. That is cheaper and safer than a Proxyman capture, which requires driving the real app.

Response DTOs are unaffected: those declare the abbreviated names as the Swift property names
directly (`btrSoc`, `drvtDoorStat`, `seatDrvSt`), so the metadata dump is authoritative for them.

**RECOVERED IN FULL (server-verified, 2026-08-31).** Property name -> wire key:

| Swift property | Wire key | Endpoint |
|---|---|---|
| `vehicleId` | **`vehlId`** | all eight |
| `pin` | `pin` | all eight |
| `isDoorLock` | **`doorLock`** | RemoteDoor |
| `lamp` | `lamp` | RemoteLampHornOn |
| `lampHorn` | `lampHorn` | RemoteLampHornOn |
| `hvacOn` | `hvacOn` | RemoteEngineStartEv |
| `defrostOn` | **`dfstOn`** | RemoteEngineStartEv |
| `rearWindowHeatOn` | **`rearWndoHtln`** | RemoteEngineStartEv |
| `acTemperature` | **`aconTmpt`** | RemoteEngineStartEv |
| `timeoutToTurnOffEngine` | **`tot`** | RemoteEngineStartEv |
| `driveSeat` | **`drvtSeat`** | RemoteEngineStartEv |
| `passengerSeat` | **`psstSeat`** | RemoteEngineStartEv |
| `secondLeftSeat` | **`scndLeftSeat`** | RemoteEngineStartEv |
| `secondRightSeat` | **`scndRghtSeat`** | RemoteEngineStartEv |
| `thirdLeftSeat` | **`thrdLeftSeat`** | RemoteEngineStartEv |
| `thirdRightSeat` | **`thrdRghtSeat`** | RemoteEngineStartEv |

The abbreviation scheme is irregular — `acTemperature` became `aconTmpt` while `lamp` and
`hvacOn` were left alone, `timeoutToTurnOffEngine` collapsed to `tot`, and `Right` is spelled
`Rght`. None of it is derivable from the Swift names; it all had to come from the server.

**These five take nothing but `vehlId` + `pin`:** RemoteEngineStopEv, RemoteHvacStop,
ImmediateChargeStartCmd, ImmediateChargeCancelCmd, RemoteLampHornOff.

### 7.2a The two probe signals

| Response | Means |
|---|---|
| `10001 <name> is required.` | that field is missing **or** its value read as empty |
| `10002 Minimum data length must be 1` | a value was an empty string |
| `20100 Invalid vehicle information.` | **schema satisfied** — the body is complete and well formed, and only the bogus `vehlId` stopped it. This is the success terminator. |

Two traps that cost a probe round each:
1. Seed a discovered field with a plausibly-*typed* value. A wrongly typed one (`vehlId: false`)
   draws a generic `20130 Invalid data` that names no field, stalling the walk.
2. **Stop on 20100.** A walk that keeps mutating the last field after the body is already valid
   will march a working value off the end of its candidate list and report a false failure.

### 7.2c Value encodings — CONFIRMED against the live server

The rules are per-field and NOT uniform. Sending the wrong JSON type gets
`10001 <name> is required` even when the field is present, which reads as a missing
field and is what makes this worth writing down.

| Fields | Accepts | Rejects |
|---|---|---|
| `doorLock`, `hvacOn`, `dfstOn`, `rearWndoHtln`, `lamp`, `lampHorn` | `true`, `false`, `1`, `0` | `"Y"`, `"N"`, `"1"`, `"0"` |
| the six `*Seat` fields | `1`, `0`, `"1"`, `"0"` | `true`, `false`, `"Y"`, `"N"` |
| `aconTmpt`, `tot` | `1`, `"1"` | `true`, `false`, `"Y"`, `"N"`, **and `0`** |

Three things fall out of that:
- **JSON booleans are right for the flags** — including `false`. An earlier probe round
  suggested `false` read as "missing"; that was the probe failing to stop on 20100, not the
  server. Unlock really is `{"doorLock": false}`.
- **Seats are integers**, and booleans are rejected — so they are a numeric scale, not flags.
- **`aconTmpt` and `tot` reject 0**, so both are validated as non-zero numbers. Neither can be
  used to mean "off"; `hvacOn: false` is how you say that.

**Still unverified: what the seat integers MEAN.** The server takes any integer without
telling us the scale. `SeatLevelValue` reads cool_high, cool_mid, cool_low, nope, heat_low,
heat_mid, heat_high — "nope" in the middle is what a symmetric −3..+3 scale looks like, so the
integration uses 0 for off. If instead the enum carries default 0-based raw values then
cool_high=0 and nope=3, and every climate start would be sending maximum seat COOLING for
untouched seats. Watch the seats on the first live climate test; that is the tell.

### 7.2b Body structure (Swift property names + types)

```
RemoteBasicBody        { vehicleId: Int, pin: String }
RemoteDoorLockBody     { vehicleId: Int, pin: String, isDoorLock: Bool }   # true = LOCK
RemoteLampHornOnBody   { vehicleId: Int, pin: String, lamp: Bool, lampHorn: Bool }
RemoteControlBody      { remoteControlId: Int }                            # = rctlMnId

RemoteEngineStartV1Body {
    vehicleId: Int, pin: String,
    hvacOn: Bool, defrostOn: Bool, rearWindowHeatOn: Bool,
    acTemperature: Double,             # °C; bounds are per-vehicle (hvactempMin/hvactempMax)
    timeoutToTurnOffEngine: Int,       # MINUTES the climate/engine runs (app caps at 10)
    driveSeat: Int, passengerSeat: Int,
    secondLeftSeat: Int, secondRightSeat: Int,
    thirdLeftSeat: Int, thirdRightSeat: Int,   # seat level, see SeatLevelValue
}

OverWriteScheduleChargeCmdBody {
    vehicleId: Int, pin: String, scheduleType: Int,
    startTime: Int?, startMinute: Int?, finishTime: Int?, finishMinute: Int?,
    days: [Int],
}
```

`RemoteEngineEntity` / `RemoteEngineSettingsModel` are the app's locally-stored last-used
climate preset (`temperature`, `hvacOn`, `engineOnDuration`, `defrost`, `backHeatLine`).

### 7.3 Command response + result delivery

Every remote command returns `RemoteCommandDTO`:
```
{ rctlMnId, maxRetryCount, failCount, isPinLocked, isInvalidFingerPrintKey,
  errorCode, errorMessage }
```

**THERE IS NO RESULT-POLLING ENDPOINT FOR THESE.** Unlike status/location (Cmd -> Result),
remote command outcomes are delivered to the app by **Firebase PUSH**:
> "The result of the charging start will be notified via a PUSH message."
> "%1$@ request has been sent. Please check the vehicle status for the %1$@ result.
>  (PUSH information retrieval failed)"  <- the app's own fallback

HA cannot receive that push. So the integration must use the app's fallback path: fire the
command, then (optionally, after a delay) re-read vehicle status to observe the effect.
Only `OverwriteScheduleChargeCmd` has a pollable result (`QueryOverwriteScheduleChargeResult`,
which does carry `retryFlag` + `isSuccess`).

Serialisation still applies: only ONE remote command at a time.

### 7.4 Enums

```
BatteryChargingStatus : charging, notCharging, invalid, ccuInternalerror, timeout
    -> declaration order + the CONFIRMED notCharging=2 implies raw values start at 1:
       1=charging, 2=notCharging, 3=invalid, 4=ccuInternalError, 5=timeout.
ChargingGunType : none, ac, dc, unknown, invalid      # btcgType
SeatLevelValue  : cool_high, cool_mid, cool_low, nope, heat_low, heat_mid, heat_high
SeatLevel       : none, level1, level2, level3
SeatOption      : none, heater, ventilation, heaterAndVentilation
SeatPosition    : driver, assistant, secondLeft, secondRight, thirdLeft, thirdRight
RemoteFeature   : engine, door, lamphorn, findParkingSpot, vehicleStatus, batteryCharge
```
Per-vehicle capability + HVAC bounds come from the vehicle detail payloads:
`hvactempMin` / `hvactempMax` (Double?), and `SeatInfoDTO`
(`seatDrvSt/seatPsgSt/seat2ndLSt/...` = supported option, `seatDrvLv/...` = level count).
The app hides unsupported controls ("This vehicle does not support temperature control.").

### 7.5 HOW these were recovered — reuse this instead of capturing

The binary is unstripped Swift; every `Codable` struct's field names sit in the reflection
metadata. No radare2, no Frida, no proxy:

1. `otool -l Ccs | grep -A4 "sectname __swift5_fieldmd"` -> section vmaddr + file offset
   (also `__swift5_reflstr`, `__swift5_typeref`). Slide = vmaddr - fileoffset.
2. Walk `__swift5_fieldmd` as `FieldDescriptor { int32 mangledTypeName(rel), int32 superclass(rel),
   uint16 kind, uint16 recordSize(=12), uint32 numFields }` followed by `numFields` x
   `FieldRecord { uint32 flags, int32 mangledTypeName(rel), int32 fieldName(rel) }`.
   Relative pointers are `offset_of_the_field + value`.
3. `fieldName` -> C string in `__swift5_reflstr` (plain). The descriptor's `mangledTypeName`
   is usually a **symbolic reference**: first byte `0x01` then an int32 relative pointer to
   the nominal type descriptor, whose `Name` is a relative pointer at descriptor+8.
4. Endpoint paths are plain strings: `strings -a Ccs | grep -E "^[A-Za-z]+/V[0-9]/"`.
5. UI-visible constants/labels: `plutil -convert json -o - en.lproj/Localizable.strings`.

Script used: `research/dump_swift_fields.py`.
