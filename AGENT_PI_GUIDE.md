# Agent Guide — Raspberry Pi SSH, File Transfer & Environment

This file documents everything an agent needs to know to work with this
specific Raspberry Pi setup. Written from hard-won experience during
the initial deployment session — read all of it before running commands.

---

## Network Topology

```
Laptop (Windows 11)          Raspberry Pi
  IP: 192.168.137.1    <-->    IP: 192.168.137.69
  adapter: "Local Area Connection* 10"
  Wi-Fi internet: 172.23.178.54 (Realtek RTL8852BE)
```

**Critical**: The Pi has NO internet access. It can only reach the laptop
at 192.168.137.1. Windows NAT/ICS does not forward internet to the Pi
because Hyper-V is running (conflicts with WinNAT) and ICS is not wired
through the COM interface for this adapter pairing.

---

## SSH Credentials

| Field      | Value                  |
|------------|------------------------|
| IP         | 192.168.137.69         |
| Username   | pi                     |
| Password   | pi                     |
| SSH port   | 22                     |

**Host key fingerprint** (required for non-interactive commands):
```
ssh-ed25519 255 SHA256:Ek4I4bIrS+HsV5HHDtbxQ0Zqk7eGmAhsiDA80VQ/63o
```

---

## SSH Tools Available on Laptop

PuTTY is installed at `C:\Program Files\PuTTY\`. Use `pscp` for file
transfer and `plink` for remote commands. **Do not use the built-in
Windows `scp`** — it prompts interactively for host key acceptance and
the Bash tool cannot respond to that prompt.

### Run a remote command

```bash
"/c/Program Files/PuTTY/plink" \
  -pw pi \
  -batch \
  -hostkey "ssh-ed25519 255 SHA256:Ek4I4bIrS+HsV5HHDtbxQ0Zqk7eGmAhsiDA80VQ/63o" \
  pi@192.168.137.69 \
  "your command here"
```

### Transfer a single file TO the Pi

```bash
"/c/Program Files/PuTTY/pscp" \
  -pw pi -batch \
  -hostkey "ssh-ed25519 255 SHA256:Ek4I4bIrS+HsV5HHDtbxQ0Zqk7eGmAhsiDA80VQ/63o" \
  "/c/local/path/file.txt" \
  pi@192.168.137.69:/home/pi/remote/path/
```

### Transfer a directory recursively TO the Pi

```bash
"/c/Program Files/PuTTY/pscp" \
  -pw pi -batch \
  -hostkey "ssh-ed25519 255 SHA256:Ek4I4bIrS+HsV5HHDtbxQ0Zqk7eGmAhsiDA80VQ/63o" \
  -r "/c/local/folder" \
  pi@192.168.137.69:/home/pi/
```

**This creates `/home/pi/folder/` on the Pi.**
To transfer the folder's contents instead, append `/.` to the source path.

### Long commands / multi-line scripts

Do NOT send long inline Python via plink — special characters cause
`UnicodeEncodeError: surrogates not allowed`. Instead:
1. Write the script to a local file with `Write`
2. Transfer it with `pscp`
3. Run it with `plink`
4. Delete it afterwards

---

## Pi Directory Structure

```
/home/pi/pi_standalone/          ← project root (run app.py from here)
  app.py
  config.py                      ← reads .env from same directory
  sensor_controller.py
  face_client.py
  lcd_driver.py
  database.py
  telegram_bot.py
  .env                           ← credentials (see below)
  requirements.txt
  setup.sh
  certs/
    AmazonRootCA1.pem
    certificate.pem.crt          ← device cert (was empty in (1) file)
    private.pem.key
  static/
    main.js
    style.css
    snapshots/
  templates/
    dashboard.html
  venv/                          ← Python venv (system-site-packages)

