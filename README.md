# Battery tray

A small Windows program that shows battery levels in the system tray (next to the clock) for:

- **SteelSeries Arctis Nova 7** headset
- **Logitech G Pro X Superlight** mouse

Each device gets two tray icons: one with the device symbol and one with just the battery percentage. The reading refreshes every 15 seconds.

## Icon colors

| Color | Meaning |
|-------|---------|
| white (headset) / dark gray (mouse) | normal battery level |
| red | 25% or less |
| green | charging |
| light gray | not connected |

When the mouse is asleep, the icon keeps showing the last known reading (the tooltip adds "last reading").

## Requirements

- Windows
- Python 3.8+
- Libraries: `hidapi`, `pystray`, `pillow`

```
pip install hidapi pystray pillow
```

## Usage

```
python battery_tray.py
```

Without a console window:

```
pythonw battery_tray.py
```

To quit: right-click an icon and choose **Zamknij** (Close).

## Autostart

1. Press `Win + R`, type `shell:startup` and confirm.
2. In the folder that opens, create a shortcut (New → Shortcut) with the target:

   ```
   "C:\path\to\pythonw.exe" "C:\path\to\battery_tray.py"
   ```

   The path to `pythonw.exe` is shown by the `where pythonw` command.

## Debugging

Set `DEBUG = True` at the top of the file and run with `python` (not `pythonw`). The program prints the raw bytes returned by the devices.

## Other devices

- **Logitech**: LIGHTSPEED receivers with PID `0xC539`, `0xC547`, `0xC54D`, and the Superlight connected by cable (`0xC094`). Communication uses HID++ 2.0 (battery features `0x1004`, `0x1000`, `0x1001`). Another receiver can be added to `RECEIVERS`.
- **SteelSeries**: reads from HID interface 3 (VID `0x1038`, PID `0x2202`). Other Arctis models may use different commands.

## Icon order

Icons are added to the tray one by one. If the order comes out reversed, set `REVERSE_ORDER = True`. The final layout still depends on Windows, which remembers icon positions.
