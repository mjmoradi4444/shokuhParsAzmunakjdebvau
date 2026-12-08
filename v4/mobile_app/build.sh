#!/usr/bin/env bash
# ساخت APK اپ کنار پیست بدون Gradle. نیاز: JDK و Android SDK (build-tools 34، platform 34).
# ظاهر از همان style.css، فونت‌ها و common.js سامانه برداشته می‌شود تا دو برنامه همیشه یک‌شکل بمانند.
# کلید امضا بیرون از مخزن نگه داشته شود (KEYSTORE)؛ برای نصب نسخه‌های بعدی روی همان گوشی، همان کلید لازم است.
set -euo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"
SDK="${ANDROID_HOME:-/root/asdk/sdk}"; BT="$SDK/build-tools/35.0.0"; JAR="$SDK/platforms/android-34/android.jar"
KEYSTORE="${KEYSTORE:-$HOME/.brake-track.jks}"; KSPASS="${KSPASS:-braketrack}"
OUT="$HERE/build"; rm -rf "$OUT"; mkdir -p "$OUT/assets/www/fonts" "$OUT/classes" "$OUT/gen"
STATIC="$HERE/../brake_app/static"
cp "$HERE/www/"* "$OUT/assets/www/"
cp "$STATIC/common.js" "$OUT/assets/www/"
sed 's#/static/fonts/#fonts/#g' "$STATIC/style.css" > "$OUT/assets/www/style.css"
cp "$STATIC/fonts/"*.woff2 "$OUT/assets/www/fonts/"
"$BT/aapt2" compile --dir "$HERE/android/res" -o "$OUT/res.zip"
"$BT/aapt2" link -o "$OUT/base.apk" -I "$JAR" --manifest "$HERE/android/AndroidManifest.xml" \
   --java "$OUT/gen" -A "$OUT/assets" "$OUT/res.zip" --auto-add-overlay
javac --release 11 -nowarn -encoding UTF-8 -classpath "$JAR" -d "$OUT/classes" \
   $(find "$HERE/android/src" "$OUT/gen" -name '*.java') 2>&1 | grep -v "warning" || true
(cd "$OUT/classes" && jar cf ../classes.jar .)
"$BT/d8" --lib "$JAR" --min-api 24 --output "$OUT" "$OUT/classes.jar"
(cd "$OUT" && cp base.apk unsigned.apk && zip -qj unsigned.apk classes.dex)
"$BT/zipalign" -f -p 4 "$OUT/unsigned.apk" "$OUT/aligned.apk"
[ -f "$KEYSTORE" ] || keytool -genkeypair -keystore "$KEYSTORE" -storepass "$KSPASS" -keypass "$KSPASS" -alias brake \
   -keyalg RSA -keysize 2048 -validity 10000 -dname "CN=Shokouh Pars Azmoon Brake Track" >/dev/null 2>&1
"$BT/apksigner" sign --ks "$KEYSTORE" --ks-pass "pass:$KSPASS" --ks-key-alias brake --out "$OUT/BrakeTrack.apk" "$OUT/aligned.apk"
"$BT/apksigner" verify "$OUT/BrakeTrack.apk" && ls -la "$OUT/BrakeTrack.apk"
