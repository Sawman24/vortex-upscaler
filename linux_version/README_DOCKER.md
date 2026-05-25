# Running Vortex inside Docker (Ubuntu Server)

Running Vortex in a Docker container is the absolute **gold-standard** for home server deployments. It isolates the application, pre-bundles all FFmpeg/Vulkan/Python dependencies inside the image, and uses **NVIDIA GPU Passthrough** to tap directly into your **Tesla V100 SXM2** GPU's massive power.

---

## 🛠️ Step-by-Step Setup Guide

### Step 1: Install Docker on Ubuntu
If Docker is not already installed on your server, connect via SSH and run:

```bash
sudo apt update
sudo apt install -y docker.io docker-compose-v2
sudo systemctl enable --now docker
```

---

### Step 2: Install the NVIDIA Container Toolkit
To allow your Docker container to access the **NVIDIA V100 GPU** and run Vulkan/CUDA models inside the container, you must install the official **NVIDIA Container Toolkit**:

1. **Configure the package repository**:
   ```bash
   curl -fsSL https://nvidia.github.io/libnvidia-container/gpgkey | sudo gpg --dearmor -o /usr/share/keyrings/nvidia-container-toolkit-keyring.gpg
   
   curl -s -L https://nvidia.github.io/libnvidia-container/stable/deb/nvidia-container-toolkit.list | \
     sed 's#deb https://#deb [signed-by=/usr/share/keyrings/nvidia-container-toolkit-keyring.gpg] https://#g' | \
     sudo tee /etc/apt/sources.list.d/nvidia-container-toolkit.list
   ```

2. **Install the toolkit**:
   ```bash
   sudo apt-get update
   sudo apt-get install -y nvidia-container-toolkit
   ```

3. **Restart the Docker daemon** to apply changes:
   ```bash
   sudo systemctl restart docker
   ```

---

### Step 3: Configure Your Drive Volume Maps
1. Open the **`docker-compose.yml`** file in your editor:
   ```bash
   nano docker-compose-v2.yml # or nano docker-compose.yml
   ```
2. Locate the `volumes:` section:
   ```yaml
   volumes:
     - /mnt/hdd_source:/input
     - /mnt/hdd_upscaled:/output
     - /home/yourusername/vortex_temp:/temp
   ```
3. **Change only the paths on the left side of the colon (`:`)** to point to your server's actual drive mounts. Keep the folders on the right side as `/input`, `/output`, and `/temp`!
   - *Example:* If your raw movies HDD is at `/media/movies_in` and your target HDD is at `/media/movies_out`, change them to:
     ```yaml
     - /media/movies_in:/input
     - /media/movies_out:/output
     - /home/ubuntu/vortex_temp:/temp
     ```
4. Save and exit (`Ctrl+O` then `Enter`, then `Ctrl+X`).

---

### Step 4: Build and Start the Container!
Build the Docker image and start the container in detached background daemon mode:

```bash
docker compose up -d --build
```

Docker will:
1. Fetch the clean Ubuntu base image.
2. Auto-install Python, pip, FFmpeg, and Vulkan system libraries.
3. Download the official **Linux Real-ESRGAN Vulkan portable binary**.
4. Configure Vulkan passthrough capabilities for your Tesla V100 SXM2.
5. Launch the FastAPI server!

---

### Step 5: Upscale from Windows!
Open any web browser on your Windows PC and go to:
**`http://<your-server-ip>:8000`**

Vortex will scan your source HDD (`/input`), process all temporary frame chunks inside your lightning-fast Server SSD (`/temp`) with zero spinning HDD wear, and save the final completed 1080p progressive MP4 directly on your target HDD (`/output`) as a single, clean, **100% unfragmented file block!**

---

## 📊 Container Management Commands

- **View real-time logs**:
  ```bash
  docker logs -f vortex-upscaler
  ```
- **Stop the upscaler**:
  ```bash
  docker compose down
  ```
- **Restart the server**:
  ```bash
  docker compose restart
  ```

*(Note: Because Vortex processes in **300-frame chunks**, you can safely stop the container at any time! When you spin it up again tomorrow, Vortex will read the SSD temp folder, skip all completed chunks, and instantly resume upscaling exactly where you left off!)*
