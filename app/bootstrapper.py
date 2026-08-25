import os
import sys
import shutil
import zipfile
import urllib.request
import subprocess

WORKSPACE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BIN_DIR = os.path.join(WORKSPACE_DIR, "bin")
TEMP_DIR = os.path.join(WORKSPACE_DIR, "temp_downloads")

# Official download links
FFMPEG_URL = "https://www.gyan.dev/ffmpeg/builds/ffmpeg-release-essentials.zip"
REALESRGAN_URL = "https://github.com/xinntao/Real-ESRGAN/releases/download/v0.2.5.0/realesrgan-ncnn-vulkan-20220424-windows.zip"

def ensure_folders():
    """Create essential folders if they do not exist."""
    os.makedirs(BIN_DIR, exist_ok=True)
    os.makedirs(TEMP_DIR, exist_ok=True)
    os.makedirs(os.path.join(WORKSPACE_DIR, "input"), exist_ok=True)
    os.makedirs(os.path.join(WORKSPACE_DIR, "output"), exist_ok=True)

def install_dependencies():
    """Ensure required Python packages are installed."""
    required = ["PySide6", "psutil", "Pillow", "numpy", "onnxruntime-directml"]
    missing = []
    for pkg in required:
        try:
            __import__(pkg)
        except ImportError:
            missing.append(pkg)
            
    if missing:
        print(f"[*] Missing Python packages: {', '.join(missing)}. Installing...")
        try:
            subprocess.check_call([sys.executable, "-m", "pip", "install", *missing])
            print("[+] Python packages installed successfully!")
        except Exception as e:
            print(f"[-] Failed to install Python dependencies: {e}")
            sys.exit(1)
    else:
        print("[+] Python packages are already satisfied.")

