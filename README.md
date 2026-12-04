# Your Speaker

A tiny local sound switch with a hand-drawn speaker and bin. Drag the speaker into the bin to mute your computer, pull it out to unmute.

The page is plain HTML, CSS and JavaScript. A small Python helper (`server.py`) serves the page and mutes the default audio output on **Linux, macOS and Windows**.

---

## Controls

| Action | How |
| --- | --- |
| Mute | Press **M**, or drag the speaker into the bin |
| Unmute | Press **U**, click the bin, or drag the speaker out of the bin |
| Toggle mute | Focus the speaker and press **Enter** |
| Change colour | Press **R** (red), **G** (green) or **B** (blue) |
| Dark / light theme | Press **T**, or click the sun/moon button in the top-right corner |

Every key in the Controls box on the page is also a button you can click or tap. Dragging works with a mouse, pen or touch. The speaker starts green.

---

## Quick start

You need **Python 3.8+** and **Git**. Pick your system below.

### Linux (Ubuntu / Debian)

```sh
sudo apt update
sudo apt install -y git python3 pulseaudio-utils
git clone https://github.com/blogs-after-code/your_speaker.git
cd your_speaker
python3 server.py
```

### macOS

Open **Terminal**. If you don't have Git or Python yet, `xcode-select --install` installs both.

```sh
xcode-select --install
git clone https://github.com/blogs-after-code/your_speaker.git
cd your_speaker
python3 server.py
```

### Windows

Open **PowerShell**. If you don't have Git or Python yet, install them first:

```powershell
winget install Git.Git
winget install Python.Python.3.12
```

Close and reopen PowerShell, then:

```powershell
git clone https://github.com/blogs-after-code/your_speaker.git
cd your_speaker
py -m pip install -r requirements.txt
py server.py
```

---

## Open the app

When the terminal says `Your Speaker is running`, open **http://127.0.0.1:8765** in your browser.

Press `Ctrl+C` in the terminal to stop it.

> Run the helper as your normal desktop user (not with `sudo` or as Administrator) so it can reach your audio session.

---

## Already have the zip instead of Git?

Unzip it, open a terminal in the extracted folder, and run the last two commands for your system (the `pip install` line on Windows, then the `server.py` line).

---

## How it controls the sound

| System | Tool used | Extra install |
| --- | --- | --- |
| Linux | `pactl` (PulseAudio / PipeWire) | `pulseaudio-utils` |
| macOS | `osascript` (built in) | none |
| Windows | [`pycaw`](https://github.com/AndreMiras/pycaw) | `pip install -r requirements.txt` |

---

## Troubleshooting

- **`pactl is missing` (Linux):** run `sudo apt install pulseaudio-utils`.
- **`This audio output does not support mute` (macOS):** some HDMI/USB outputs have no mute switch. Switch to the built-in speakers or headphones.
- **`pycaw is missing` (Windows):** run `py -m pip install -r requirements.txt`.
- **`py` or `python3` not found:** install Python (see the steps above) and reopen your terminal.
- **Page says "Open http://127.0.0.1:8765 directly":** use `127.0.0.1`, not `localhost`.
- **Port already in use:** another copy is running. Stop it with `Ctrl+C` first.

---

[Project repository](https://github.com/blogs-after-code/your_speaker)
