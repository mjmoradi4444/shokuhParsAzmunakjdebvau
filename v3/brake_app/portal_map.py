"""
نگاشت فیلدهای سامانه به نام فیلدهای فرم پرتال parsazmoon.com (صفحه admin/order_items/edit/<id>).
نام‌ها از خود فرم خوانده شده‌اند (۱۴۰۵/۰۸/۱۸). اگر پرتال فرمش را عوض کند، فقط همین فایل باید به‌روز شود.
"""
VERDICT = {"تایید": "OK", "مردود": "NOT OK", "کاربرد ندارد": "N/A"}

# کلید سامانه → یک یا چند نام فیلد پرتال
DIRECT = {
    "ambient_temp": ["ambient_temperature"],
    "humidity": ["humidity", "relative_humidity"],
    "pressure_kpa": ["ambient_pressure", "atmospheric_pressure"],
    "wind": ["wind_speed"],
    "tire_front": ["front_tier_size"],
    "tire_rear": ["rear_tier_size"],
    "rider_mass": ["motorcyclist_mass"],
    "mass_unloaded": ["motorcycle_mass_without_load"],
    "vp": ["test_recommended_speed"],
    "t0_temp_front": ["front_brake_temperature"],
    "t0_temp_rear": ["rear_brake_temperature"],
    "min_front": ["minimum_fully_developed_negative_acceleration_of_the_front_wheel"],
    "min_rear": ["minimum_fully_developed_negative_acceleration_of_the_rear_wheel"],
    "min_comb": ["minimum_fully_developed_negative_acceleration_simultaneously"],
    "u_decel": ["uncertainty_negative_acceleration"],
    "u_dist": ["uncertainty_distance"],
    "u_speed": ["uncertainty_speed"],
}

T0 = {"t0_front": ("front_brake", 1), "t0_rear": ("rear_brake", 2), "t0_comb": ("simultaneous_braking", 3)}
for slot, (p, n) in T0.items():
    DIRECT.update({
        f"{slot}_V": [f"{p}_speed_test"],
        f"{slot}_N": [f"{p}_control_section_force"],
        f"{slot}_amfdd": [f"{p}_measured_performance_m_s2"],
        f"{slot}_L": [f"{p}_measured_performance_m"],
        f"{slot}_res": [f"{p}_result"],
        f"{slot}_na": [f"{p}_result"],
        f"{slot}_pc": [f"compliance_probability_{n}"],
        f"{slot}_pfa": [f"wrong_result_{n}"],
    })

WET = {"wet_u_f": ("no_load_front_brake_", 4), "wet_u_r": ("no_load_rear_brake_", 5),
       "wet_l_f": ("under_load_front_brake_", 6), "wet_l_r": ("under_load_rear_brake_", 7)}
for grp, (p, n) in WET.items():
    DIRECT.update({
        f"{grp}_km": [f"{p}odometer"],
        f"{grp}_vp": [f"{p}test_recommended_speed"],
        f"{grp}_gear": [f"{p}selected_gear"],
        f"{grp}_pc": [f"compliance_probability_{n}"],
        f"{grp}_pfa": [f"wrong_result_{n}"],
    })
    for cond in ("dry", "wet"):
        q = f"{p}{cond}_brake_"
        DIRECT.update({
            f"{grp}_{cond}_V": [f"{q}test_speed"],
            f"{grp}_{cond}_amfdd": [f"{q}measured_performance_m_s2"],
            f"{grp}_{cond}_L": [f"{q}measured_performance_m"],
            f"{grp}_{cond}_amax": [f"{q}maximum_of_negative_acceleration"],
            f"{grp}_{cond}_N": [f"{q}control_section_force"],
            f"{grp}_{cond}_temp": [f"{q}temperature"],
        })

FADE = {"fade_f": ("front_brake_", 8), "fade_r": ("rear_brake_", 9)}
for grp, (p, n) in FADE.items():
    DIRECT.update({
        f"{grp}_km": [f"{p}heat_loss_odometer"],
        f"{grp}_pc": [f"compliance_probability_{n}"],
        f"{grp}_pfa": [f"wrong_result_{n}"],
    })
    for st, q in (("init", "initial"), ("final", "final")):
        b = f"{p}{q}_base_test_"
        DIRECT.update({
            f"{grp}_{st}_V": [f"{b}test_speed"],
            f"{grp}_{st}_amfdd": [f"{b}measured_performance_m_s2"],
            f"{grp}_{st}_L": [f"{b}measured_performance_l"],
            f"{grp}_{st}_N": [f"{b}control_section_force"],
            f"{grp}_{st}_temp": [f"{b}temperature"],
            f"{grp}_{st}_note": [f"{b}considerations"],
        })

# نتیجه کلی هر ضلع = همه بخش‌های آن ضلع «تایید»
SUMMARY = {
    "clause_1_2_4_front_result": ["wet_u_f_res", "wet_l_f_res"],
    "clause_1_2_4_rear_result": ["wet_u_r_res", "wet_l_r_res"],
    "clause_1_4_a_front_result": ["fade_f_res"],
    "clause_1_4_a_rear_result": ["fade_r_res"],
}


def _water(v, rear):
    if v in (None, ""):
        return None
    if v == "بله":
        return "OK" if rear else "YES"     # در فرم پرتال، گزینه «بله» برای عقب با مقدار OK ثبت شده
    if v == "خیر":
        return "NO"
    return "N/A"


def _txt(v):
    if v is None or v == "":
        return None
    if isinstance(v, float):
        return f"{v:g}"
    return str(v)


def portal_values(fields):
    """fields: خروجی Builder (فهرست دیکشنری). خروجی: {نام فیلد پرتال: مقدار متنی} و فهرست کلیدهای بی‌نگاشت."""
    by_key = {f["key"]: f for f in fields}
    out, unmapped = {}, []
    for f in fields:
        k, v = f["key"], f["value"]
        if k in ("water_front", "water_rear"):
            val = _water(v, k == "water_rear")
            if val is not None:
                out["front_brake_has_water_in_the_bowl" if k == "water_front" else "rear_brake_has_water_in_the_bowl"] = val
            continue
        names = DIRECT.get(k)
        if not names:
            if v not in (None, ""):
                unmapped.append(k)
            continue
        if f.get("kind") == "verdict" or k.endswith("_na"):
            v = VERDICT.get(v, v)
        val = _txt(v)
        if val is None:
            continue
        for n in names:
            out[n] = val
    # گروه‌هایی که «کاربرد ندارد» زده شده‌اند
    for grp in list(WET) + list(FADE):
        if f"{grp}_na" in by_key:
            pass
    for name, keys in SUMMARY.items():
        vals = [by_key[k]["value"] for k in keys if k in by_key and by_key[k]["value"]]
        nas = [k for k in keys if k.replace("_res", "_na") in by_key]
        if vals and len(vals) + len(nas) == len(keys):
            out[name] = "OK" if all(x == "تایید" for x in vals) else "NOT OK"
        elif nas and len(nas) == len(keys):
            out[name] = "N/A"
    return out, unmapped
