import os
import sys
import shutil
import zipfile
import urllib.request
import subprocess

WORKSPACE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BIN_DIR = os.path.join(WORKSPACE_DIR, "bin")
TEMP_DIR = os.path.join(WORKSPACE_DIR, "temp_downloads")

# Official Ubuntu Linux precompiled Real-ESRGAN Vulkan zip
REALESRGAN_LINUX_URL = "https://github.com/xinntao/Real-ESRGAN/releases/download/v0.2.5.0/realesrgan-ncnn-vulkan-20220424-ubuntu.zip"

def ensure_folders():
    """Create essential folders."""
    os.makedirs(BIN_DIR, exist_ok=True)
    os.makedirs(TEMP_DIR, exist_ok=True)
    os.makedirs(os.path.join(WORKSPACE_DIR, "input"), exist_ok=True)
    os.makedirs(os.path.join(WORKSPACE_DIR, "output"), exist_ok=True)

def install_dependencies():
    """Ensure required Python packages are installed in the Linux virtual environment."""
    required = ["fastapi", "uvicorn", "psutil"]
    missing = []
    for pkg in required:
        try:
            __import__(pkg)
        except ImportError:
            missing.append(pkg)
            
    if missing:
        print(f"[*] Missing Python packages: {', '.join(missing)}. Installing via pip...")
        try:
            subprocess.check_call([sys.executable, "-m", "pip", "install", *missing])
            print("[+] Python packages installed successfully!")
        except Exception as e:
            print(f"[-] Failed to install Python dependencies: {e}")
            sys.exit(1)
    else:
        print("[+] Python packages are already satisfied.")

def check_system_ffmpeg():
    """On Linux, we check if ffmpeg and ffprobe are installed globally on the system (standard practice)."""
    ffmpeg_ok = shutil.which("ffmpeg") is not None
    ffprobe_ok = shutil.which("ffprobe") is not None
    
    if not ffmpeg_ok or not ffprobe_ok:
        print("\n" + "=" * 60)
        print("[-] ERROR: FFmpeg or FFprobe is NOT installed on this Linux system.")
        print("    Please install them via your package manager first:")
        print("    👉 Run: sudo apt update && sudo apt install -y ffmpeg")
        print("=" * 60 + "\n")
        return False
        
    print("[+] System FFmpeg and FFprobe are available.")
    return True

def download_with_progress(url, dest_path, description):
    """Download a file with console progress bar."""
    print(f"[*] Downloading {description}...")
    
    def report_hook(block_num, block_size, total_size):
        read_so_far = block_num * block_size
        if total_size > 0:
            percent = min(100, int(read_so_far * 100 / total_size))
            size_mb = total_size / (1024 * 1024)
            read_mb = read_so_far / (1024 * 1024)
            bar_length = 30
            filled_length = int(bar_length * percent // 100)
            bar = '=' * filled_length + '-' * (bar_length - filled_length)
            sys.stdout.write(f"\r    [{bar}] {percent}% ({read_mb:.1f}/{size_mb:.1f} MB)")
            sys.stdout.flush()
        else:
            sys.stdout.write(f"\r    Downloaded {read_so_far / (1024 * 1024):.1f} MB")
            sys.stdout.flush()

    try:
        req = urllib.request.Request(
            url, 
            headers={'User-Agent': 'Mozilla/5.0 (X11; Ubuntu; Linux x86_64)'}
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

def bootstrap_realesrgan():
    """Download and configure Linux-native Real-ESRGAN Vulkan engine."""
    exe_path = os.path.join(BIN_DIR, "realesrgan-ncnn-vulkan")
    models_dir = os.path.join(BIN_DIR, "models")
    
    if os.path.exists(exe_path) and os.path.exists(models_dir) and len(os.listdir(models_dir)) > 0:
        print("[+] Real-ESRGAN Vulkan Linux binary is already installed in bin/")
        # Ensure executable flag is set (crucial if files are copied)
        os.chmod(exe_path, 0o755)
        return True
        
    zip_dest = os.path.join(TEMP_DIR, "realesrgan_linux.zip")
    try:
        download_with_progress(REALESRGAN_LINUX_URL, zip_dest, "Real-ESRGAN Vulkan (Linux)")
        print("[*] Extracting Real-ESRGAN Vulkan (Linux)...")
        
        extract_tmp = os.path.join(TEMP_DIR, "realesrgan_extract")
        os.makedirs(extract_tmp, exist_ok=True)
        
        with zipfile.ZipFile(zip_dest, 'r') as zip_ref:
            zip_ref.extractall(extract_tmp)
            
        # Locate the directory containing the Linux executable
        exe_src = None
        for root, dirs, files in os.walk(extract_tmp):
            if "realesrgan-ncnn-vulkan" in files:
                exe_src = root
                break
                
        if exe_src:
            print(f"    Moving Real-ESRGAN files to bin/...")
            for item in os.listdir(exe_src):
                s = os.path.join(exe_src, item)
                d = os.path.join(BIN_DIR, item)
                if os.path.isdir(s):
                    if os.path.exists(d):
                        shutil.rmtree(d)
                    shutil.copytree(s, d)
                else:
                    shutil.copy2(s, d)
                    
            # Set executable permissions (chmod +x)
            print("    Setting executable permissions (chmod +x)...")
            os.chmod(exe_path, 0o755)
            
            print("[+] Real-ESRGAN Linux bootstrapper succeeded!")
            return True
        else:
            raise FileNotFoundError("Could not find realesrgan-ncnn-vulkan in extracted Linux archive.")
    except Exception as e:
        print(f"[-] Real-ESRGAN Linux bootstrap failed: {e}")
        return False
    finally:
        if os.path.exists(extract_tmp):
            shutil.rmtree(extract_tmp, ignore_errors=True)

def cleanup():
    """Delete downloaded temporary zip files."""
    if os.path.exists(TEMP_DIR):
        print("[*] Cleaning up temporary download files...")
        shutil.rmtree(TEMP_DIR, ignore_errors=True)
        print("[+] Cleanup complete.")

def run_bootstrap():
    """Main Linux bootstrapping entry point."""
    print("=" * 60)
    print("       VORTEX UPSCALER LINUX SERVER BOOTSTRAPPER")
    print("=" * 60)
    ensure_folders()
    install_dependencies()
    
    ffmpeg_ok = check_system_ffmpeg()
    realesrgan_ok = bootstrap_realesrgan()
    
    cleanup()
    
    if ffmpeg_ok and realesrgan_ok:
        print("\n[+] Success! All Linux dependencies and AI binaries are ready.")
        print("=" * 60)
        return True
    else:
        print("\n[-] Error: Failed to bootstrap Linux environment.")
        print("    Make sure FFmpeg is installed globally on your Ubuntu Server.")
        print("=" * 60)
        return False

if __name__ == "__main__":
    run_bootstrap()
