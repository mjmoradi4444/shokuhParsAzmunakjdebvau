"""راستی‌آزمایی فرمول‌ها با اعداد گزارش رسمی 0015793 (Test report.pdf). اجرا: python -m brake_app.tests.test_standard"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from brake_app import standard as S

CASES = []


def check(name, got, expected, tol):
    ok = got is not None and abs(got - expected) <= tol
    CASES.append((ok, name, got, expected))


# Lc = L (Vp/V)²
check("Lc جلو نوع ۰", S.corrected_distance(25.14, 60.12, 60), 25.04, 0.006)
check("Lc خشک بدون بار جلو", S.corrected_distance(53.15, 59.2, 60), 54.60, 0.006)
check("Lc خیس بدون بار جلو", S.corrected_distance(58.36, 60.17, 60), 58.03, 0.006)
check("Lc خشک بدون بار عقب", S.corrected_distance(59.14, 60.28, 60), 58.59, 0.006)
check("Lc خیس تحت بار عقب", S.corrected_distance(68.15, 60.32, 60), 67.43, 0.006)
check("Lc پایه نهایی جلو", S.corrected_distance(33.25, 60.28, 60), 32.94, 0.006)
# حداقل شتاب ترمز خیس = 0.6 × amfdd خشک (گرد به دو رقم)
for dry, exp in ((2.56, 1.54), (2.51, 1.51), (2.48, 1.49), (2.47, 1.48), (2.54, 1.52), (2.5, 1.5)):
    check(f"حداقل شتاب خیس از {dry}", round(S.wet_min_decel(dry), 2), exp, 0.001)
# نسبت‌ها (گرد به عدد صحیح)
for num, den, exp in ((58.03, 54.6, 106), (66.78, 58.59, 114), (68.87, 63.54, 108), (67.43, 61.98, 109),
                      (3.95, 3.97, 99), (3.88, 3.92, 99), (3.78, 3.82, 99), (3.82, 3.85, 99)):
    check(f"نسبت {num}/{den}", round(S.ratio_pct(num, den)), exp, 0)
# حداکثر مسافت آزمون اتلاف حرارت
check("حداکثر مسافت اتلاف جلو", S.fade_max_distance(25.04, 60.12), 37.79, 0.006)
check("حداکثر مسافت اتلاف عقب", S.fade_max_distance(30.83, 60.36), 47.44, 0.006)
check("حداکثر مسافت اتلاف جلو (گزارش ۲)", S.fade_max_distance(28.01, 60.14), 42.75, 0.006)
# حدود جدول الف
check("S_max جلو", S.max_stop_distance(60, 115), 37.30, 0.006)
check("S_max عقب", S.max_stop_distance(60, 75), 54.0, 0.006)
check("S_max همزمان (k=150.3 پرتال)", S.max_stop_distance(60, 150.3), 29.95, 0.006)

if __name__ == "__main__":
    bad = 0
    for ok, name, got, exp in CASES:
        print(("✔" if ok else "✘"), name, "→", None if got is None else round(got, 3), "| گزارش:", exp)
        bad += not ok
    print(f"\n{len(CASES) - bad} از {len(CASES)} مورد منطبق")
    sys.exit(1 if bad else 0)
