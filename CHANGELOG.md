# Changes

## Not released yet

- Slideshow style and Style now know Build-up and Ever-changing (needs Pi Frame 0.39.0 or newer)
- A Shut down the Pi button (admin), for turning the frame off safely before unplugging it
- Living collage's swap time, Build-up's time per photo and Ever-changing's time per change, as numbers (the last two need Pi Frame 0.39.0 or newer)

## 0.3.2

- "Photos in a collage" offers 1 to 6 (needs Pi Frame 0.39.0 or newer for 1, 2 and 6)

## 0.3.1

- Any button already on a dashboard can open the Pi Frame popup (for example one in a glance card or a badge), so it needs no room of its own. See "Open it from a button you already have" in the README.

## 0.3.0

- The Pi Frame card can be a small button instead: the picture as a thumbnail, the frame's name and what it's doing. Tap it and the whole card opens as a popup. Choose **Show as → A small button that opens the card** in the card's settings, for dashboards with little room.

## 0.2.0

- A **Pi Frame** dashboard card comes with the integration: the picture on the frame, with previous, pause, next, video and screen buttons, a brightness slider, and notes when someone's nearby or the frame needs a look. Find it under **Add card** → **Pi Frame**.

## 0.1.3

- A frame that's already set up is no longer shown again under "Discovered" when it has a page password (for example after it restarts). Pi Frame 0.38.1 and newer announce their ID for this; older frames are recognised by their address.
- The frame's firmware version in Home Assistant follows the frame when it updates itself, without reloading the integration
- The "Started" time no longer flicks between neighbouring minutes (each flick showed in the logbook)

## 0.1.2

- Pi Frame now has its own icon in Home Assistant (needs Home Assistant 2026.3 or newer)

## 0.1.1

- Installing a Pi Frame update from Home Assistant now shows "Installing" straight away, and the update clears as soon as the frame is back on the new version (before, nothing showed for up to two minutes)

## 0.1.0

The first version of the Pi Frame integration for Home Assistant.

- **Screen:** turn it on and off, and set the monitor's brightness
- **Slideshow:** next and previous picture, next set, 3D turn, pause the slideshow
- **Videos:** play a video or a clip, stop the video, sound and volume
- **Settings:** slideshow style, jokes and facts, picture changes, collages, the clock and other on-screen info, the screen schedule, night dimming, and a switch for each album
- **On screen:** the picture the frame is showing, for dashboards
- **Sensors:** someone nearby, video playing, needs attention, health, photos and videos, CPU temperature, storage, Wi-Fi
- **Updates:** Pi Frame versions in Settings → Updates. With the admin password, install them and restart the frame from Home Assistant
- **Show on Pi Frame** action: put a camera snapshot or picture on the frame
- Found on your network automatically

Works with the Pi Frame you already have. No changes needed on the frame.
