# AI Studio — prompt split into 3 parts

Send Part 1 first. After the app is built, send Part 2 as the next message, then Part 3.



=====================================================================

# Part 1 of 3 — Brake-test RUN-file analyzer (parsing + stop detection)

I will give you the specification in 3 parts. Build part 1 now; I will send the next parts as follow-up messages. Keep the code modular so later parts plug in.

## 0. Your role and the one rule that matters most

You are a senior full-stack engineer. Build a **working single-page web application** that reads binary `.RUN` datalogger files from motorcycle brake tests, detects every braking stop, computes all standard values, decides pass/fail per the Iranian national standard **ISIRI 13263** (equivalent to EU Directive 93/14/EEC), and produces a results table.

**Integrity rule (non-negotiable):** every number in the results must be computed by deterministic code from the uploaded files and the settings below. **Never** let a language model generate, estimate, round "nicely", or fill in a measured value. Do **not** call Gemini or any AI API for computations. If a value cannot be computed, show it as missing with the reason. The whole point of this system is that the lab technician currently *estimates* numbers instead of reading them from the logger; the software replaces that with traceable calculation.

## 1. Technology and UI

- React + TypeScript, client-side only (no backend). Files are read with the File API (`ArrayBuffer`).
- UI language: **Persian (Farsi), right-to-left**, font Vazirmatn (Google Fonts). Numbers in Latin digits, left-to-right inside cells.
- Use `crypto.subtle.digest('SHA-256', …)` for file fingerprints.
- Persist cases in `localStorage` (wrapped in try/catch) — this is a prototype.
- Keep the calculation engine in pure TypeScript modules with no UI dependency (`runParser.ts`, `stops.ts`, `standard.ts`, `slots.ts`, `builder.ts`, `integrity.ts`) and include unit tests for the test vectors in section 14.

## 2. Input: one case = one motorcycle = several `.RUN` files

The user selects (or drag-drops) all `.RUN` files of one motorcycle and types the case name (e.g. `002199 falat trail 200`). Each file is one test session. **The file name tells which test it is** (Finglish words, case-insensitive; tokenize the stem with `/[a-z]+/g`):

| token | meaning |
|---|---|
| `khoshk` | dry |
| `khis` | wet |
| `babar`, `babbar` | loaded (rider + load) |
| `bibar` | unloaded |
| `glo`, `jelo` | front brake |
| `aghab` | rear brake |
| `aghabglo` | front and rear |
| `tarkibi` | combined braking (both controls together) |
| `paye` | base test (type-0) |
| `etlaf` | heat fade (type-I) |

File role (first match wins):
1. `etlaf` and `paye` → `fade_base`
2. `etlaf` → `fade_heat` (heating cycle; many consecutive stops)
3. `tarkibi` → `combined`
4. `khoshk` or `khis` → `wet_test` (dry or wet run of the wet-brake test)
5. `paye`, or loaded, or front, or rear → `type0`
6. otherwise `unknown`

Examples: `babar aghab glo.RUN` = type-0 loaded, front & rear. `khis bibar aghab glo.RUN` = wet, unloaded, front & rear. `paye etlaf.RUN` = fade base. `etlaf aghab glo.RUN` = heating cycle.

## 3. Parsing the binary `.RUN` file (Race Technology DL1/DL2 serial format)

The file is a stream of messages: `[channel id byte][data bytes…][checksum byte]`.
- `checksum = (sum of all bytes of the message including the id, excluding the checksum) & 0xFF`.
- Message total length (id + data + checksum) is fixed per channel id:

```
1:9  2:11  4:7  5:21  6:6  7:6  8:6  9:5  10:14  11:10  12:3  14:5  15:5  16:5  17:5  18:5
20..51:4 (analogue inputs 1..32)
52:67 53:11 54:6 55:10 56:10 57:10 58:11 59:11 60:11 61:11 62:11 63:3 64:5 65:30 66:11
67:4 68:4 69:42 70:42 71:3 72:5 73:5 74:5 75:6 76:24 77:3 78:6 79:4 80:4 81:5 82:5 83:5 84:5
85:10 86:5 87:5 88:5 89:5 90:6 91:5 92:4 93:5 94:6 95:5 96:10 97:8 101:19 103:17 104:9 105:11
```
- Variable-length ids `3, 19, 102`: total length = `byte[p+1] + 3`.
- Parser loop: at position `p`, read id `t`, get length; if the length is known, fits in the buffer and the checksum matches, emit the message and `p += len`; otherwise `p += 1` (skip one byte, count it as skipped).

