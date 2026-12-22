# Driving the simulator on macOS

```sh
SDK="$(cat "$HOME/Library/Application Support/Garmin/ConnectIQ/current-sdk.cfg")bin"   # active SDK, path ends with /
open "$SDK/ConnectIQ.app"; sleep 8
"$SDK/monkeydo" app.prg fr165 > run.log 2>&1 &      # wait ~14 s; the window title shows the device
```

The process is called `simulator` for System Events. The same `current-sdk.cfg` lives in `%APPDATA%\Garmin\ConnectIQ\` on Windows (not verified here) and `~/.Garmin/ConnectIQ/` on Linux ([linux.md](linux.md)).

## Run and read, without taking the screen

`System.println` is the most reliable way to know what happened: it lands in `run.log`. Wait for a line your app prints, not for a fixed time.

```sh
pgrep -x simulator >/dev/null || { open -g "$SDK/ConnectIQ.app"; sleep 5; }      # -g: stays behind the user's windows
"$SDK/monkeydo" app.prg fr165 > run.log 2>&1 &
for i in $(seq 40); do grep -q READY run.log && break; sleep 1; done; cat run.log   # READY: printed by the app in onUpdate
```

- `osascript is not allowed assistive access (-1719)`: the program running the shell lacks the Accessibility permission in System Settings, so no menu, key or click below will work. Only the user can grant it; ask, do not look for a way around.
- With a computer-use tool that clicks inside one window in the background, ask for access to `com.garmin.connectiq.simulator`, take a screenshot, click the watch screen or a button, then read `run.log`. Taps and START arrived that way with no Accessibility permission for the shell (verified on FR165 and vívoactive 5).
- Close the simulator at the end if you started it.

## Menus

```sh
osascript -e 'tell application "System Events" to tell process "simulator"' \
  -e 'set frontmost to true' \
  -e 'click menu item "1 Field" of menu 1 of menu item "Layout" of menu 1 of menu bar item "Data Fields" of menu bar 1' \
  -e 'end tell'
```

- Data Fields > Layout (1 Field, 2 Fields, 3 Fields A, 3 Fields B, 4 Fields) and Background Color (White, Black) only exist while a data field runs.
- Settings > Language works only once an app runs: launch, change the language, relaunch. For English captures, compile a copy without the other languages instead.
- Settings > Set User Profile opens an editor; its table cells (heart-rate zones) need real mouse double-clicks, see below.
- File > Save Screen Capture saves the exact screen. Type the name without extension; `Cmd+Shift+G` to change folder. If the file exists, a "Replace?" box blocks everything.

## Buttons

`key code 36` START, `53` BACK, `126` UP, `125` DOWN, 1–2 s apart. Never send Escape twice: the second one is BACK and can quit the app.

## Real mouse events

System Events `click at` does not reach the watch screen or table cells. Post real events:

```js
// osascript -l JavaScript click.js X Y [count]
ObjC.import('CoreGraphics');
function run(a){ var p=$.CGPointMake(+a[0],+a[1]), c=a.length>2?+a[2]:1;
  for (var n=1;n<=c;n++){ ['LeftMouseDown','LeftMouseUp'].forEach(function(t){
    var e=$.CGEventCreateMouseEvent(null,$['kCGEvent'+t],p,$.kCGMouseButtonLeft);
    $.CGEventSetIntegerValueField(e,$.kCGMouseEventClickState,n); $.CGEventPost($.kCGHIDEventTap,e); }); delay(0.05); } }
```

Coordinates are in screen points (Retina pixels ÷ 2). Popup buttons that refuse a System Events click open with one real click.

## Swipe and long press

- A swipe is `LeftMouseDown`, ten `LeftMouseDragged` steps 20 ms apart, then `LeftMouseUp`: it reaches `onSwipe` with the right direction (verified on FR165, `timer timer timer!`). A lone event sometimes gets lost; check the screen.
- A long press on UP is a real mouse press held 1.6 s on the UP button drawn on the watch picture: it arrives as `KEY_MENU` (verified on FR165). No menu item does it.

## Screenshots

```sh
b=$(osascript -e 'tell application "System Events" to tell process "simulator" to get {position, size} of (first window whose name starts with "CIQ Simulator")' | tr -d ' ')
screencapture -x -R$b shot.png
```

Move the window to a fixed position first so every capture has the same crop.

## macOS details

- No `timeout` command.
- Unit tests: `monkeydo test.prg fr165 -t` prints PASS/FAIL per test.

## Windows and Linux

**Linux:** verified headless (Xvfb + xdotool + ImageMagick), with launch, buttons, touch, menus, Activity Data, FIT playback and unit tests. See [linux.md](linux.md).

**Windows:** not verified here. From the SDK docs and Connect IQ's own file layout:

| | Windows | Linux |
|---|---|---|
| Active SDK path | `%APPDATA%\Garmin\ConnectIQ\current-sdk.cfg` | `~/.Garmin/ConnectIQ/current-sdk.cfg` (verified) |
| Simulator | `bin\simulator.exe` | `bin/simulator` (verified) |
| Run an app | `monkeydo.bat app.prg fr165` | `monkeydo app.prg fr165` (verified) |

The menu and mouse driving above uses System Events and `CGEventPost`, so it works on macOS only. On Windows, click the simulator by hand or with a tool of that system.

## More simulator details (seen on macOS)

- Quitting with `pkill` loses recent `Application.Storage` writes (a running stopwatch came back at 0:00); to test persistence quit the app with BACK, then relaunch. Storage looked separate per device here (FR165, FR255S and fēnix 9 Pro each had their own timers), not shared as an older note said.
- To fake a phone setting change, patch the float in `$TMPDIR/com.garmin.connectiq/GARMIN/APPS/SETTINGS/<APP>.SET` (values are big-endian float32, after a key table), then relaunch the app. Settings > Trigger App Settings did not reload the edited file, so it only proves nothing changed.
- Venu 3 and vívoactive 5 expose only `enter`, `menu`, `esc` (no UP/DOWN): swipes and taps are the whole navigation there.
