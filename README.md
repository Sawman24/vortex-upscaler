# Vortex AI Video Upscaler

Vortex is a premium, high-performance desktop-style AI Video Upscaler designed to take standard-definition ripped DVD videos (480i NTSC / 576i PAL) and upscale them to stunning, progressive **1080p Full High-Definition** video.

By utilizing **Real-ESRGAN Vulkan** deep-learning models, Vortex runs fully accelerated on your **NVIDIA GeForce RTX 3050 GPU** without requiring any complex python or PyTorch configurations.

---

## Key Features

- ⚡ **Zero-Disk-Space Piping**: Unlike traditional upscalers that extract millions of heavy PNG images to your hard drive (requiring up to 1TB of temporary space), Vortex streams frames in real-time binary pipes directly between FFmpeg and the AI model.
- 📺 **Advanced DVD Deinterlacing**: Classic DVDs are interlaced (480i) which causes ugly scanlines. Vortex employs the industry-standard `BWDIF` deinterlacer on-the-fly.
- 🏃 **Fluid 60fps Mode (Double Framerate)**: An advanced deinterlacing profile that doubles the framerate (NTSC 29.97fps ➔ 59.94fps), making movement and action scenes look incredibly smooth.
- 🔍 **Interactive Frame Preview**: Before committing to a multi-hour upscale, generate a preview. Drag an interactive split-screen slider to see a side-by-side comparison of the original 480i frame vs. the upscaled 1080p frame.
- ⏸️ **Safe Pause & Resume**: Pause the upscaler at any time to free up your CPU and GPU for gaming or other tasks, then resume exactly where you left off.
- 💤 **System Sleep Prevention**: Vortex prevents Windows from going to sleep while an upscale job is running, and automatically restores normal sleep behavior once completed.
- 🎵 **Lossless Audio Handling**: Copies original multi-channel Dolby Digital/DTS tracks losslessly, or transcodes them to highly-compatible AAC stereo.

---

## Quick Start Instructions

### Step 1: Place Your Videos
Place your ripped DVD files (`.vob`, `.mkv`, `.mp4`, etc.) into the **`input/`** folder inside this directory.

### Step 2: Launch the App
Double-click the **`run.bat`** file in the root folder.
*On the first run, Vortex will automatically create an isolated Python virtual environment, download the necessary static binaries (`ffmpeg.exe`, `ffprobe.exe`, `realesrgan-ncnn-vulkan.exe` and its AI models) directly from their official sources, and open the web dashboard in your default browser.*

### Step 3: Run a Frame Preview
1. Select your video from the dropdown menu on the left.
2. Click **Generate Quality Preview**.
3. Once processed, click the **Before / After Preview** tab on the right and drag the slider to verify the upscaling quality.

### Step 4: Start Upscaling
1. Select your desired settings (e.g., **1080p Super** or **Fluid 60fps**).
2. Click **Start Upscale Process**.
3. Watch the progress ring, speed (FPS), elapsed time, ETA, and live FFmpeg terminal outputs in real-time.
4. When finished, find your upscaled MP4 video in the **`output/`** folder!

---

## Detailed Settings Guide

### 1. Quality Presets
- **1080p Super (Recommended)**: Upscales video to 1080p, deinterlaces to the original framerate (29.97/25 FPS), losslessly copies audio, and uses the high-fidelity General Video model.
- **Fluid 60fps**: Upscales to 1080p and uses double-framerate deinterlacing (59.94/50 FPS) to produce ultra-fluid motion playback.
- **720p Fast**: Downscales the AI upscale to 720p for faster processing speeds while maintaining sharp image quality.

### 2. AI Models
- **Real-ESRGAN x4+**: The general deep-learning model. Excellent for live-action movies, TV series, home videos, and film.
- **Real-ESRGAN x4+ Anime**: A specialized model with customized edge-detection. Best for animated films, cartoons, and hand-drawn anime.

### 3. Aspect Ratio Handling
DVDs have storage dimensions of 720x480 but display at either 4:3 (fullscreen) or 16:9 (widescreen). Vortex handles this automatically:
- **Auto (Recommended)**: Detects whether your DVD is widescreen or fullscreen, upscaling widescreen to **1920x1080 (16:9)** and fullscreen to **1440x1080 (4:3)** so characters don't look stretched.
- **Force 16:9**: Stretches the output to a full 16:9 widescreen frame.
- **Force 4:3**: Formats the output as a standard 4:3 frame.

---

## Folder Structure

- `/app` - Core FastAPI backend server, process manager, and bootstrapper.
- `/bin` - Extracted FFmpeg and Real-ESRGAN executable binaries.
- `/input` - Put your source VOB or MKV files here.
- `/output` - Your upscaled progressive MP4 videos will be saved here.
- `/web` - Beautiful glassmorphism browser user interface.
- `run.bat` - Universal double-click Windows launcher.
