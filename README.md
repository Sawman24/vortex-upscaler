# Vortex AI Video Upscaler (Native Windows Desktop Studio)

Vortex is a premium, high-performance **Native Windows Desktop Application** designed to take standard-definition ripped DVD videos (480i NTSC / 576i PAL) and upscale them to stunning, progressive **1080p Full High-Definition** and **4K Ultra HD** video.

Powered by **PySide6 (Qt 6)** and **Real-ESRGAN Vulkan**, Vortex runs with full GPU acceleration on NVIDIA RTX / GTX GPUs without requiring web browsers or local servers.

---

## Key Features

- 🖥️ **100% Native Windows Desktop UI**: High-performance Qt 6 studio interface with dark mode, high-DPI scaling, and responsive hardware-accelerated rendering.
- ⚡ **Zero-Disk-Space Piping**: Streams video frames directly between FFmpeg and the AI model without exploding temporary disk space.
- 🔍 **Interactive Frame Comparison**: Drag an interactive split-screen comparison slider with real-time zooming and panning to inspect original vs. AI-upscaled details.
- 📋 **Batch Processing Queue**: Queue multiple video files with independent presets and process them sequentially.
- 🏃 **Fluid 60fps Mode**: Advanced deinterlacing profile (`BWDIF`) that doubles framerate (e.g. 29.97fps ➔ 59.94fps) for silky-smooth motion.
- ⏸️ **Safe Pause & Resume**: Pause the upscaler at any time to free GPU/CPU for gaming or other tasks, then resume on the fly.
- 💤 **Windows Sleep Prevention**: Automatically prevents Windows from entering sleep during an active upscale job.
- 🎬 **Integrated Output Gallery**: Preview and launch upscaled videos directly in your default media player or reveal them in Windows Explorer.

---

## Quick Start Instructions

1. **Launch the App**: Double-click `run.bat` in the root folder.
   *On first launch, dependencies (`PySide6`, `psutil`, `Pillow`, `ffmpeg.exe`, `realesrgan-ncnn-vulkan.exe`, and AI model weights) are automatically verified and bootstrapped.*
2. **Select Video**: Drag & drop any video file (`.vob`, `.mkv`, `.mp4`, `.avi`, `.mov`) into the app or click **Browse...**.
3. **Preview Quality**: Click **Generate Quality Preview** to inspect a side-by-side comparison.
4. **Start Upscaling**: Choose your preset (**1080p Super**, **Fluid 60fps**, **720p Fast**, or **4K**) and click **Start Upscale Process**!

