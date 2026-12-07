"""
آزمون دود (smoke test) روی همه فایل‌های واقعی پوشه TESTs:
هر فایل RUN خوانده می‌شود، توقف‌ها کشف می‌شوند و خلاصه چاپ می‌شود.
اجرا:  py -3 -m brake_app.tests.test_run_files
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from brake_app import store
from brake_app.slots import BRAKE_FA


def main():
    s = store.load_settings()
    bad = 0
    for bike in store.list_bikes():
        files = store.analyse_bike(bike["name"], s)
        print("=" * 70)
        print(bike["name"])
        for name, f in files.items():
            if f["error"]:
                bad += 1
                print(f"  ✘ {name}: {f['error']}")
                continue
            ok = sum(1 for x in f["stops"] if x["valid"])
            print(f"  ✔ {name:<34} {f['tags']['label']:<40} توقف معتبر {ok}/{len(f['stops'])}")
            for x in f["stops"]:
                print(f"      #{x['id']:<3} {BRAKE_FA[x['brake']]:<7} V={x['V']:6.2f}  L={x['L']:6.2f}  "
                      f"Lc={x['Lc'] or 0:6.2f}  amfdd={x['amfdd'] or 0:5.2f}  {'OK' if x['valid'] else 'X'}")
    print("\nخطای خواندن:", bad)
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
