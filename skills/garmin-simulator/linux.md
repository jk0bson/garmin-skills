# Driving the simulator on Linux, headless

Verified on Pop!_OS 24.04 with SDK 9.3.1 (December 2026). The helpers below ran exactly as written on fr165, fr255 and fr255s, and the screen
offset and launch wait were also checked on venusq2, instinct2 and edge1050. The simulator
runs inside a virtual X server (Xvfb). ImageMagick `import` reads its pixels and `xdotool` sends clicks and keys. Nothing
appears on your desktop and your mouse is never touched. Without a window manager, `xdotool windowactivate` fails, but
`xdotool key --window` and mouse events still work.

```sh
sudo apt-get install -y xvfb xdotool imagemagick x11-utils jq
```

## Helpers

Paste these into the shell. Every recipe below uses them.

```sh
export DISPLAY=:99
SDK="$(cat ~/.Garmin/ConnectIQ/current-sdk.cfg)"; DEV=~/.Garmin/ConnectIQ/Devices
pgrep -x Xvfb >/dev/null || { Xvfb :99 -screen 0 1600x1200x24 -nolisten tcp >/dev/null 2>&1 & sleep 1; }
pgrep -x simulator >/dev/null || { "$SDK/bin/simulator" >/tmp/sim.log 2>&1 & }
until W=$(xdotool search --name '^CIQ Simulator' | head -1); [ -n "$W" ]; do sleep 0.5; done

# The device picture sits at the window's left edge, 28 px down (under the menu bar).
# simulator.json gives the screen and every button as rectangles inside that picture.
sim_screen() { jq -r '.display.location | "\(.x) \(.y + 28) \(.width) \(.height)"' "$DEV/$1/simulator.json"; }
sim_shot() {   # sim_shot fr165 shot.png  -> the watch screen only, at native resolution
  read -r X Y WD HT < <(sim_screen "$1"); import -window "$W" -crop "${WD}x${HT}+${X}+${Y}" +repage "$2"; }
sim_press() {  # sim_press fr165 enter [seconds]  -> click the button drawn on the watch (ids: jq '.keys[].id')
  read -r BX BY < <(jq -r --arg k "$2" '.keys[] | select(.id == $k).location
      | "\(.x + (.width / 2 | floor)) \(.y + 28 + (.height / 2 | floor))"' "$DEV/$1/simulator.json")
  xdotool mousemove --window "$W" "$BX" "$BY" mousedown 1 sleep "${3:-0.1}" mouseup 1; }
sim_tap() {    # sim_tap fr165 X Y  -> X,Y in screen pixels
  read -r X Y _ _ < <(sim_screen "$1")
  xdotool mousemove --window "$W" $((X + $2)) $((Y + $3)) mousedown 1 sleep 0.08 mouseup 1; }
sim_swipe() {  # sim_swipe fr165 up|down|left|right  -> 10 drag steps, 20 ms apart
  read -r X Y WD HT < <(sim_screen "$1"); cx=$((X + WD / 2)); cy=$((Y + HT / 2)); d=$((WD * 3 / 10))
  case $2 in up) dx=0 dy=-$d;; down) dx=0 dy=$d;; left) dx=-$d dy=0;; right) dx=$d dy=0;; esac
  xdotool mousemove --window "$W" $((cx - dx / 2)) $((cy - dy / 2)) mousedown 1
  for i in 1 2 3 4 5 6 7 8 9 10; do
    xdotool mousemove --window "$W" $((cx - dx / 2 + dx * i / 10)) $((cy - dy / 2 + dy * i / 10)); sleep 0.02; done
  xdotool mouseup 1; }
sim_run() {    # sim_run app.prg fr165  -> launch, return once the app is drawn
  name=$(jq -r .displayName "$DEV/$2/compiler.json"); rm -f /tmp/sim_idle.png
  xdotool key --window "$W" ctrl+a; sleep 1; pkill -f MonkeyDoDeux   # File > Kill App, old monkeydo
  xdotool getwindowname "$W" | grep -qF "$name" && sim_shot "$2" /tmp/sim_idle.png
  "$SDK/bin/monkeydo" "$1" "$2" > run.log 2>&1 &
  until xdotool getwindowname "$W" | grep -qF "$name"; do sleep 0.5; done
  [ -f /tmp/sim_idle.png ] || { sleep 12; return; }                  # device switch: no idle picture
  for i in $(seq 60); do sleep 0.5; sim_shot "$2" /tmp/sim_now.png
    n=$(compare -metric AE -fuzz 10% /tmp/sim_idle.png /tmp/sim_now.png null: 2>&1 | cut -d' ' -f1)
    [ "${n%.*}" -gt 500 ] 2>/dev/null && { sleep 0.5; return; }; done; echo "app not drawn after 30 s" >&2; }
```

## What the helpers work around

