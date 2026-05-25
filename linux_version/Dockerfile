FROM ubuntu:22.04

# Prevent interactive prompts during package installation
ENV DEBIAN_FRONTEND=noninteractive

# Install native Linux tools, python, ffmpeg, Vulkan ICD loader, wget, and unzip
RUN apt-get update && apt-get install -y \
    python3 \
    python3-pip \
    ffmpeg \
    libvulkan1 \
    vulkan-tools \
    libglx0 \
    libegl1 \
    libxext6 \
    wget \
    unzip \
    ca-certificates \
    && rm -rf /var/lib/apt/lists/*

# Install python libraries inside the image
RUN pip3 install fastapi uvicorn psutil

# Setup container directory structure
WORKDIR /vortex
RUN mkdir -p bin input output temp app web

# Download, extract and configure official Linux realesrgan-ncnn-vulkan binary
RUN wget -qO /tmp/realesrgan.zip https://github.com/xinntao/Real-ESRGAN/releases/download/v0.2.5.0/realesrgan-ncnn-vulkan-20220424-ubuntu.zip \
    && unzip /tmp/realesrgan.zip -d /tmp/realesrgan_extract \
    && cp -r /tmp/realesrgan_extract/* bin/ \
    && chmod +x bin/realesrgan-ncnn-vulkan \
    && rm -rf /tmp/realesrgan.zip /tmp/realesrgan_extract

# Enable NVIDIA GPU capabilities (Compute, Graphics/Vulkan, Utility) inside Container
ENV NVIDIA_VISIBLE_DEVICES=all
ENV NVIDIA_DRIVER_CAPABILITIES=all,graphics,utility,compute
ENV DOCKER_ENV=true

# Copy application files
COPY app/main.py app/
COPY app/upscaler.py app/
COPY web/ web/

# Copy Docker config mapping
COPY docker_config.json ./config.json

# Expose web port 8000
EXPOSE 8000

# Set entrypoint to run the Python server
CMD ["python3", "app/main.py"]
