# Memory and API limits

Each device's `compiler.json` (in the SDK's `Devices` folder) gives its limits under `appTypes[].memoryLimit`. Read it for the devices you ship to; the table only gives examples from SDK 9.2, in KB.

| Type | Recent watches | Exceptions |
|---|---|---|
| Watch face | 128 | 48–96 on old watches |
| Data field | 256 (e.g. FR165/265/965, vívoactive 5, Venu 3) | 128 on e.g. fēnix 8, fēnix 9 Pro, Enduro 3, FR970, Instinct 3 AMOLED; 16 or 32 on old watches |
| App | 768 | 512 on FR255 and FR255S |
| Background task | 64 | 32 on 74 of the 173 device files (Edge, Instinct 2 and 3 Solar, fēnix 6 and older) |
| Glance | 64 | 32 on 30 of them (e.g. FR945, FR245 Music) |

## Background and network

- Background events at most every 5 minutes, 30 seconds each; a watch face only while it is active.
- Internet through `Communications.makeWebRequest`, over the phone's Bluetooth or Wi-Fi (SDK docs; Wi-Fi not verified here). A data field can call it directly with the `Communications` permission: a request from `compute` came back 200 with its data (verified in the simulator on FR165, SDK 9.2; not on a watch). A watch face must do it in a background task: its build fails without the `Background` permission, and touching the module from `onUpdate`, even with `Toybox has :Communications`, crashes the face with "Module 'Toybox.Communications' not available to 'Watch Face'", which `try` does not catch (simulator, FR165). Error codes and request rules: [network.md](network.md).
- Where a background task has only 32 KB, keep what it holds and returns small, and measure it on those watches.

## Watch faces

- Garmin data (Body Battery, recovery, sunrise and sunset) comes from `Toybox.Complications` with the `ComplicationSubscriber` permission. The weather location can be empty on a real watch; sunrise/sunset complications are the reliable source (verified on FR165).
- `Activity.getActivityInfo()` is `null` in a watch face almost all the time (no activity running): read all-day data from `ActivityMonitor` and `SensorHistory` (seen on Instinct 3 by another developer, not verified here). The simulator returns an object there, so it hides a missing `null` check.
- A watch face cannot read HRV status, training load, training readiness or sleep duration. Training Status (API 4.2) and Sleep Score (API 6.0.2) exist only as complications, and `subscribeToUpdates` returns `false` on a watch that does not publish them. Do not promise the rest: the SDK 9.2 docs list no complication for HRV, training load or readiness.
- `System.getSystemStats().usedMemory` counts only the heap, not bitmaps: ephemera read 27.5 KB of 126.8 KB on fr255s (218 px) and on fēnix 9 Pro 51 mm (466 px) whichever engraving, frame or font was loaded. Bitmaps live in the graphics pool, which no API reports; read the simulator's memory view or test on a real watch (verified in the simulator).
- AMOLED always-on (`onEnterSleep`): on the original Venu, at most 10 % of pixels lit and none for more than 3 minutes, or the screen turns off. From Venu 2 on there is no time limit, and the SDK docs disagree on the 10 %: of the screen's luminance (AMOLED FAQ) or of its pixels (UX guidelines). Staying under 10 % of pixels and shifting a few pixels every minute satisfies all of them. `onPartialUpdate` (seconds) exists only on MIP screens. Check with the simulator's File > View Screen Heat Map.

## Activity recording

- Wrap every `ActivityRecording` call (`createSession`, `start`, `stop`, `addLap`, `save`, `discard`) and `Storage.setValue` in `try`, above all in `onStop`: a refused recording or a full storage must not kill the app; let the session run unrecorded. A store user reported a crash with no ERA log on sauna 1.0.3 (cause not reproduced; RAM was 28 KB of 512 on FR255).
- The activity name is fixed in `createSession`, before the start: a final score cannot go in the name.
- `FitContributor` adds summary fields, including text (`DATA_TYPE_STRING` with `:count`). How Garmin Connect shows them is **unverified**; check a real activity.

## Does this watch have the API?

