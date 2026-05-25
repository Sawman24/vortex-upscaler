# Deploying Vortex via Portainer Stacks

Portainer is the absolute best way to manage Docker containers on a home server. In Portainer, you deploy and manage services using **Compose YAML files (called "Stacks")**.

Since Portainer Web UI works best with pre-compiled images, here is the quick **3-step guide** to build the image once and deploy it directly in your Portainer Stacks!

---

## 🛠️ Step-by-Step Portainer Setup

### Step 1: Build the Image (One-Time Terminal Command)
Connect to your Ubuntu server via SSH, navigate to the `linux_version/` folder, and run this single command to compile and register the image locally:

```bash
docker compose build
```

This runs the Dockerfile, pre-bundles FFmpeg, Python, Vulkan, and the Linux Real-ESRGAN portable binary, and registers the image locally on your server as **`vortex-upscaler:latest`**. You are now completely done with the command line!

---

### Step 2: Add a New Stack in Portainer
1. Open your **Portainer Web UI** in your web browser.
2. Select your Environment (e.g. `local`) ➔ Go to **Stacks** on the left menu.
3. Click **Add stack** in the top-right corner.
4. Name your stack: `vortex-upscaler`.

---

### Step 3: Paste and Configure the Stack YAML
1. Copy the following dedicated Portainer Stack YAML and paste it directly into the Portainer **Web editor**:

```yaml
version: '3.8'

services:
  vortex-upscaler:
    image: vortex-upscaler:latest  # References the image we built in Step 1
    container_name: vortex-upscaler
    restart: unless-stopped
    ports:
      - "8000:8000"
    volumes:
      # Map your host server directories to the container mounts
      # CHANGE ONLY THE PATHS ON THE LEFT SIDE OF THE COLON (:)
      - /mnt/hdd_source:/input
      - /mnt/hdd_upscaled:/output
      - /home/yourusername/vortex_temp:/temp
    deploy:
      resources:
        reservations:
          devices:
            - driver: nvidia
              count: all
              # Passes through your V100 GPU and its Vulkan drivers
              capabilities: [gpu, utility, compute, graphics]
```

2. **Modify the Volume Paths**: Change only the paths on the left side of the colon (`:`) to match your server's actual HDD and SSD mount paths.
   - *Example:* If your raw movies HDD is at `/media/hdd_source` and your target HDD is at `/media/hdd_upscaled`, change the lines to:
     ```yaml
     - /media/hdd_source:/input
     - /media/hdd_upscaled:/output
     - /home/ubuntu/vortex_temp:/temp
     ```
3. Scroll to the bottom of the page and click **Deploy the stack**!

---

## 📊 Managing Vortex in Portainer

Once deployed, you can manage everything directly from the Portainer interface:

- **View Live Logs**: Click the **Logs** icon (the small document symbol) next to the `vortex-upscaler` container. You will see real-time upscaling status, speed (FPS), and progress.
- **Safe Stops/Restarts**: You can click **Stop**, **Start**, or **Restart** at any time. Because Vortex processes in **300-frame chunks**, stopping the container is 100% safe—Vortex will automatically skip completed chunks and resume exactly where you left off when restarted!
- **Access the Dashboard**: Open your Windows browser and navigate to:
  `http://<your-server-ip>:8000`