Channels used (`b` = data bytes after the id):
- **64 Processed speed** (100 Hz): `raw = b0<<16 | b1<<8 | b2` as **signed 24-bit**; `speed_kmh = max(raw × 0.001379060159, 0)`. Each speed message is one sample. **Sample time = sample index × 0.01 s** (messages are written in bursts, so do not use arrival order for time).
- **20…51 Analogue 1…32**: `volts = (b0<<8 | b1) × 5/65536`. Analogue input number = id − 19. Front-brake load cell = analogue **6** (id 25), rear-brake load cell = analogue **8** (id 27) (configurable). Keep the latest value of each and attach it to every speed sample ("sample-and-hold").
- **9 Time stamp**: `(b0<<16 | b1<<8 | b2) × 0.01 s`. Used only to detect data loss (below).
- **10 GPS position**: longitude = signed int32 big-endian of `b[0..3]` × 1e-7, latitude = signed int32 of `b[4..7]` × 1e-7. Take the first fix with `10 < |lat| < 80` and `0 < |lon| < 180`.

**Data-loss detection:** record `(sampleIndex, timestamp)` for every channel-9 message. For consecutive triples, `e01 = (s1−s0) − (i1−i0)`, `e12 = (s2−s1) − (i2−i1)`. Ignore a single corrupt stamp (`|e01|>12 && |e12|>12 && |(s2−s0)−(i2−i0)| ≤ 12`). Otherwise if `|e01| > 12` record an event `(i1, e01)`. Merge events closer than 300 samples by summing their errors. A net error `> 5` ticks is a gap: insert `net × 0.01 s` into the time axis at that sample (time jumps forward; speed across the gap is linearly interpolated). A net error `< −5` is only reported as an anomaly. Reject the file if it has fewer than 50 speed samples.

**Distance:** cumulative trapezoid of speed: `d[i] = d[i−1] + (v[i]+v[i−1])/2/3.6 × dt` (skip the increment when `dt ≤ 0` or `dt > 3 s`).

Store per file: SHA-256, byte size, skipped bytes, sample count, duration, latitude/longitude, which analogue channels appeared, and whether the front/rear load-cell channels were present.

## 4. Load-cell channel levels (per channel, per file)

Take every k-th sample (`k = max(1, n/20000)`):
- `base` = median; `mad` = median of `|x − base|` (min 1e-9); `peak` = 99.5th percentile; `span = peak − base`.
- channel is **live** if `span > max(12·mad, 0.004 V)`.
- activation threshold `thr = base + max(6·mad, 0.15·span)`; onset threshold `onset = base + max(3·mad, 0.04·span)` (infinite if not live).

## 5. Stop detection

Constants: `STOP_KMH = 0.5`, `MIN_START_KMH = 25`, `MIN_TEST_FRAC = 0.70`, `RELEASE_S = 1.0`, `DECEL_START = 0.3 m/s²`, `SMOOTH_S = 0.20 s`, `Vp = 60 km/h`.

`active[i] = front[i] > thrF || rear[i] > thrR`.

**A. Force-triggered stops.** Scan `i`; when `active[i]` and `v[i] ≥ 25`: walk back from `i` while the previous sample is above the onset threshold on either channel and less than 1.5 s before `i` → that index `a` is the brake start (`how = "force"`). Then skip forward while `v[j] > 0.5` and (still active, or less than 0.3 s since `i`, or any active sample within the last 1.0 s); continue scanning after that.

**B. Speed-triggered stops** (load cell not working), so no stop is hidden: at each moment where speed drops through 0.5 km/h, walk back in steps of 5 samples (max 25 s) while the mean of the 30 samples before is greater than the mean of the 30 after + 0.25 km/h. If the speed at that point is ≥ 40 km/h and it does not overlap a force-triggered stop (within 3 s of its end or inside it), add it with `how = "speed"`. Do not add another until speed has risen above 5 km/h again.

Sort starts by index, measure each (section 6), and **drop** a stop if `V < 0.70 × Vp`, or if it is incomplete and dropped less than half its speed. Number the remaining stops 1, 2, 3… in time order.

## 6. Measuring one stop (start index `a`)

**End `b`:** move forward while `v > 0.5`. Track the minimum speed. If speed rises more than 3 km/h above the minimum: if the minimum ≤ 0.1·V, end at the minimum and **extrapolate** the rest; else the stop is *released* (incomplete). For force stops, if no active sample for more than 1.0 s: if speed at the last active sample > 0.1·V → released; else remember the release speed (warning only). Abort as released after 25 s. `complete = (v[b] ≤ 0.5 or extrapolated) and not released`.