/home/pi/pi-packages/            ← offline wheel cache (pip packages)
```

---

## Pi Environment

| Item              | Value                    |
|-------------------|--------------------------|
| Python version    | 3.13.5                   |
| venv path         | /home/pi/pi_standalone/venv |
| venv type         | `--system-site-packages` |
| Python binary     | /home/pi/pi_standalone/venv/bin/python |
| pip binary        | /home/pi/pi_standalone/venv/bin/pip |

### Already available system-wide (no install needed)

- Flask 3.1.1
- RPi.GPIO
- numpy
- Pillow (PIL)
- requests
- python-dotenv
- paho-mqtt

### Installed in venv (from offline wheels)

- flask-socketio 5.6.1
- python-telegram-bot 22.7
- (all their transitive deps)

### NOT installed / not needed on Pi

- `opencv-python-headless` — listed in requirements.txt but UNUSED on
  the Pi. Face detection is pure HTTP calls to the laptop; no cv2 needed.

---

## Installing Packages Without Internet (Pi has no internet)

Since the Pi cannot reach PyPI, the workflow is:

1. **Download wheels on the laptop** (which has internet):

```bash
pip download \
  --platform manylinux_2_17_aarch64 \
  --platform linux_aarch64 \
  --python-version 313 \
  --implementation cp \
  --abi cp313 \
  --only-binary :all: \
  -d /tmp/pi-packages \
  "package-name>=x.y"
```

Note: `--only-binary :all:` is required when specifying platform/python-version.
Pure-Python packages (no C extensions) download as `py3-none-any.whl`
and install on any platform. Binary packages get the ARM64 wheel.

2. **Transfer the wheel directory to the Pi**:

```bash
"/c/Program Files/PuTTY/pscp" -pw pi -batch \
  -hostkey "ssh-ed25519 255 SHA256:Ek4I4bIrS+HsV5HHDtbxQ0Zqk7eGmAhsiDA80VQ/63o" \
  -r "/c/Users/Youssef Kamel/AppData/Local/Temp/pi-packages/." \
  pi@192.168.137.69:/home/pi/pi-packages/
```

3. **Install offline on the Pi**:

```bash
"/c/Program Files/PuTTY/plink" ... pi@192.168.137.69 \
  "/home/pi/pi_standalone/venv/bin/pip install \
   --no-index --find-links /home/pi/pi-packages \
   package-name"
```

---

## .env File (Pi)

Located at `/home/pi/pi_standalone/.env`.
`config.py` loads it with `Path(__file__).resolve().parent / ".env"`.

```env
FACE_SERVER_URL=http://192.168.137.1:5001
TELEGRAM_TOKEN=8556730097:AAHsc4zXebGfQCCZ95bC8pXQB-MWjLOeFgQ
TELEGRAM_CHAT_ID=6937513361
MQTT_ENDPOINT=a1vocgwhv8culn-ats.iot.us-east-1.amazonaws.com
```

`MQTT_ENABLED` is set automatically to `True` when `MQTT_ENDPOINT` is
present in the environment (see `config.py` line 80).

---

## AWS IoT Core Credentials

| Item            | Value                                               |
|-----------------|-----------------------------------------------------|
| Endpoint        | a1vocgwhv8culn-ats.iot.us-east-1.amazonaws.com     |
| Thing username  | smarthomeadmin                                      |
| CA cert         | certs/AmazonRootCA1.pem                             |
| Device cert     | certs/certificate.pem.crt                           |
| Private key     | certs/private.pem.key                               |
| MQTT port       | 8883                                                |
| Client ID       | smart-home-pi                                       |
| Subscribe topic | smart-home/+/command                                |
| Publish topic   | smart-home/pi/sensors                               |

**Cert gotcha**: The file `certificate.pem (1).crt` contains the real
cert; `certificate.pem.crt` was originally an empty placeholder. The
correct cert content was copied into `certificate.pem.crt` during setup.

---

## Telegram Bot

| Item      | Value                                             |
|-----------|---------------------------------------------------|
| Token     | 8556730097:AAHsc4zXebGfQCCZ95bC8pXQB-MWjLOeFgQ   |
| Chat ID   | 6937513361                                        |

---

## Laptop Face Server

| Item          | Value                                         |
|---------------|-----------------------------------------------|
| Script        | c:\projects\iot-smart-home\laptop\face_camsvr.py |
| venv          | c:\projects\iot-smart-home\laptop\venv\        |
| Listens on    | http://0.0.0.0:5001                            |
| .env location | c:\projects\iot-smart-home\laptop\.env         |
| Config vars   | CAMERA_INDEX, MATCH_TOLERANCE, PORT, HOST,     |
|               | CAMERA_WIDTH, CAMERA_HEIGHT, CAMERA_WARMUP_FRAMES |

face_recognition version on PyPI is **1.3.0** (not 1.4+).
The requirements.txt was corrected to `>=1.3.0`.

dlib on Windows — full story:
- Default `python` on this machine is Python 3.8.8 from **SodaIDE**
  (`C:\SodaIDE\ext\python\`) — an embedded/stripped install with NO
  Python dev headers. dlib cannot compile against it.
- **Do NOT create a venv from the default `python` command.**
- The correct environment is the **`ai_research` conda env**:
  `C:\Dev\miniconda3\envs\ai_research\`  (Python 3.11.14)
- Python 3.11 has pre-built dlib wheels on PyPI — no compilation needed.
- Miniconda is at `C:\Dev\miniconda3\`.

**To install missing packages into ai_research:**
```bat
REM Step 1 — dlib MUST come from conda-forge (pre-built binary).
REM pip install dlib fails because:
REM   a) dlib has no cp311 wheel on PyPI — must compile from source.
REM   b) Visual Studio is installed with a CUDA Build Tools component
REM      that references a missing CUDA toolkit, causing cmake to abort
REM      with "No CUDA toolset found" before dlib's own CMakeLists runs.
REM conda-forge ships a pre-compiled dlib binary — no cmake needed.
C:\Dev\miniconda3\Scripts\conda.exe install -n ai_research -c conda-forge dlib -y

