#!/usr/bin/env bash
# Usage, from the repo root: BT=<sdk>/build-tools/35.x JAR=<sdk>/platforms/android-35/android.jar KS=<keystore> KSPASS=<password> android/build.sh
set -euo pipefail
python3 android/export_data.py
O=$(mktemp -d)
"$BT/aapt2" compile --dir android/res -o "$O/res.zip"
"$BT/aapt2" link -I "$JAR" --manifest android/AndroidManifest.xml -A android/assets -o "$O/a.apk" "$O/res.zip" --java "$O/gen"
javac -source 11 -target 11 -cp "$JAR" -d "$O/cls" $(find android/src "$O/gen" -name '*.java')
"$BT/d8" --release --min-api 26 --lib "$JAR" --output "$O" $(find "$O/cls" -name '*.class')
(cd "$O" && zip -q a.apk classes.dex)
"$BT/zipalign" -f 4 "$O/a.apk" "$O/b.apk"
"$BT/apksigner" sign --ks "$KS" --ks-pass "pass:$KSPASS" --out android/night-owl.apk "$O/b.apk"
