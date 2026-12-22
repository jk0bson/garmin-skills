# Input on touch and button watches

Verified in the simulator on vívoactive 5, FR165, fēnix 7 Pro and Venu 4.

## The bug

`WatchUi.BehaviorDelegate` maps a screen tap to `onSelect()`, which is also START. When `onSelect()` returns `true`, as any handler that acts on START does, `onTap()` is never reached, even when overridden. On watches without UP/DOWN buttons (vívoactive 5/6, Venu 4) every tap or drop of water on the screen started or paused the session.

Returning `false` from `onSelect()` lets the event through: a tap then reaches `onTap()` and START reaches `onKey()` (verified in the simulator on FR165 for the tap, vívoactive 5 for both, SDK 9.2). But `onSelect()` itself cannot tell a tap from START, so it must do nothing; an `InputDelegate` avoids the trap.

## The fix

```monkeyc
class MyDelegate extends WatchUi.InputDelegate {
    function initialize() { InputDelegate.initialize(); }   // without it, monkeyc -w warns
    function onKey(evt as WatchUi.KeyEvent) as Boolean {
        switch (evt.getKey()) {
            case WatchUi.KEY_ENTER: return start();     // START button
            case WatchUi.KEY_ESC:   return back();      // BACK button
            case WatchUi.KEY_UP:    return up();
            case WatchUi.KEY_DOWN:  return down();
            case WatchUi.KEY_MENU:  return menu();      // long press UP
        }
        return false;
    }
    function onTap(evt as WatchUi.ClickEvent) as Boolean {
        var xy = evt.getCoordinates();                  // decide by zone, never "any tap = START"
        return tapZone(xy[0], xy[1]);
    }
    function onSwipe(evt as WatchUi.SwipeEvent) as Boolean { return true; }   // swallow unless used
    function onHold(evt as WatchUi.ClickEvent) as Boolean { return true; }
    function onFlick(evt as WatchUi.FlickEvent) as Boolean { return true; }
    function onDrag(evt as WatchUi.DragEvent) as Boolean { return true; }
}
```

## Rules

- During a session, only physical buttons may start, pause or score. A tap may adjust a setting before the start.
- On button-less watches, give every action a tap zone (top, bottom, very bottom) and say so in the store description.
- Test a tap in the simulator with real mouse events (`CGEventPost`); System Events `click at` does not reach the watch screen.

## Watch face touch

In a watch face, `WatchFaceDelegate.onPress(evt)` is called on a touch **and hold**, not on a tap (SDK docs). Find the complication under `evt.getCoordinates()` and open Garmin's own widget with `Complications.exitTo(id)` inside a `try` (the SDK's Complications guide does the same; not run here).

## Vibration and sound

Not every watch vibrates or beeps: test `Attention has :vibrate` and `Attention has :playTone` before calling them: 27 of the 173 device files have no `vibrate` (Edge, mostly) and 25 no `playTone` (Venu Sq, Venu 2). The SDK docs do not list watch faces among the app types that can use `Attention`.
- Swipes: `onSwipe(evt)` with `evt.getDirection() == WatchUi.SWIPE_LEFT` (next page) or `SWIPE_RIGHT` (previous). Verified on FR165 in the simulator; `onFlick` takes the same call and compiles, but the simulator never fired it, so it is unverified.
- On touch watches, draw one button per action and test only its circle; a reset or delete button shows only while the timer is paused (`timer timer timer!`), so a wet finger cannot wipe a running timer.
