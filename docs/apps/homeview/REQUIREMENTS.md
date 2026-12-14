# homeview: requirements

What HomeView does now. The design is `docs/superpowers/specs/2026-12-13-homeview-design.md`; the decisions are
ADR 0035 (Python with go2rtc) and ADR 0036 (the phone app).

## The viewer
- HV-1.1 The camera's live picture and sound, as large as the screen allows. It starts muted in a browser, with a
  sound button (an icon only, crossed out while off: the owner's choice); in the phone app it starts with sound.
- HV-1.2 Full fills the screen (the browser's full screen, or the phone app hiding its bars); its button is an icon
  only, at the picture's top right. The stream is marked live (no end, nothing to seek to).
- HV-1.3 A camera that pans and tilts has a joystick at the picture's bottom right: held, the camera moves that way;
  let go, it stops. The arrow keys do the same. A camera that doesn't move has no joystick.
- HV-1.4 A move keeps going only while it's held: the page repeats it every 400 ms, and the server stops the camera
  if repeats stop for 1.5 s (a closed tab or a lost phone can't leave it turning).
- HV-1.5 A dropped camera is said in words ("The camera isn't answering. Trying again…"), and the picture comes
  back by itself.
- HV-1.6 At night the controls over the picture stay dim.
- HV-1.7 On a phone (the owner's asks): the picture runs edge to edge, without rounded corners; the controls over
  it show on a tap and hide by themselves after a few seconds (not while the joystick is held), or at a second tap.

## Setup (the owner, on the computer)
- HV-2.1 A Kasa camera already in the Kasa app: the Kasa email and password; HomeView finds it on the home network.
- HV-2.2 A new or reset Kasa camera, with a TP-Link account: HomeView puts it on the Wi-Fi and links it to the
  account last. On Linux it switches this computer's Wi-Fi itself (nmcli); elsewhere the person does.
- HV-2.3 The same without an account, saying plainly what that costs (the built-in login stays; the Kasa app
  won't show it).
- HV-2.4 Another brand: found by ONVIF on the network, or by its address or its RTSP address, with its login.
- HV-2.5 Change camera replaces the camera; Cancel keeps it.
- HV-2.6 A Kasa camera given a new address by the router is followed (looked for every minute).

## Settings and phones
- HV-3.1 Settings: the camera, Change camera (the owner), the theme (System, Light or Dark; each device's own), Start with this
  computer and updates (the owner).
- HV-3.2 Use on your phone (the owner): Tailscale sign-in, then the codes for getting the app and connecting it, and the
  address "For use without the app".
- HV-3.3 Anyone the gatekeeper lets in can watch and move the camera; setup and removing cameras are the owner's.

## Never
- HV-4.1 A camera's login never reaches a page, a log or an answer; go2rtc's config is the person's only (0600).
- HV-4.2 go2rtc listens on 127.0.0.1 only, its API only (no RTSP, WebRTC or SRTP), and dies with HomeView.
- HV-4.3 Only home-network (private) addresses are taken as cameras.
