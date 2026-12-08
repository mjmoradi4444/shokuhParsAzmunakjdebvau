"""
فرمول‌ها و حدود استاندارد ملی ISIRI 13263 (معادل 93/14/EEC) — دقیقاً همان‌هایی که در
فرم پرتال parsazmoon.com و گزارش رسمی LMS-F70802-02-00 به کار رفته‌اند.

راستی‌آزمایی: tests/test_standard.py هر فرمول را با اعداد گزارش واقعی شماره پیگیری 0015793
(Test report.pdf) مقایسه می‌کند.
"""
import math

# جدول‌های الف-۱ تا الف-۳ : (حداقل شتاب منفی m/s² ، ضریب k در S ≤ 0.1·V + V²/k)
CATEGORIES = {
    "motorcycle_2w": {
        "label": "موتورسیکلت دوچرخ (L3e)",
        "front": (4.4, 115), "rear": (2.9, 75), "combined": (5.1, 132),
        # یادآوری ۲: موتورسیکلت بارگذاری‌شده با هر دو ترمز → 5.8 m/s² و S ≤ 0.1V + V²/150.3
        # (همان مقادیری که آزمایشگاه در گزارش و پرتال استفاده می‌کند: 5.8 و 29.95 m)
        "combined_loaded_alt": (5.8, 150.3),
    },
    "moped_2w": {
        "label": "موتور گازی دوچرخ",
        "front": (3.4, 90), "rear": (2.7, 70), "combined": (4.4, 115),
    },
    "moped_3w": {
        "label": "موتور گازی سه‌چرخ",
        "front": (2.7, 70), "rear": (2.7, 70), "combined": (4.4, 115),
    },
    "sidecar": {
        "label": "موتورسیکلت با سایدکار",
        "front": (3.6, 95), "rear": (3.6, 95), "combined": (5.4, 140),
    },
    "motorcycle_3w": {
        "label": "موتورسیکلت سه‌چرخ",
        "front": (None, None), "rear": (None, None), "combined": (5.0, 130),
    },
}

# عدم قطعیت‌های اعلام‌شده آزمایشگاه (گزارش LMS-F70802-02-00)
# حداکثر نیروی مجاز قسمت کنترل (N): اهرم دستی ۲۰۰ ، پدال پایی ۳۵۰
CONTROL_FORCE_MAX = {"hand": 200.0, "foot": 350.0}

# عدم قطعیت شتاب منفی هر سال با کالیبراسیون دستگاه عوض می‌شود (۱۴۰۵: 0.0186 ؛ سال قبل 0.0471) — از تنظیمات مدیر
UNCERTAINTY = {"decel": 0.0186, "distance": 0.036, "speed": 0.411}


# دمای اولیه ترمز: استاندارد ۱۳۲۶۳:۱۴۰۳ بند پ-۳-۲ (الف) → کمینه ۵۵ و بیشینه ۱۰۰ °C
T0_MIN_TEMP, T0_MAX_TEMP = 55.0, 100.0


MOPED_CATEGORIES = ("moped_2w", "moped_3w")      # L1 ، L2


def test_speed(vmax, vp_cap=60.0, category=None):
    """سرعت آزمون Vp — استاندارد ملی ۱۳۲۶۳:۱۴۰۳ (= UNECE R78) پیوست پ بند پ-۳-۲ (ب):
      L1 ، L2 ، L6 (موتور گازی)   → کمترِ «40 km/h» و «0.9 × Vmax»
      L3 ، L4 ، L5               → کمترِ «60 km/h» و «0.9 × Vmax»
    اگر دسته موتور هنوز ثبت نشده: حداکثر سرعت کمتر از ۴۵ km/h یعنی موتور گازی."""
    if vmax is None:
        return None
    v = float(vmax)
    moped = category in MOPED_CATEGORIES if category else v < 45
    cap = 40.0 if moped else float(vp_cap)
    vp = round(min(0.9 * v, cap), 1)
    return int(vp) if float(vp).is_integer() else vp


def r2(x):
    return None if x is None else round(x + 0.0, 2)


def corrected_distance(L, V, Vp):
    """Lc = L × (Vp / V)²"""
    if L is None or not V:
        return None
    return L * (Vp / V) ** 2


def max_stop_distance(Vp, k):
    """S_max = 0.1·Vp + Vp² / k"""
    if not k:
        return None
    return 0.1 * Vp + Vp * Vp / k


def limits(category, brake, Vp, combined_mode="loaded_alt"):
    """(حداقل amfdd ، حداکثر مسافت) برای یک ترمز.
    combined_mode='loaded_alt' (پیش‌فرض آزمایشگاه) → 5.8 و k=150.3 طبق یادآوری ۲ ؛ 'table' → جدول الف-۳"""
    cat = CATEGORIES[category]
    a_min, k = cat[brake]
    if brake == "combined" and combined_mode == "loaded_alt" and cat.get("combined_loaded_alt"):
        a_min, k = cat["combined_loaded_alt"]
    return a_min, max_stop_distance(Vp, k)


def wet_min_decel(amfdd_dry):
    """حداقل شتاب منفی توصیه‌شده برای ترمز خیس = ۰٫۶ × amfdd ترمز خشک"""
    return None if amfdd_dry is None else 0.6 * amfdd_dry


def ratio_pct(num, den):
    """نسبت درصدی (Lwet/Ldry یا αmax(wet)/αmax(dry)) — گرد به عدد صحیح مانند گزارش."""
    if num is None or not den:
        return None
    return num / den * 100.0


def fade_max_distance(Lc_initial, V_initial):
    """کارایی پسماند: S2 ≤ 1.67·S1 − 0.67·a·V  با a = 0.1  (S1 = Lc آزمون پایه اولیه)"""
    if Lc_initial is None or V_initial is None:
        return None
    return 1.67 * Lc_initial - 0.67 * 0.1 * V_initial


def verdict(ok):
    if ok is None:
        return None
    return "تایید" if ok else "مردود"


def _phi(z):
    return 0.5 * (1.0 + math.erf(z / math.sqrt(2.0)))


def probability_of_compliance(value, limit, u, kind):
    """
    احتمال انطباق طبق JCGM 106 (قاعده تصمیم ISO/IEC 17025 بند ۷.۸.۶) با توزیع نرمال:
      kind='min' → P(مقدار واقعی ≥ حد) ، kind='max' → P(مقدار واقعی ≤ حد)
    ⚠ فرمول دقیق مورد استفاده آزمایشگاه باید توسط مدیر کیفیت تأیید شود.
    """
    if value is None or limit is None or not u:
        return None
    z = (value - limit) / u if kind == "min" else (limit - value) / u
    return _phi(z)