**Start of L (rule `l_start = "force"`, per the lab's written brake-test procedure):** L and V start at the moment the rider starts to activate the brake control (index `a`, the load-cell onset found above). When two controls are needed, the first control activated counts. V = speed at that moment, and amfdd uses that V. If the stop was found from the speed drop only (no load-cell signal), use `a` too and add a warning that L may be slightly short. (Older lab practice, `l_start = "vp"`: if V0 > Vp, count V and L from the moment speed reaches Vp. Keep it as a selectable setting.)

**Values:**
- `L = d[b] − d[startL]` (m). If extrapolated: `L += (v[b]/3.6)² / (2·amfdd)`.
- **Mean fully developed deceleration:** `amfdd = (vb² − ve²) / (25.92 × (se − sb))` with `vb = 0.8·V`, `ve = 0.1·V` (km/h), and `sb`, `se` = distance where the speed first falls to vb and ve (linear interpolation between samples), searched from the L start to `b`.
- **Corrected distance:** `Lc = round(L,2) × (Vp / round(V,2))²`. Use the rounded values, the same as the portal formula.
- **amax:** speed → 7-sample median filter → moving average of ±round(0.20/dt/2) samples → central derivative `−Δv/3.6/Δt`; skip points within 0.4 s of a data gap; amax = maximum.
- **Brake type:** fraction of samples in `[a,b]` above `thr` per channel; > 25% counts as on. Both on → `combined`, front only → `front`, rear only → `rear`, none → `unknown` (warning).
- **Control force:** mean raw volts of the samples above `thr` in `[a,b]`, converted to newtons (section 7). Round to 0.1 N.

**Validity (`valid = complete && no issues`):**
- issues: not stopped completely ("brake released at X km/h"); amfdd not computable; L outside 1–200 m; amfdd outside 0.5–12; more than 1.0 s of data lost inside the stop.
- warnings: released below 0.1·V (allowed); control touched > 0.5 s before the L start (also show L measured from first force); speed-triggered detection; amax < 0.95·amfdd; amax > 2.2·amfdd + 1; front force outside 0–250 N; rear force outside 0–600 N; small interpolated gap.

Per-stop output: `id, t_start, t_end, brake, complete, V, V_onset, V_end, L, Lc, amfdd, amax, force_front_N, force_rear_N, issues[], warnings[], valid`. Round V, L, Lc, amfdd, amax to 2 decimals.

## Deliver now
- Upload several `.RUN` files and type a case name.
- Show the files with their role labels, GPS position and SHA-256.
- Show every detected stop in a table (id, brake, V, L, Lc, amfdd, amax, forces in volts for now, valid, issues and warnings).
- Show a speed and force chart per file with the stops shaded.


=====================================================================

# Part 2 of 3 — Force, slots, standard limits and verdicts

Add the following to the existing app. Same rules as before: every number comes from code, never from the model.

## 7. Force: volts → newtons (method of the lab's Race Technology software)

Settings: front gain **2530.862 N/V**, rear gain **3971.696 N/V**, front rest force **1.09 N**, rear rest force **7.78 N**, mode `"lab"`.
1. Display force: `N_display = raw_volts × gain + rest_force`. In lab mode the file baseline is **not** subtracted. These gains were fitted from calibration RUN files with 20/50/70 N applied; the average error against the official Honda report is −0.1%.
2. Certificate correction (display → true): `kgf = N_display / 9.80665; N_true = (kgf − intercept) / slope × 9.80665`.

| cert key | load cell | cert no. | slope | intercept (kgf) | range |
|---|---|---|---|---|---|
| LTD_R | hand lever, right (front brake) | M041016/212-7 | 1.0015 | −0.0174 | 90 kgf |
| LTD_L | hand lever, left (scooter rear) | M041016/212-8 | 1.0015 | −0.0197 | 90 kgf |
| LTP | foot pedal (rear brake) | M041016/212-9 | 1.0011 | −0.1009 | 75 kgf |

Front uses LTD_R, rear uses LTP. Certificates issued 1404/10/20 and valid until **2027-01-10**: show a warning when fewer than 30 days remain and an error after expiry. If the gains are not set, the force is missing; **there is no manual force entry**.

Calibration tool (manager only): in a calibration RUN, find plateaus where the signal stays above `base + 0.15·span` for ≥ 0.5 s (base = 5th percentile, span to the 99.9th percentile). Plateau value = median of the quietest 1-second window minus base. The user types the display readings (N or kgf ×9.80665) in order. Least-squares fit `N = gain·V + offset`.

## 8. Test slots and the fixed stop-selection rule

15 slots, each filled by one stop:

| slot | group | brake | condition |
|---|---|---|---|
| t0_front / t0_rear / t0_comb | type0 (clause A-2.1, cold, loaded) | front / rear / combined | base |
| wet_u_f_dry, wet_u_f_wet | wet_u_f (1-2-4 wet, unloaded, front) | front | dry_u / wet_u |
| wet_u_r_dry, wet_u_r_wet | wet_u_r | rear | dry_u / wet_u |
| wet_l_f_dry, wet_l_f_wet | wet_l_f (loaded) | front | dry_l / wet_l |
| wet_l_r_dry, wet_l_r_wet | wet_l_r | rear | dry_l / wet_l |
| fade_f_init, fade_f_final | fade_f (A-1.4 type-I) | front | fade_init / fade_final |
| fade_r_init, fade_r_final | fade_r | rear | fade_init / fade_final |

Which file roles a slot accepts:
- base: `type0` or `fade_base` (combined slot: only `combined`).
- dry_u / wet_u / dry_l / wet_l: role `wet_test` and wet/dry must match. Loaded slots need `loaded`; unloaded slots need `unloaded` or not loaded.
- fade_init: `fade_base`, `type0` or `fade_heat`. fade_final: only `fade_heat`.
- The stop's brake must equal the slot brake.

**Deterministic auto-selection (v4). The same input must always give the same choice:**
1. Candidates = valid stops, brake ≠ unknown, `|V − Vp| ≤ 8`, from accepted files.
2. Choose the file by the highest (name score, preference score):
   - name score: 1 if the file name mentions this slot's side (or mentions no side), 0 if it mentions only the other side.
   - preference: base slots: type0 without `paye` = 3, type0 with `paye` = 2, others 1. fade_init: fade_base 4, fade_heat 3, type0 with paye 2, else 1.
3. Inside that file:
   - fade_final → the **last** valid stop of the heating cycle.
   - fade_init from a fade_heat file → the **first** stop.
   - otherwise → prefer `|V−Vp| ≤ 3`, then the smallest `|V−Vp|`, then the later stop.
4. Record `{file, stop, auto: true, rule}`.

The expert may override a slot only by choosing another stop **and writing a reason (≥ 5 characters) and their name**. Store the system's original choice next to it. Overrides are shown as warnings and on the manager page. "Test not performed" checkboxes exist per group (and for combined braking), logged with the user's name.

Per-slot checks: `|V−Vp| > 8` → error; `> 3` → warning; detected brake ≠ slot brake → warning; file name does not mention this side → warning. The same stop used in two slots → warning.

## 9. Standard limits (ISIRI 13263 tables A-1…A-3)

`S_max = 0.1·Vp + Vp²/k`. Category motorcycle 2-wheel (L3e), default:

| brake | min amfdd (m/s²) | k | S_max at Vp=60 |
|---|---|---|---|
| front | 4.4 | 115 | 37.30 m |
| rear | 2.9 | 75 | 54.00 m |
| combined (lab uses note 2: loaded, both controls) | 5.8 | 150.3 | 29.95 m |

Other categories (selectable): moped 2w front 3.4/90, rear 2.7/70, combined 4.4/115. Moped 3w 2.7/70, 2.7/70, 4.4/115. Sidecar 3.6/95, 3.6/95, 5.4/140. Motorcycle 3w combined only 5.0/130. Table value for 2w combined without note 2: 5.1/132.

Measurement uncertainty (lab report): decel `u = 0.0471 m/s²`, distance `u = 0.036 m`, speed `u = 0.411 km/h`.

## 10. Results per section

**Type-0 (per brake):** V, force, amfdd, L, Lc.
- min-decel verdict = `amfdd ≥ a_min`; max-distance verdict = `Lc ≤ S_max`; result = both.
- For combined braking the force is shown as `hand/foot` (e.g. `140.1/158.0`).

**Wet brake (per group, dry and wet stops):** for each stop show V, amfdd, L, Lc, amax, force, brake temperature (manual).
- required wet decel = `0.6 × amfdd_dry`.
- result = `amfdd_wet ≥ round(0.6 × amfdd_dry, 2)`.
- Manual per group: gear, odometer (optional). Also water in the drum, front/rear (yes/no/–).
- Information only: `Lwet/Ldry = Lc_wet/Lc_dry × 100` (integer %; warn if outside 70–200%), and `amax_wet/amax_dry × 100`.

**Heat fade, type-I (per side):** `S2_max = 1.67 × Lc_initial − 0.67 × 0.1 × V_initial`. Result = `Lc_final ≤ S2_max`. Show V, amfdd, L, Lc, force and temperature for initial and final.
- warning if final force > initial force × 1.02 (clause A-1.4.1.2.3);
- warning if the hot stop came more than 60 s after the previous stop;
- warning if the chosen final stop is not the last valid stop of that side in the file.

**Clause summaries:** front/rear 1-2-4 = OK only if both wet groups of that side are OK. A-1.4 front/rear = the fade result.

**Probability of compliance (JCGM 106, normal distribution).** Mark it "to be confirmed by the quality manager".
- `Φ(z) = 0.5·(1 + erf(z/√2))`.
- Minimum limit: `p = Φ((x − limit)/u)`. Maximum limit: `p = Φ((limit − x)/u)`.
- Type-0: `p = min(p_decel, p_distance)`. Wet: decel only. Fade: distance only.
- Show `p` as an integer % and the false accept/reject probability `min(p, 1−p)` as a % with 1 decimal.

**Verdicts:** pass = «تایید» → portal `OK`; fail = «مردود» → `NOT OK`; not applicable = «کاربرد ندارد» → `N/A`. Water: «بله» → front `YES`, rear `OK`; «خیر» → `NO`; otherwise `N/A`.

**Formatting:** 2 decimals for V, L, Lc, amfdd, amax and S_max; 1 decimal for force. Numbers go to the portal as plain strings without trailing zeros (`f"{v:g}"`).

## 14. Test vectors (must pass)

Formulas (official lab report 0015793):
- `Lc(25.14, 60.12, 60) = 25.04`; `Lc(53.15, 59.2) = 54.60`; `Lc(58.36, 60.17) = 58.03`; `Lc(59.14, 60.28) = 58.59`; `Lc(68.15, 60.32) = 67.43`; `Lc(33.25, 60.28) = 32.94`.
- `round(0.6×2.56,2) = 1.54`; `0.6×2.51 → 1.51`; `2.48 → 1.49`; `2.47 → 1.48`; `2.54 → 1.52`; `2.5 → 1.5`.
- ratios: `58.03/54.6 → 106%`; `66.78/58.59 → 114%`; `68.87/63.54 → 108%`; `67.43/61.98 → 109%`; `3.95/3.97 → 99%`.
- fade S2_max: `(25.04, 60.12) → 37.79`; `(30.83, 60.36) → 47.44`; `(28.01, 60.14) → 42.75`.
- S_max: `(60,115) → 37.30`; `(60,75) → 54.00`; `(60,150.3) → 29.95`.

Real file `002199 falat trail 200`, settings above:
- `babar aghab glo.RUN`: stop 1 front V 60.63, L 36.23, Lc 35.48, amfdd 4.85, force 140.1 N → pass. Stop 2 rear V 61.62, L 45.32, Lc 42.97, amfdd 3.82, force 158 N → pass.
- `etlaf aghab glo.RUN`: 20 valid stops alternating front/rear. Auto: fade_f_init = #1, fade_f_final = #19, fade_r_init = #2, fade_r_final = #20.
  - front: S2_max 91.85, Lc_final 58.98 → pass;
  - rear: S2_max 96.83, Lc_final 70.12 → pass.
- Wet unloaded rear: amfdd dry 2.34, wet 1.24 < 1.40 → **fail** (the system must report it honestly).

## 15. Default settings (JSON)

```json
{"vp":60,"category":"motorcycle_2w","combined_mode":"loaded_alt","front_channel":6,"rear_channel":8,
 "cal_front_gain":2530.862,"cal_front_offset":-1.027,"cal_rear_gain":3971.696,"cal_rear_offset":0.002,
 "force_zero":"lab","rest_front_N":1.09,"rest_rear_N":7.78,"cal_front_cert":"LTD_R","cal_rear_cert":"LTP",
 "v_warn":3,"v_block":8,"l_start":"force","u_decel":0.0471,"u_distance":0.036,"u_speed":0.411,
 "track_lat":34.7884,"track_lon":50.8003,"track_radius_m":1500}
```

## Deliver now
- Forces in newtons.
- Automatic slot assignment.
- A results page grouped by test with verdicts and probability of compliance.
- A "Test vectors" screen that runs section 14.


=====================================================================

# Part 3 of 3 — Expert workflow, integrity controls, lock and manager page

Add the following to the existing app.

## 11. Manual inputs (the only things the expert types)

- Weather: ambient temperature °C, humidity %, pressure kPa, wind m/s.
- Type-0 brake temperatures, front and rear.
- Per wet stop: brake temperature. Per wet group: gear; odometer (optional).
- Per fade stop: brake temperature and note (optional). Per fade group: odometer (optional).
- Water in the drum, front and rear.

Nothing measured is typeable.

Allowed test conditions: warn (not block) if ambient temperature is outside 4–45 °C or wind speed is above 5 m/s.

## 12. File-integrity controls

1. Unreadable file → error.
2. Two files with the same SHA-256 in one case → error ("copy with another name").
3. Global registry `sha256 → {case, file}`: a file already registered to **another** motorcycle → error, and the upload is rejected. If the file is no longer in the owner's case, transfer ownership and log it.
4. GPS: distance (haversine, R = 6371000 m) from the track centre **34.7884, 50.8003** (Shokouhieh track, Qom) greater than **1500 m** → error. No GPS → warning. Centre and radius are settings.
5. Manual stop overrides → warning with name and reason.
6. Show these as a 4-item checklist (green/red) on the case page.

**Final lock:** allowed only when there are no errors. It stores `{by, at, fingerprint}`. Fingerprint = SHA-256 of canonical JSON containing:
- the file hashes,
- the slot assignments,
- the manual inputs,
- the N/A flags,
- every `(field key, value)`.

After locking nothing can change. If the recomputed fingerprint differs later, show an error "data changed after final registration". Unlocking needs the manager PIN, name and reason, and is logged. Keep an append-only audit log per case (time, user, action, details).

## 13. Screens

1. **Expert page**: expert name box (required for any action); case list; case page with three numbered steps:
   - ① results table (per group: file · stop, V, L, Lc, amfdd, force, verdict, "change" link) plus the integrity checklist;
   - ② day-of-test inputs, with missing ones in red;
   - ③ errors (block locking), warnings, collapsible calculation notes, and the button "ثبت نهایی و قفل پرونده".
   - Override dialog: speed (black) and force (front orange, rear blue) chart of the file with stops shaded; list of stops with V/L/Lc/amfdd/validity; reason box.
2. **Export**: for a locked case, show a table of all output values and offer JSON and CSV download (keys = the system keys of section 10, plus the external field names of Appendix A).
3. **Manager page (PIN)**:
   - KPIs: cases, locked, overrides, integrity errors, portal discrepancies;
   - per-case detail: integrity, overrides with reasons, N/A groups, portal discrepancy table, unlock history, audit log;
   - settings: Vp, channels, gains, rest forces, certificates, uncertainties, track centre and radius; the calibration tool.

## 16. What to deliver in this prototype

1. Upload `.RUN` files → parsed list of files with role labels and detected stops.
2. Full results with verdicts, integrity checklist, overrides with reason, manual inputs, lock.
3. JSON/CSV export and the manager page.
4. A "Test vectors" screen that runs section 14 and shows pass/fail.
5. If something in this specification is ambiguous, choose the option that keeps numbers traceable to the file, and list your assumptions on an "About" screen. Never invent data.

---

## Appendix A — system key → external result-form field name(s)

Keys follow section 10 (`{slot}_V`, `_N`, `_amfdd`, `_L`, `_Lc`, `_res`, `_pc`, `_pfa`, …). Verdict values use OK / NOT OK / N/A in the export.

```
ambient_temp -> ambient_temperature
humidity -> humidity, relative_humidity
pressure_kpa -> ambient_pressure, atmospheric_pressure
wind -> wind_speed
tire_front -> front_tier_size
tire_rear -> rear_tier_size
rider_mass -> motorcyclist_mass
mass_unloaded -> motorcycle_mass_without_load
vp -> test_recommended_speed
t0_temp_front -> front_brake_temperature
t0_temp_rear -> rear_brake_temperature
min_front -> minimum_fully_developed_negative_acceleration_of_the_front_wheel
min_rear -> minimum_fully_developed_negative_acceleration_of_the_rear_wheel
min_comb -> minimum_fully_developed_negative_acceleration_simultaneously
u_decel -> uncertainty_negative_acceleration
u_dist -> uncertainty_distance
u_speed -> uncertainty_speed
t0_front_V -> front_brake_speed_test
t0_front_N -> front_brake_control_section_force
t0_front_amfdd -> front_brake_measured_performance_m_s2
t0_front_L -> front_brake_measured_performance_m
t0_front_res -> front_brake_result
t0_front_na -> front_brake_result
t0_front_pc -> compliance_probability_1
t0_front_pfa -> wrong_result_1
t0_rear_V -> rear_brake_speed_test
t0_rear_N -> rear_brake_control_section_force
t0_rear_amfdd -> rear_brake_measured_performance_m_s2
t0_rear_L -> rear_brake_measured_performance_m
t0_rear_res -> rear_brake_result
t0_rear_na -> rear_brake_result
t0_rear_pc -> compliance_probability_2
t0_rear_pfa -> wrong_result_2
t0_comb_V -> simultaneous_braking_speed_test
t0_comb_N -> simultaneous_braking_control_section_force
t0_comb_amfdd -> simultaneous_braking_measured_performance_m_s2
t0_comb_L -> simultaneous_braking_measured_performance_m
t0_comb_res -> simultaneous_braking_result
t0_comb_na -> simultaneous_braking_result
t0_comb_pc -> compliance_probability_3
t0_comb_pfa -> wrong_result_3
wet_u_f_km -> no_load_front_brake_odometer
wet_u_f_vp -> no_load_front_brake_test_recommended_speed
wet_u_f_gear -> no_load_front_brake_selected_gear
wet_u_f_pc -> compliance_probability_4
wet_u_f_pfa -> wrong_result_4
wet_u_f_dry_V -> no_load_front_brake_dry_brake_test_speed
wet_u_f_dry_amfdd -> no_load_front_brake_dry_brake_measured_performance_m_s2
wet_u_f_dry_L -> no_load_front_brake_dry_brake_measured_performance_m
wet_u_f_dry_amax -> no_load_front_brake_dry_brake_maximum_of_negative_acceleration
wet_u_f_dry_N -> no_load_front_brake_dry_brake_control_section_force
wet_u_f_dry_temp -> no_load_front_brake_dry_brake_temperature
wet_u_f_wet_V -> no_load_front_brake_wet_brake_test_speed
wet_u_f_wet_amfdd -> no_load_front_brake_wet_brake_measured_performance_m_s2
wet_u_f_wet_L -> no_load_front_brake_wet_brake_measured_performance_m
wet_u_f_wet_amax -> no_load_front_brake_wet_brake_maximum_of_negative_acceleration
wet_u_f_wet_N -> no_load_front_brake_wet_brake_control_section_force
wet_u_f_wet_temp -> no_load_front_brake_wet_brake_temperature
wet_u_r_km -> no_load_rear_brake_odometer
wet_u_r_vp -> no_load_rear_brake_test_recommended_speed
wet_u_r_gear -> no_load_rear_brake_selected_gear
wet_u_r_pc -> compliance_probability_5
wet_u_r_pfa -> wrong_result_5
wet_u_r_dry_V -> no_load_rear_brake_dry_brake_test_speed
wet_u_r_dry_amfdd -> no_load_rear_brake_dry_brake_measured_performance_m_s2
wet_u_r_dry_L -> no_load_rear_brake_dry_brake_measured_performance_m
wet_u_r_dry_amax -> no_load_rear_brake_dry_brake_maximum_of_negative_acceleration
wet_u_r_dry_N -> no_load_rear_brake_dry_brake_control_section_force
wet_u_r_dry_temp -> no_load_rear_brake_dry_brake_temperature
wet_u_r_wet_V -> no_load_rear_brake_wet_brake_test_speed
wet_u_r_wet_amfdd -> no_load_rear_brake_wet_brake_measured_performance_m_s2
wet_u_r_wet_L -> no_load_rear_brake_wet_brake_measured_performance_m
wet_u_r_wet_amax -> no_load_rear_brake_wet_brake_maximum_of_negative_acceleration
wet_u_r_wet_N -> no_load_rear_brake_wet_brake_control_section_force
wet_u_r_wet_temp -> no_load_rear_brake_wet_brake_temperature
wet_l_f_km -> under_load_front_brake_odometer
wet_l_f_vp -> under_load_front_brake_test_recommended_speed
wet_l_f_gear -> under_load_front_brake_selected_gear
wet_l_f_pc -> compliance_probability_6
wet_l_f_pfa -> wrong_result_6
wet_l_f_dry_V -> under_load_front_brake_dry_brake_test_speed
wet_l_f_dry_amfdd -> under_load_front_brake_dry_brake_measured_performance_m_s2
wet_l_f_dry_L -> under_load_front_brake_dry_brake_measured_performance_m
wet_l_f_dry_amax -> under_load_front_brake_dry_brake_maximum_of_negative_acceleration
wet_l_f_dry_N -> under_load_front_brake_dry_brake_control_section_force
wet_l_f_dry_temp -> under_load_front_brake_dry_brake_temperature
wet_l_f_wet_V -> under_load_front_brake_wet_brake_test_speed
wet_l_f_wet_amfdd -> under_load_front_brake_wet_brake_measured_performance_m_s2
wet_l_f_wet_L -> under_load_front_brake_wet_brake_measured_performance_m
wet_l_f_wet_amax -> under_load_front_brake_wet_brake_maximum_of_negative_acceleration
wet_l_f_wet_N -> under_load_front_brake_wet_brake_control_section_force
wet_l_f_wet_temp -> under_load_front_brake_wet_brake_temperature
wet_l_r_km -> under_load_rear_brake_odometer
wet_l_r_vp -> under_load_rear_brake_test_recommended_speed
wet_l_r_gear -> under_load_rear_brake_selected_gear
wet_l_r_pc -> compliance_probability_7
wet_l_r_pfa -> wrong_result_7
wet_l_r_dry_V -> under_load_rear_brake_dry_brake_test_speed
wet_l_r_dry_amfdd -> under_load_rear_brake_dry_brake_measured_performance_m_s2
wet_l_r_dry_L -> under_load_rear_brake_dry_brake_measured_performance_m
wet_l_r_dry_amax -> under_load_rear_brake_dry_brake_maximum_of_negative_acceleration
wet_l_r_dry_N -> under_load_rear_brake_dry_brake_control_section_force
wet_l_r_dry_temp -> under_load_rear_brake_dry_brake_temperature
wet_l_r_wet_V -> under_load_rear_brake_wet_brake_test_speed
wet_l_r_wet_amfdd -> under_load_rear_brake_wet_brake_measured_performance_m_s2
wet_l_r_wet_L -> under_load_rear_brake_wet_brake_measured_performance_m
wet_l_r_wet_amax -> under_load_rear_brake_wet_brake_maximum_of_negative_acceleration
wet_l_r_wet_N -> under_load_rear_brake_wet_brake_control_section_force
wet_l_r_wet_temp -> under_load_rear_brake_wet_brake_temperature
fade_f_km -> front_brake_heat_loss_odometer
fade_f_pc -> compliance_probability_8
fade_f_pfa -> wrong_result_8
fade_f_init_V -> front_brake_initial_base_test_test_speed
fade_f_init_amfdd -> front_brake_initial_base_test_measured_performance_m_s2
fade_f_init_L -> front_brake_initial_base_test_measured_performance_l
fade_f_init_N -> front_brake_initial_base_test_control_section_force
fade_f_init_temp -> front_brake_initial_base_test_temperature
fade_f_init_note -> front_brake_initial_base_test_considerations
fade_f_final_V -> front_brake_final_base_test_test_speed
fade_f_final_amfdd -> front_brake_final_base_test_measured_performance_m_s2
fade_f_final_L -> front_brake_final_base_test_measured_performance_l
fade_f_final_N -> front_brake_final_base_test_control_section_force
fade_f_final_temp -> front_brake_final_base_test_temperature
fade_f_final_note -> front_brake_final_base_test_considerations
fade_r_km -> rear_brake_heat_loss_odometer
fade_r_pc -> compliance_probability_9
fade_r_pfa -> wrong_result_9
fade_r_init_V -> rear_brake_initial_base_test_test_speed
fade_r_init_amfdd -> rear_brake_initial_base_test_measured_performance_m_s2
fade_r_init_L -> rear_brake_initial_base_test_measured_performance_l
fade_r_init_N -> rear_brake_initial_base_test_control_section_force
fade_r_init_temp -> rear_brake_initial_base_test_temperature
fade_r_init_note -> rear_brake_initial_base_test_considerations
fade_r_final_V -> rear_brake_final_base_test_test_speed
fade_r_final_amfdd -> rear_brake_final_base_test_measured_performance_m_s2
fade_r_final_L -> rear_brake_final_base_test_measured_performance_l
fade_r_final_N -> rear_brake_final_base_test_control_section_force
fade_r_final_temp -> rear_brake_final_base_test_temperature
fade_r_final_note -> rear_brake_final_base_test_considerations
SUMMARY
clause_1_2_4_front_result = all OK of ['wet_u_f_res', 'wet_l_f_res']
clause_1_2_4_rear_result = all OK of ['wet_u_r_res', 'wet_l_r_res']
clause_1_4_a_front_result = all OK of ['fade_f_res']
clause_1_4_a_rear_result = all OK of ['fade_r_res']
```
