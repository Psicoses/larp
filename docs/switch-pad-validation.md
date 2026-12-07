# Switch Pro-style pads: hardware validation record

The native HID reader for Nintendo Switch Pro-style pads (`gameinput/switch.rs`) is unit-tested
against the report layouts, but a unit test cannot tell whether a given pad really sends them.
This file records what has been checked on real hardware. **A row stays "not validated" until
someone has run the checklist below on that pad and connection and pasted the log lines.**
Do not promote the reader to a release as supported for a pad that has no validated row.

| Pad | Connection | Buttons | Sticks and calibration | Status | Tester, larp build |
|---|---|---|---|---|---|
| GameSir Nova (Switch mode) | USB | | | not validated | |
| GameSir Nova (Switch mode) | Bluetooth | | | not validated | |
| Nintendo Switch Pro Controller | USB | | | not validated | |
| Nintendo Switch Pro Controller | Bluetooth | | | not validated | |

## Checklist for one pad and connection

1. Put the pad in Switch mode (GameSir Nova), connect it, close Steam and BetterJoy, and start
   `series-s.cmd` without `SDL3.dll` beside `larp.exe` (with it, SDL reads the pad instead).
2. `logs\play.log` has `Switch pad connected` and, within a few seconds, `Switch pad stick
   calibration` with `left=` and `right=` set to `"user"`, `"factory"` or `"default"`.
   `"default"` means the pad did not answer the calibration read or has none stored: say so below.
3. At rest, neither stick moves the camera or the menu cursor. If one drifts, note it and whether
   `LARP_SWITCH_DEADZONE=0.1` cures it.
4. Each stick reaches full travel in all four directions (menu or camera), and the click of each
   stick works.
5. Every face button, `-`, `+`, both bumpers, both triggers and the D-pad register, mapped by
   position (the pad's bottom button is the console `A`).
6. Unplug or switch the pad off: the log says `Switch pad disconnected`; connect it again and it
   comes back within about 2 seconds.

## Recording a result

Fill the row and add the two log lines (`Switch pad connected` and `Switch pad stick calibration`)
below, with the pad's firmware or revision if it shows one, the larp build, and anything odd.