- `monkeydo` returns long before the app is up. The app appeared about 8–9 s later on the same device (fr165, fr255,
  instinct2), and **taps and keys sent before that were silently lost**. That is why `sim_run` waits for the screen to leave the
  idle picture. The idle picture is the blue triangle, or a GARMIN logo on instinct2. After a device switch, or on the first launch in a fresh simulator, there is no idle picture to compare with, so `sim_run` waits for the title and then a fixed 12 s. That
  came to about 21 s in all.
- Three relaunches in a row, each started before the previous app was drawn, left the idle triangle on screen for more than
  15 s. Killing the app and the old `monkeydo` first, as `sim_run` does, avoided it.
- The 28 px offset held on every device tried. When the device picture is narrower than the menu bar, the window keeps a minimum width (435 px)
  and the picture stays at the left edge (x 0 or 1).

## Buttons, touch and logs

```sh
sim_run bin/app.prg fr165
sim_press fr165 enter
sim_press fr255 up 1.6                            # hold UP 1.6 s: onKey(KEY_MENU) on fr255
sim_tap fr165 130 130; sim_swipe fr165 up
sim_shot fr165 shot.png                           # then look at it
cat run.log                                       # System.println output and crash traces
xdotool key --window "$W" Return                  # keys: Return = KEY_ENTER (4), Up (13), Down (8), Escape = KEY_ESC (5)
```

One `Return` in a scripted run never arrived, while the same key a few seconds later did. Check the log or the screen after each
key, as on macOS.

On fr165, a `BehaviorDelegate` app got the tap as `onSelect`, and `onTap` never fired. An `InputDelegate` got
`onTap`, `onSwipe` (`SWIPE_UP`) and `onKey` (`KEY_ENTER`). This matches the rule in `garmin-app/input.md`.

## Menus

Click the menu-bar label, then use the keyboard: `Down` N times selects item N, `Right` opens its submenu (with the first
item already selected), and `Return` chooses. Under Xvfb's default font, the labels sit at x = 19 (File), 73 (Settings),
148 (Simulation) and 231 (Data Fields), at y = 13. Check with a full-window `import -window "$W" menu.png` if they look different.

```sh
menu() { xdotool mousemove --window "$W" "$1" 13 click 1; sleep 0.6; shift
         for k in "$@"; do xdotool key "$k"; sleep 0.25; done; }
menu 231 Down Right Down Down Return     # Data Fields > Layout > 3rd entry (a data field must be running)
```

Shortcuts: `Ctrl+A` kills the app, `Ctrl+M` shows memory, `Ctrl+N` the screen heat map, `Ctrl+R` the profiler.

## Activity Data and FIT playback

Simulation > Activity Data opens an undecorated 443×390 window over the middle of the simulator, so it covers the watch. Escape does not
close it. Move it out of the way and click its controls by their offset from its corner:

```sh
menu 148 Down Down Return; sleep 1                 # Simulation > Activity Data
A=$(xwininfo -root -tree | awk '/has no name/ && /443x390/ {print $1; exit}')
xdotool windowmove "$A" 620 40                     # park it right of the simulator
click_a() { xdotool mousemove $((620 + $1)) $((40 + $2)) click 1; sleep 0.6; }
click_a 351 28; xdotool key Down Return            # Data Source -> FIT/GPX Playable File
click_a 301 79; sleep 1.5; xdotool key ctrl+l; xdotool type "$PWD/run.fit"; xdotool key Return; sleep 1.5
click_a 59 185; click_a 29 331                     # Start (timer), then play
import -window root all.png                        # whole screen: simulator + dialog
```

With `scripts/demo_run.py run.fit 600`, the timer counted and a heart-rate field showed 96 within seconds of play.
The other controls are Pause (154,185), Save (256,185), Discard (371,185) and Lap (154,228).

## Unit tests

```sh
"$SDK/bin/monkeyc" -f monkey.jungle -d fr165 -o bin/test.prg -y developer_key.der -t
"$SDK/bin/monkeydo" bin/test.prg fr165 -t         # PASS/FAIL per test, then "PASSED (passed=3, failed=0, errors=0)"
```

Grep the output for `FAILED` or `ERROR` rather than trusting the exit code (not checked here).

## Installing the SDK without the GUI

The SDK Manager is a GUI app. [connect-iq-sdk-manager](https://github.com/lindell/connect-iq-sdk-manager-cli) does the
same from a terminal: `agreement view` / `agreement accept --agreement-hash=<hash>`, `login` (`GARMIN_USERNAME`,
`GARMIN_PASSWORD`), `sdk set 9.3.1`, `device download -F -d fr165,fr255` (`-F` adds the fonts the simulator needs). It writes the same
`~/.Garmin/ConnectIQ/` layout. Run `mkdir -p ~/.Garmin/ConnectIQ/Sdks` first.
