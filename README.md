# Pi Frame for Home Assistant

Control your [Pi Frame](https://github.com/Jimmy3D-xyz/pi-frame) from Home Assistant: the
screen, the slideshow, videos and albums. You can also put a camera snapshot on the frame
when something happens, and see how the frame is doing.

It talks to the frame over your home network. Nothing goes through the internet.

## What you get

| | |
| --- | --- |
| **Screen** | A light: turn the screen on and off, and set the monitor's brightness |
| **On screen** | The picture on the frame right now, for a picture card on a dashboard |
| **Buttons** | Next and previous picture, next set, 3D turn, play a video, play a clip, stop the video |
| **Switches** | Slideshow (pause and carry on), videos in the slideshow, video sound, clock, date, weather, photo details, memories, showcase, and one switch for each album |
| **Choices** | Slideshow style, jokes and facts, picture changes, photos in a collage, video moments, photo order, clock corner and size |
| **Numbers and times** | Video volume, minutes per photo and per collage, Living collage, Build-up and Ever-changing timing, night brightness, screen schedule and night dimming times |
| **Sensors** | Picture name, next and last change, style now, photos, videos, health, someone nearby (presence sensor), video playing, needs attention, CPU temperature, storage, Wi-Fi |
| **Updates** | New Pi Frame versions appear in Settings → Updates |

With the frame's **admin password**, you also get **Restart frame software**, **Restart the Pi**,
**Shut down the Pi** and **Check for updates**, and you can install updates from Home Assistant. Without it, those
stay on the frame's own page, and Home Assistant only tells you when an update is available.

## Install

1. In **Marketplace** (HACS, as it used to be called), open the menu (⋮) → **Custom repositories**, add
   `https://github.com/Jimmy3D-xyz/ha-pi-frame` as an **Integration**, then download **Pi Frame**.
2. Restart Home Assistant.
3. Your frame should appear under **Settings → Devices & services** as found. Select **Add**.
   If it doesn't, select **Add integration → Pi Frame** and enter `piframe.local` (or the
   frame's address).
4. Enter the page password if your frame has one. Enter the admin password too, if you want
   the restart and update controls.

To change the address or passwords later, open the frame in **Devices & services**, select
the menu (⋮) and choose **Reconfigure**.

The Pi Frame needs no changes for this. It works with the version you already have.

## Dashboard card

The integration comes with a **Pi Frame** card. Edit a dashboard, select **Add card**, and
search for **Pi Frame**. Choose your frame and it's ready.

It shows the picture on the frame, with **previous**, **pause/carry on**, **next**, **play a
video** and **screen on/off** underneath, and a brightness slider while the screen is on. It
also shows when someone's near the frame and when the frame needs a look. Tap the picture to
see it larger.

Short of room? Under **Show as**, choose **A small button that opens the card**. The card
becomes a small button with the picture as a thumbnail and what the frame's doing, and tapping
it opens the whole card as a popup.

In the card's settings you can also give it a title, and hide the brightness slider or the
video button. In YAML:

```yaml
type: custom:pi-frame-card
device: YOUR_FRAME_DEVICE_ID   # chosen for you in the card editor
title: Lounge                  # optional
show_brightness: true
show_video: true
style: button                  # optional: a small button that opens the card
```

### Open it from a button you already have

Any button or badge with a tap action can open the popup too, so it takes no extra room.
Set its tap action to:

```yaml
tap_action:
  action: fire-dom-event
  pi_frame:
    device: YOUR_FRAME_DEVICE_ID
```

For example, the frame's **Screen** in a glance card: it shows whether the screen is on, and
tapping it opens the frame.

After updating the integration, reload the dashboard page if the card doesn't appear yet.

## Show a camera on the frame

The **Show on Pi Frame** action (`pi_frame.show_image`) puts a camera snapshot, an image
entity or a picture from a web address on the frame. It turns the screen on first, and can
carry on with the slideshow after a set time.

```yaml
# Show the side gate camera for a minute when the gate opens at night
triggers:
  - trigger: state
    entity_id: binary_sensor.side_gate
    to: "on"
conditions:
  - condition: sun
    after: sunset
actions:
  - action: pi_frame.show_image
    data:
      device_id: YOUR_FRAME_DEVICE_ID   # pick the frame in the action editor
      entity_id: camera.side_gate
      seconds: 60
```

## Ideas

- Turn the **Screen** off when everyone leaves, and on when someone gets home.
- Dim the **Screen** with the room's lights, or from a light sensor.
- Use **Someone nearby** from the frame's presence sensor in your own automations.
- The frame's live view can sit on a dashboard too: a **Webpage card** with
  `http://piframe.local/live`.

## Good to know

- Home Assistant checks the frame every 10 seconds, and the slower details (health,
  storage, albums, updates) every 2 minutes.
- The **Someone nearby** sensor is only available when the frame has a presence sensor
  switched on.
- ESP32 photo frames aren't Pi Frames. Use the
  [ESP32 PhotoFrame integration](https://github.com/aitjcize/ha-esp32-photoframe) for those.

## For developers

```sh
pip install -r requirements_test.txt
python -m pytest -q
```

The tests run against a pretend frame. The frame's API is described in Pi Frame's
[developer guide](https://github.com/Jimmy3D-xyz/pi-frame/blob/main/docs/developers.md#api).

MIT licence.

## Releasing

Raise `version` in `custom_components/pi_frame/manifest.json`, add a `## <version>` section to
`CHANGELOG.md`, push, then run **Actions → Release → Run workflow**.
