# homeview: requirements

Not written yet (phase 5). The old repo (homeview `7601e4f`, 0.1.2) has no requirements file; its README and
`docs/superpowers/specs/` describe what it does: live video and sound in the browser, a sound meter with a
loud-sound alert, pan and tilt (buttons and arrow keys), snapshot, picture-in-picture, video quality choice,
Kasa cameras through their private protocol and other brands through ONVIF/RTSP, and a camera setup wizard.

What will change: the viewer password, phone pairing and Tailscale Funnel go (ADR 0004, 0011). Whether the
Electron shell goes depends on the desktop-part question (TODO); installers and updates stay (ADR 0010).
