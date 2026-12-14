# tilt override for Webots project

This add-on supplies an importable MIT App Inventor project, a local HTTP interface, and an installer that creates a separate Webots world/controller. It reuses the CNN and autonomous closed-course logic already in project. It does not install Python packages or edit existing worlds/controllers.

## What the buttons do

- **Check connection:** read the interface status.
- **MANUAL / CALIBRATE:** save the phone's current pitch/roll as neutral, then take control. Hold the phone near horizontal in portrait orientation when tapping this.
- **STOP:** request zero wheel speeds and remain stopped.
- **AUTO - restart from start:** end this interrupted trial, reload the saved clean mobile world, and begin a new autonomous trial. It does not resume a route from an arbitrary manually chosen position.

Manual motion uses pitch for forward/reverse and roll for steering. There is a 6-degree dead zone. Commands are sent at most four times per second with only one request in flight. More than 0.8 seconds without a new manual command produces zero wheel speeds and does not fall back to Auto. Manual/calibration can be tapped again after reconnecting.

## 1. Put this folder in the project

Do not put it inside controllers or inside a second copy of the repository.

## 2. Generate the mobile world/controller

Open the existing project in VS Code. Use its normal shell terminal, where the prompt ends in `%`, not Python's `>>>` or the shell continuation `quote>`.

Run from the project root:

```bash
.venv/bin/python webots_mobile_addon/install_mobile.py
```

Expected output starts with:

```text
Created controllers/mobile_closed_lap/ and worlds/mobile_closed_lap.wbt
```

Created files:

- `controllers/mobile_closed_lap/mobile_closed_lap.py`
- `controllers/mobile_closed_lap/mobile_remote.py`
- `worlds/mobile_closed_lap.wbt`

## 3. Get the Phone Companion

install **MIT App Inventor** from the App Store. Use the official Companion rather than creating an APK (an Android package).

Official instructions: https://appinventor.mit.edu/explore/ai2/setup-device-wifi

## 4. Import the supplied app

On the Mac:

1. Open https://ai2.appinventor.mit.edu/ and sign in.
2. Choose **Projects -> Import project (.aia) from my computer**.
3. Select `webots_mobile_addon/WebotsTiltFix.aia`.
4. Open the imported **WebotsTiltFix** project.
5. Designer should show an address field, Check connection, Manual, Stop, Auto, two direction reversal checkboxes, and a status label.
6. Blocks already contain the tilt/network logic. You do not need to assemble them by hand.
7. Choose **Connect -> AI Companion** (the menu may call it App Inventor Companion).
8. Open the Companion on the Phone and scan the displayed QR code or enter its six-character code.
9. Allow requested local-network access and motion permissions.

The supplied fixed app is preserved as received. It explicitly assigns Web1.RequestHeaders to a nested list containing Accept: application/json at initialization and before requests, fixing the earlier `cdr: pair required` error. The user confirmed import and working manual controls; this is separate from automated source checks.

## 5. Find the  current hotspot address

In the shell terminal run:

```bash
ipconfig getifaddr en0
```

For example, it might print `172.20.10.2`. If it prints nothing, use **System Settings -> Wi-Fi -> Details -> TCP/IP** and read the Mac IPv4 address for the hotspot connection. The address can change; 172.20.10.2 is only an example.

On the phone, edit the app's address field to:

```text
http://172.20.10.2:8765
```

Replace the example IP with your own. Keep `http://` and `:8765`. Do not add a trailing slash. Do not enter `localhost`, `127.0.0.1`, or `0.0.0.0` on the phone: those do not identify the Mac to the phone.

## 6. Run the new world

1. In Webots open `worlds/mobile_closed_lap.wbt`.
2. Keep the same working Python command pointing to your existing project `.venv/bin/python`.
3. Press **normal Play**. Avoid fast-forward while demonstrating phone control: the watchdog uses real time while physics uses simulation time.
4. The robot initially drives autonomously using the existing CNN/course controller.
5. The console should include `Mobile interface listening on port 8765`.
6. If macOS asks whether Python may receive incoming connections, allow it for this local test.

The server runs inside the Webots controller. There is no extra bridge program to launch in a second terminal.

## 7. Check the phone connection before trying to drive

On the iPhone, Safari can open:

```text
http://YOUR_MAC_IP:8765/status
```

You should see JSON including `"mode": "auto"` while the autonomous controller is running. This checks the network route, not the phone sensor.

Return to the Companion and tap **Check connection**. Its status label should display `HTTP 200` and JSON. No need to pause Webots while doing this.

If Safari fails, check the IP, Wi-Fi, Python firewall permission, and whether Webots is actually running this new controller. Campus guest Wi-Fi may isolate devices; use a network that permits the phone to reach the Mac. If Safari works but Companion fails, check local-network access under the iPhone app's settings, then reconnect the Companion. Preserve any error code/message.

## 8. Test the controls

1. Hold the iPhone in portrait orientation, screen up, close to horizontal.
2. Tap **MANUAL / CALIBRATE**. The current hold becomes neutral, and autonomous steering pauses.
3. Hold it steady. The robot should stop.
4. Tilt the top gently forward. The robot should move forward.
5. Tilt the opposite way to reverse.
6. Tilt right/left to steer. Steering alone can rotate the robot on the spot.
7. If a direction is reversed on your device, toggle **Reverse forward/backward tilt** or **Reverse steering tilt**. Check each axis separately.
8. Tap **STOP**. The robot must remain stopped even though the autonomous course was previously running.
9. Tap Manual again to recalibrate/re-enter tilt mode.
10. While moving slowly, close/background the Companion or disconnect the phone's Wi-Fi. The robot should stop once commands cease for 0.8 seconds, plus the next Webots step. It must not return to autonomous motion by itself. Reconnect and tap Manual to continue.
11. Tap **AUTO - restart from start**. The current trial is finalized as interrupted, then Webots reloads the clean saved mobile world and starts a fresh autonomous trial. If Webots opens the reloaded world paused, press normal Play.

Do not save this world while the robot is midway through a run. Auto reloads the saved file, so the saved clean starting pose is essential. The installer builds that clean state from the existing route JSON. Webots may ask about unsaved edits on reload; resolve any deliberate world edits before the demo.

## 9. Logging and testing

Logs are written under `controllers/mobile_closed_lap/logs/`. On manual takeover the metadata flag `mobile_override_used` becomes true. A manually interrupted trial must not be presented as a successful autonomous lap. Auto begins another trial with new logs; it does not replace historical performance files.

If the autonomous lap has already reached `done`, the controller/interface exits. Reload the mobile world and press Play for another phone-control demonstration.

