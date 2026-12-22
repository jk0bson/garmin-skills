# From nothing to a running app

Verified on macOS with SDK 9.2 and Java 27, unless a line says otherwise.

## What must be installed

Run this first. It installs nothing and says what is missing.

```sh
case "$(uname)" in Darwin) CIQ="$HOME/Library/Application Support/Garmin/ConnectIQ";; *) CIQ="$HOME/.Garmin/ConnectIQ";; esac
java -version 2>&1 | head -1                                # Garmin asks for Java 11 or later
SDK="$(cat "$CIQ/current-sdk.cfg" 2>/dev/null)"; [ -x "$SDK/bin/monkeyc" ] && "$SDK/bin/monkeyc" --version || echo "MISSING: SDK"
ls "$CIQ/Devices" 2>/dev/null | wc -l                       # 0 = no watch downloaded, nothing can be built
find . .. -maxdepth 2 -name 'developer_key*' 2>/dev/null    # the signing key, if the project already has one
```

| Missing | How to get it |
|---|---|
| Java | any JDK 11 or later (Temurin works) |
| SDK and watches | Garmin's SDK Manager, from developer.garmin.com/connect-iq/sdk: log in, download an SDK, make it the active one, then download watches in the Devices tab. **The user does this step**: it needs their Garmin login and accepting a license. |
| Signing key | the two commands below, only if no key exists |

```sh
openssl genrsa -out developer_key.pem 4096
openssl pkcs8 -topk8 -inform PEM -outform DER -in developer_key.pem -out developer_key.der -nocrypt   # pass this one to -y
```

**Never replace an existing key, and never commit it.** A store app can only be updated with the key that signed it: lose it and the app is stuck for good (SDK docs). Look for one and ask the user before making a new one.

## The smallest project that runs

Use it to start an app, or as a probe: when the docs and a rule disagree, build ten lines that print the answer. Two rules of these skills turned out wrong or too absolute that way.

```sh
# sh new_probe.sh DIR DEVICE KEY
set -e; DIR="$1"; DEVICE="$2"; KEY="$(cd "$(dirname "$3")" && pwd)/$(basename "$3")"
case "$(uname)" in Darwin) CIQ="$HOME/Library/Application Support/Garmin/ConnectIQ";; *) CIQ="$HOME/.Garmin/ConnectIQ";; esac
SDK="$(cat "$CIQ/current-sdk.cfg")"
mkdir "$DIR"; cd "$DIR"; mkdir source resources             # stops if DIR exists
cp "$SDK/bin/templates/watch-app/simple/resources/drawables/launcher_icon.svg" resources/
echo 'project.manifest = manifest.xml' > monkey.jungle
cat > manifest.xml <<X
<?xml version="1.0"?>
<iq:manifest version="3" xmlns:iq="http://www.garmin.com/xml/connectiq">
  <iq:application id="$(uuidgen | tr -d - | tr A-F a-f)" type="watch-app" name="@Strings.AppName" entry="ProbeApp"
      launcherIcon="@Drawables.LauncherIcon" minApiLevel="3.2.0" version="1.0.0">
    <iq:products><iq:product id="$DEVICE"/></iq:products>
    <iq:permissions/>
    <iq:languages><iq:language>eng</iq:language></iq:languages>
    <iq:barrels/>
  </iq:application>
</iq:manifest>
X
cat > resources/resources.xml <<X
<resources>
  <strings><string id="AppName">Probe</string></strings>
  <drawables><bitmap id="LauncherIcon" filename="launcher_icon.svg"/></drawables>
</resources>
X
cat > source/Probe.mc <<X
import Toybox.Application;
import Toybox.Graphics;
import Toybox.Lang;
import Toybox.System;
import Toybox.WatchUi;

class ProbeApp extends Application.AppBase {
    function initialize() { AppBase.initialize(); }
    function getInitialView() as [Views] or [Views, InputDelegates] { return [new ProbeView()]; }
}

class ProbeView extends WatchUi.View {
    function initialize() { View.initialize(); }
    function onUpdate(dc as Dc) as Void {
        dc.setColor(Graphics.COLOR_WHITE, Graphics.COLOR_BLACK);
        dc.clear();
        dc.drawText(dc.getWidth() / 2, dc.getHeight() / 2, Graphics.FONT_MEDIUM, "Probe",
            Graphics.TEXT_JUSTIFY_CENTER | Graphics.TEXT_JUSTIFY_VCENTER);
        System.println("READY " + dc.getWidth() + "px");     // goes to monkeydo's output
    }
}
X
"$SDK/bin/monkeyc" -f monkey.jungle -o probe.prg -y "$KEY" -d "$DEVICE" -w
```

The manifest `type` is `watch-app`, `watchface`, `datafield` or `widget`. Run it and read what it prints with `garmin-simulator` ([driving.md](../garmin-simulator/driving.md)).

Garmin's own starting points are in the SDK: `bin/templates/` (one per app type, with `${...}` names to fill in) and `samples/`. A sample refuses to build for a watch missing from its manifest ("Target device id is not enabled"): add the `<iq:product>` line in a copy.

## Where to look before guessing

Everything is on disk, matching the SDK in use; memory and forum posts are often about an older one.

| Question | File |
|---|---|
| What a function does, since which API level, on which watches | `$SDK/doc/Toybox/<Module>/<Class>.html`, e.g. `WatchUi/BehaviorDelegate.html` |
| Garmin's guides (glances, background, trials, ERA...) | `$SDK/doc/docs/Core_Topics/*.html` |
| Which app type may use which permission | `$SDK/bin/projectInfo.xml`, the `permissionMap` blocks |
| A watch's memory limits, screen size and shape, icon size | `$CIQ/Devices/<id>/compiler.json` |
| A watch's buttons and where its screen sits in the simulator | `$CIQ/Devices/<id>/simulator.json` |
| Whether a watch has a given symbol | `$CIQ/Devices/<id>/<id>.api.debug.xml` |