`Devices/<id>/<id>.api.debug.xml` (next to `compiler.json`) lists every symbol the device exposes. Search the function entries, not the plain name, which also appears in documentation text: `grep -c '<functionEntry[^>]*parent="WatchFaceConfig"' .../fr165.api.debug.xml` gives 0 on FR165, where `has` is false at run time too, while a plain `grep -c WatchFaceConfig` gives 2. Still guard with `has` at run time.

## Settings

| Way | Where the user changes it | Note |
|---|---|---|
| `<watchface-config>` | Garmin's own editor on the watch (styles, complications, data and accent colors) | API 5.1+, not on every watch: guard with `Application has :WatchFaceConfig`, read `WatchFaceConfig.getSettings(null)` |
| `settings.xml` + Properties | the phone (Garmin Connect) | every watch |
| `AppBase.getSettingsView` + `Menu2` | your own menu on the watch | same Properties; watch faces and data fields |

Properties, from the SDK docs unless noted:
- `Properties.getValue` throws on a key that `properties.xml` does not declare; `try` catches it. With no `properties.xml` in the project at all, the same call crashes and `try` does not help (both seen in the simulator on FR165).
- A background task can read Properties but not `setValue` them.
- `type="number"` is 32-bit: use `type="long"` for timestamps.
- User settings go in Properties, internal state in `Application.Storage`.

- `Properties.getValue(k) as Number` is a compile-time cast only: a null, a string or `-1` still arrives, and `options[v]` or `v + 1` then crashes. Read it with `v instanceof Number && v >= 0 && v < size` and fall back to a default, also in the on-watch menu, not only in the face (seen in aestify's settings menu; the crash itself was not reproduced, the guard was checked in the simulator with 99, -1 and 7).

## No garbage collector

Monkey C counts references: two objects that point at each other (view and app, child and parent) are never freed. Hold the back link as `parent.weak()` and read it with `.get()`, which returns `null` once the parent is gone (SDK docs, not verified here).

## One watch face for old and new watches

From Crystal Face (117 watches) and its fork (seen in Crystal Face, not verified here):
- **Exclude code per memory tier at compile time.** Tag costly code with annotations (`(:hasComplications)` / `(:noComplications)` on two versions of the same function) and drop one per watch with `<device>.excludeAnnotations = ...` in `monkey.jungle`. Small watches get a lighter build instead of an out-of-memory crash.
- **Ship always-on code only to AMOLED watches:** `<device>.sourcePath = $(<device>.sourcePath);always-on-source`.
- **Switch to always-on lazily.** `onEnterSleep` / `onExitSleep` only set a flag and call `requestUpdate`; the next `onUpdate` swaps the layout, drops the normal screen's drawables to free memory and reloads them on the way back.
- **A watch face can start asleep.** On Venu firmware 2.80 `onEnterSleep` was not called at start-up, and the face crashed on a `null` it expected to be set. Never assume a sleep callback ran before the first draw.
- **`onPartialUpdate`:** guard with `WatchFace has :onPartialUpdate`, clip to the seconds' previous box with `setClip`, clear it, draw the new seconds; call `dc.clearClip()` at the top of every full `onUpdate`.
- **A complication value can be `null`** (seen in low-power mode): keep what is on screen and return.
- **`Background.exit(data)` can throw** when the data is too large: wrap it in `try` and send only what the face needs.
- **Check pending web requests in `onExitSleep`** (when the user looks at the watch) instead of on a timer.

## Resources

Load fonts and bitmaps once with `WatchUi.loadResource` in `onLayout` (or `initialize`) and keep them in member variables; never in `onUpdate`, which runs every second or more. Drop large ones in `onHide` if the view can come back later.
- A value the user sets on the watch must not go back into `Application.Properties`: the phone sync can overwrite it. Keep it in `Application.Storage`, read it before the property, and drop it only when the phone value differs from the last phone value seen (store that too). Verified on Venu 3 in the simulator at launch (`timer timer timer!`); the `onSettingsChanged` path shares the code but was not exercised with a changed value.
