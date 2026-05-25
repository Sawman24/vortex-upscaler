# Vortex AI Video Upscaler - Ubuntu Server Guide

This is your dedicated, self-contained Linux port of **Vortex**. By moving your DVD upscales to your Ubuntu Server (equipped with the **NVIDIA Tesla V100 SXM2 16GB** GPU), your upscaling speeds will jump from ~4.5 FPS to **15 to 40+ FPS**, upscaling full movies in a fraction of the time and keeping your Windows gaming PC completely free!

---

## Step-by-Step Deployment Guide

### Step 1: Copy this Folder to Your Server
Compress this `linux_version/` directory into a `.zip` file on Windows, and upload it to your Ubuntu Server (using SFTP, SCP, or a tool like FileZilla or Mobaxterm). 

Alternatively, if you are comfortable in SSH, you can copy the files directly.

### Step 2: Install System Dependencies
Connect to your Ubuntu Server via SSH and install the required native system packages (Python 3, Virtual Environments, Pip, and FFmpeg):

```bash
sudo apt update
sudo apt install -y python3 python3-venv python3-pip ffmpeg
```

### Step 3: Extract and Navigate to the Folder
Once uploaded, extract the files and enter the directory:

```bash
unzip linux_version.zip
cd linux_version
```

### Step 4: Make the Launcher Executable
Give the startup script execution permissions:

```bash
chmod +x run.sh
```

### Step 5: Start the Server!
Run the shell launcher script:

```bash
./run.sh
```

*On the first run, Vortex will automatically create an isolated Linux virtual environment (`venv/`), download all required pip libraries via the bootstrapper, download the official **Ubuntu Linux precompiled Real-ESRGAN Vulkan engine** directly from the official xinntao releases, configure your V100 GPU driver settings, and spin up the FastAPI web server!*

### Step 6: Access the Web Dashboard on Windows!
Once the terminal outputs `[+] VORTEX AI VIDEO UPSCALER LINUX SERVER STARTED`, look at the printed network URL (e.g. `http://192.168.1.150:8000`).

Open **Chrome or Edge on your Windows PC** and navigate to that address! You will be greeted by the exact same premium glassmorphism dashboard, fully operational over your local network!

---

## 💾 Mapping Your New Linux SSD

If you are adding a new SSD to your server because the boot drive is full, you can easily tell Vortex to read and write your massive video rips from that new drive:

1. Mount your new SSD in Ubuntu (e.g., to `/mnt/new_ssd`).
2. Open the `config.json` file in the `linux_version` folder using `nano config.json`.
3. Modify the paths to map to the new SSD folder:

```json
{
    "input_dir": "/mnt/new_ssd/input",
    "output_dir": "/mnt/new_ssd/output",
    "temp_dir": "/mnt/new_ssd/temp"
}
```

Vortex will automatically scan that external SSD for videos, process the temporary frame chunks there, and write the final progressive 1080p MP4s directly on the new SSD—**saving your server's primary boot partition from filling up!**

---

## Managing the Server Process
Because Vortex processes in **300-frame chunks**, you can safely stop the process in your terminal at any time using `Ctrl+C`. 

When you boot it up again tomorrow using `./run.sh`, **Vortex will automatically detect all your completed chunks and instantly resume upscaling exactly where you left off!**