REM Step 2 — everything else via pip (pure Python or has cp311 wheels)
C:\Dev\miniconda3\envs\ai_research\python.exe -m pip install flask "face_recognition>=1.3.0"
```

**To run the face server:**
```bat
cd c:\projects\iot-smart-home\laptop
conda activate ai_research
python face_camsvr.py
```

Other Python installations on this machine:
- `C:\Dev\miniconda3\python.exe` (conda base, Python 3.x)
- `C:\Users\Youssef Kamel\AppData\Local\Programs\Python\Python310\`
- `C:\Users\Youssef Kamel\AppData\Local\Programs\Python\Python311\`
- `C:\Users\Youssef Kamel\AppData\Local\Programs\Python\Python313\`

---

## Known Issues / Gotchas

| Issue | Cause | Fix |
|-------|-------|-----|
| Pi can't reach internet | Windows Hyper-V blocks WinNAT; ICS not configured | Download packages on laptop, transfer via pscp |
| `certificate.pem.crt` was 0 bytes | Originally an empty placeholder file | Content copied from `certificate.pem (1).crt` |
| `face_recognition>=1.4` fails | Latest PyPI version is 1.3.0 | Fixed to `>=1.3.0` in requirements.txt |
| Long plink commands fail with UnicodeError | Shell encoding issue on Windows | Write script to file, pscp it, run it, delete it |
| `New-NetNat` fails | Hyper-V is running (conflicts with WinNAT) | Use offline package workflow instead |
| `setup.sh` fails on Pi | apt upgrade hits internet (fails) + `set -e` exits | Run setup.sh only when Pi has internet, or install manually |
| `opencv-python-headless` in Pi requirements | Leftover from earlier design; Pi doesn't use cv2 | Safe to skip on Pi install |

---

## Quick Verification Commands

```bash
# Verify all Pi imports work
"/c/Program Files/PuTTY/plink" -pw pi -batch \
  -hostkey "ssh-ed25519 255 SHA256:Ek4I4bIrS+HsV5HHDtbxQ0Zqk7eGmAhsiDA80VQ/63o" \
  pi@192.168.137.69 \
  "/home/pi/pi_standalone/venv/bin/python -c \
   'import flask, flask_socketio, RPi.GPIO, telegram, paho.mqtt.client; print(\"ALL OK\")'"

# Check certs are in place
"/c/Program Files/PuTTY/plink" -pw pi -batch \
  -hostkey "ssh-ed25519 255 SHA256:Ek4I4bIrS+HsV5HHDtbxQ0Zqk7eGmAhsiDA80VQ/63o" \
  pi@192.168.137.69 \
  "ls -lh /home/pi/pi_standalone/certs/"

# Check .env is loaded
"/c/Program Files/PuTTY/plink" -pw pi -batch \
  -hostkey "ssh-ed25519 255 SHA256:Ek4I4bIrS+HsV5HHDtbxQ0Zqk7eGmAhsiDA80VQ/63o" \
  pi@192.168.137.69 \
  "cat /home/pi/pi_standalone/.env"
```