def download_with_progress(url, dest_path, description):
    """Download a file with a visual progress bar in the console."""
    print(f"[*] Downloading {description}...")
    
    def report_hook(block_num, block_size, total_size):
        read_so_far = block_num * block_size
        if total_size > 0:
            percent = min(100, int(read_so_far * 100 / total_size))
            size_mb = total_size / (1024 * 1024)
            read_mb = read_so_far / (1024 * 1024)
            # Simple terminal progress bar
            bar_length = 30
            filled_length = int(bar_length * percent // 100)
            bar = '=' * filled_length + '-' * (bar_length - filled_length)
            sys.stdout.write(f"\r    [{bar}] {percent}% ({read_mb:.1f}/{size_mb:.1f} MB)")
            sys.stdout.flush()
        else:
            sys.stdout.write(f"\r    Downloaded {read_so_far / (1024 * 1024):.1f} MB")
            sys.stdout.flush()

    try:
        # Request headers to bypass basic user-agent blockers
        req = urllib.request.Request(
            url, 
            headers={'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64)'}
        )
        with urllib.request.urlopen(req) as response, open(dest_path, 'wb') as out_file:
            total_size = int(response.info().get('Content-Length', 0))
            block_size = 8192
            block_num = 0
            while True:
                data = response.read(block_size)
                if not data:
                    break
                out_file.write(data)
                block_num += 1
                report_hook(block_num, block_size, total_size)
        sys.stdout.write("\n")
        print(f"[+] Download complete: {description}")
    except Exception as e:
        sys.stdout.write("\n")
        print(f"[-] Failed to download {description}: {e}")
        raise e

def bootstrap_ffmpeg():
    """Ensure ffmpeg and ffprobe are available in the local bin folder."""
    ffmpeg_path = os.path.join(BIN_DIR, "ffmpeg.exe")
    ffprobe_path = os.path.join(BIN_DIR, "ffprobe.exe")
    
    if os.path.exists(ffmpeg_path) and os.path.exists(ffprobe_path):
        print("[+] FFmpeg and FFprobe are already installed in bin/")
        return True
        
    zip_dest = os.path.join(TEMP_DIR, "ffmpeg.zip")
    try:
        download_with_progress(FFMPEG_URL, zip_dest, "FFmpeg Essentials")
        print("[*] Extracting FFmpeg...")
        
        with zipfile.ZipFile(zip_dest, 'r') as zip_ref:
            # Search for ffmpeg.exe and ffprobe.exe inside the zip file
            for file_info in zip_ref.infolist():
                if file_info.filename.endswith("ffmpeg.exe"):
                    print(f"    Extracting {os.path.basename(file_info.filename)} -> bin/")
                    with zip_ref.open(file_info) as source, open(ffmpeg_path, 'wb') as target:
                        shutil.copyfileobj(source, target)
                elif file_info.filename.endswith("ffprobe.exe"):
                    print(f"    Extracting {os.path.basename(file_info.filename)} -> bin/")
                    with zip_ref.open(file_info) as source, open(ffprobe_path, 'wb') as target:
                        shutil.copyfileobj(source, target)
                        
        if os.path.exists(ffmpeg_path) and os.path.exists(ffprobe_path):
            print("[+] FFmpeg bootstrapper succeeded!")
            return True
        else:
            raise FileNotFoundError("Could not extract ffmpeg.exe or ffprobe.exe from zip.")
    except Exception as e:
        print(f"[-] FFmpeg bootstrap failed: {e}")
        return False

def bootstrap_realesrgan():
    """Ensure Real-ESRGAN Vulkan executable and models are available."""
    exe_path = os.path.join(BIN_DIR, "realesrgan-ncnn-vulkan.exe")
    models_dir = os.path.join(BIN_DIR, "models")
    
    if os.path.exists(exe_path) and os.path.exists(models_dir) and len(os.listdir(models_dir)) > 0:
        print("[+] Real-ESRGAN Vulkan is already installed in bin/")
        return True
        
    zip_dest = os.path.join(TEMP_DIR, "realesrgan.zip")
    try:
        download_with_progress(REALESRGAN_URL, zip_dest, "Real-ESRGAN Vulkan")
        print("[*] Extracting Real-ESRGAN Vulkan...")
        
        # Temp extraction folder
        extract_tmp = os.path.join(TEMP_DIR, "realesrgan_extract")
        os.makedirs(extract_tmp, exist_ok=True)
        
        with zipfile.ZipFile(zip_dest, 'r') as zip_ref:
            zip_ref.extractall(extract_tmp)
            
        # Locate the directory containing the exe
        exe_src = None
        for root, dirs, files in os.walk(extract_tmp):
            if "realesrgan-ncnn-vulkan.exe" in files:
                exe_src = root
                break
                
        if exe_src:
            print(f"    Moving Real-ESRGAN files to bin/...")
            # Move the .exe and any .dlls
            for item in os.listdir(exe_src):
                s = os.path.join(exe_src, item)
                d = os.path.join(BIN_DIR, item)
                if os.path.isdir(s):
                    if os.path.exists(d):
                        shutil.rmtree(d)
                    shutil.copytree(s, d)
                else:
                    shutil.copy2(s, d)
            print("[+] Real-ESRGAN bootstrapper succeeded!")
            return True
        else:
            raise FileNotFoundError("Could not find realesrgan-ncnn-vulkan.exe in extracted archive.")
    except Exception as e:
        print(f"[-] Real-ESRGAN bootstrap failed: {e}")
        return False
    finally:
        # Clean up extraction temp
        if os.path.exists(os.path.join(TEMP_DIR, "realesrgan_extract")):
            shutil.rmtree(os.path.join(TEMP_DIR, "realesrgan_extract"), ignore_errors=True)

def bootstrap_onnx_models():
    """Ensure ONNX models for TensorRT / DirectML FP16 RAM streaming are downloaded."""
    models_onnx_dir = os.path.join(BIN_DIR, "models_onnx")
    os.makedirs(models_onnx_dir, exist_ok=True)
    
    models = {
        "realesr-general-x4v3.onnx": "https://huggingface.co/jonathanst29/tinier-upscale-models/resolve/main/realesr-general-x4v3.onnx",
        "realesrgan-x4plus.onnx": "https://huggingface.co/jonathanst29/tinier-upscale-models/resolve/main/realesrgan-x4plus.onnx"
    }
    
    for name, url in models.items():
        dest = os.path.join(models_onnx_dir, name)
        if not os.path.exists(dest) or os.path.getsize(dest) < 1000:
            try:
                download_with_progress(url, dest, f"ONNX Model ({name})")
            except Exception as e:
                print(f"[-] Warning: Failed to download {name}: {e}")
                
    return True

def cleanup():
    """Delete downloaded temporary zip files."""
    if os.path.exists(TEMP_DIR):
        print("[*] Cleaning up temporary download files...")
        shutil.rmtree(TEMP_DIR, ignore_errors=True)
        print("[+] Cleanup complete.")

def run_bootstrap():
    """Main bootstrapping entry point."""
    print("=" * 60)
    print("          AI VIDEO UPSCALER ENVIRONMENT BOOTSTRAPPER")
    print("=" * 60)
    ensure_folders()
    install_dependencies()
    
    ffmpeg_ok = bootstrap_ffmpeg()
    realesrgan_ok = bootstrap_realesrgan()
    onnx_ok = bootstrap_onnx_models()
    
    cleanup()
    
    if ffmpeg_ok and realesrgan_ok:
        print("\n[+] Success! All dependencies and AI binaries are ready.")
        print("=" * 60)
        return True
    else:
        print("\n[-] Error: Failed to bootstrap some tools. Please check details above.")
        print("=" * 60)
        return False

if __name__ == "__main__":
    run_bootstrap()
