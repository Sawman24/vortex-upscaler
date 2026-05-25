import os
import sys
import json
import shutil
import uvicorn
import socket
import subprocess
from fastapi import FastAPI, HTTPException, BackgroundTasks
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse, JSONResponse
from pydantic import BaseModel

# Add current dir to path to import local modules
sys.path.append(os.path.dirname(os.path.abspath(__file__)))
from upscaler import UpscaleJob

# Initialize folders & config
WORKSPACE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BIN_DIR = os.path.join(WORKSPACE_DIR, "bin")

CONFIG_FILE = os.path.join(WORKSPACE_DIR, "config.json")
input_setting = "input"
output_setting = "output"
temp_setting = "temp"

if os.path.exists(CONFIG_FILE):
    try:
        with open(CONFIG_FILE, "r") as f:
            cfg = json.load(f)
            input_setting = cfg.get("input_dir", "input")
            output_setting = cfg.get("output_dir", "output")
            temp_setting = cfg.get("temp_dir", "temp")
    except Exception:
        pass

def resolve_path(p):
    if os.path.isabs(p):
        return p
    return os.path.abspath(os.path.join(WORKSPACE_DIR, p))

INPUT_DIR = resolve_path(input_setting)
OUTPUT_DIR = resolve_path(output_setting)
TEMP_DIR = resolve_path(temp_setting)
CACHE_FILE = os.path.join(INPUT_DIR, ".metadata_cache.json")

os.makedirs(INPUT_DIR, exist_ok=True)
os.makedirs(OUTPUT_DIR, exist_ok=True)
os.makedirs(TEMP_DIR, exist_ok=True)

app = FastAPI(title="Vortex AI Video Upscaler Linux API")

active_job = None
metadata_cache = {}

# Load metadata cache
if os.path.exists(CACHE_FILE):
    try:
        with open(CACHE_FILE, "r") as f:
            metadata_cache = json.load(f)
    except Exception:
        metadata_cache = {}

def save_metadata_cache():
    try:
        with open(CACHE_FILE, "w") as f:
            json.dump(metadata_cache, f, indent=4)
    except Exception:
        pass

# Request models
class UpscaleRequest(BaseModel):
    filename: str
    model: str = "realesr-animevideov3"
    resolution: str = "1080p"
    framerate_mode: str = "standard"  # standard, fluid
    aspect_ratio: str = "auto"  # auto, 16:9, 4:3
    audio_mode: str = "copy"  # copy, aac

class PreviewRequest(BaseModel):
    filename: str
    model: str = "realesr-animevideov3"

@app.get("/api/videos")
def get_videos():
    """Scan directories and list video files with metadata."""
    global metadata_cache
    video_exts = (".vob", ".mkv", ".mp4", ".avi", ".mov", ".mpg", ".mpeg")
    
    input_files = []
    if os.path.exists(INPUT_DIR):
        for f in os.listdir(INPUT_DIR):
            if f.lower().endswith(video_exts):
                path = os.path.join(INPUT_DIR, f)
                size_mb = round(os.path.getsize(path) / (1024 * 1024), 1)
                
                meta = metadata_cache.get(f)
                if not meta or meta.get("size_mb") != size_mb:
                    try:
                        job = UpscaleJob(path, "", {})
                        meta = job.get_metadata()
                        meta["size_mb"] = size_mb
                        metadata_cache[f] = meta
                        save_metadata_cache()
                    except Exception:
                        meta = {
                            "duration": 0.0,
                            "framerate": 29.97,
                            "width": 720,
                            "height": 480,
                            "total_frames": 0,
                            "size_mb": size_mb
                        }
                
                input_files.append({
                    "filename": f,
                    "size_mb": size_mb,
                    "width": meta.get("width", 720),
                    "height": meta.get("height", 480),
                    "duration": meta.get("duration", 0.0),
                    "framerate": round(meta.get("framerate", 29.97), 2),
                    "total_frames": meta.get("total_frames", 0)
                })

    output_files = []
    if os.path.exists(OUTPUT_DIR):
        for f in os.listdir(OUTPUT_DIR):
            if f.lower().endswith(video_exts):
                path = os.path.join(OUTPUT_DIR, f)
                size_mb = round(os.path.getsize(path) / (1024 * 1024), 1)
                output_files.append({
                    "filename": f,
                    "size_mb": size_mb,
                    "path": path
                })
                
    return {
        "inputs": input_files,
        "outputs": output_files
    }

@app.post("/api/upscale/start")
def start_upscale(req: UpscaleRequest):
    """Start an upscale job for a video."""
    global active_job
    
    if active_job and active_job.status in ["running", "paused"]:
        raise HTTPException(status_code=400, detail="Another upscale job is currently active.")
        
    input_path = os.path.join(INPUT_DIR, req.filename)
    if not os.path.exists(input_path):
        raise HTTPException(status_code=404, detail="Input file not found.")
        
    base_name, _ = os.path.splitext(req.filename)
    output_filename = f"{base_name}_upscaled_{req.resolution}.mp4"
    output_path = os.path.join(OUTPUT_DIR, output_filename)
    
    settings = {
        "model": req.model,
        "resolution": req.resolution,
        "framerate_mode": req.framerate_mode,
        "aspect_ratio": req.aspect_ratio,
        "audio_mode": req.audio_mode
    }
    
    active_job = UpscaleJob(input_path, output_path, settings)
    success = active_job.start()
    
    if success:
        return {"message": "Upscale process started.", "output_file": output_filename}
    else:
        raise HTTPException(status_code=500, detail="Failed to start upscaling process.")

@app.post("/api/upscale/pause")
def pause_upscale():
    global active_job
    if not active_job:
        raise HTTPException(status_code=404, detail="No active upscale job found.")
    success = active_job.pause()
    if success:
        return {"message": "Upscale paused."}
    else:
        raise HTTPException(status_code=500, detail="Failed to pause upscale.")

@app.post("/api/upscale/resume")
def resume_upscale():
    global active_job
    if not active_job:
        raise HTTPException(status_code=404, detail="No active upscale job found.")
    success = active_job.resume()
    if success:
        return {"message": "Upscale resumed."}
    else:
        raise HTTPException(status_code=500, detail="Failed to resume upscale.")

@app.post("/api/upscale/stop")
def stop_upscale():
    global active_job
    if not active_job:
        raise HTTPException(status_code=404, detail="No active upscale job found.")
    success = active_job.stop()
    if success:
        return {"message": "Upscale stopped."}
    else:
        raise HTTPException(status_code=500, detail="Failed to stop upscale.")

@app.get("/api/upscale/status")
def get_status():
    global active_job
    if not active_job:
        return {"status": "idle", "progress": 0.0}
    return active_job.get_status_dict()

@app.post("/api/preview/generate")
def generate_preview(req: PreviewRequest, background_tasks: BackgroundTasks):
    """Generate a single-frame preview on Linux."""
    input_path = os.path.join(INPUT_DIR, req.filename)
    if not os.path.exists(input_path):
        raise HTTPException(status_code=404, detail="Video file not found.")
        
    ffmpeg_path = "ffmpeg"
    realesrgan_path = os.path.join(BIN_DIR, "realesrgan-ncnn-vulkan")
    
    if not os.path.exists(realesrgan_path):
        raise HTTPException(status_code=500, detail="Vortex Linux binary is missing. Please bootstrap first.")
        
    preview_input = os.path.join(TEMP_DIR, "preview_input.png")
    preview_output = os.path.join(TEMP_DIR, "preview_output.png")
    
    for f in [preview_input, preview_output]:
        if os.path.exists(f):
            try:
                os.remove(f)
            except Exception:
                pass
                
    try:
        # Extract frame
        cmd_extract = f'"{ffmpeg_path}" -hide_banner -y -ss 00:00:10 -i "{input_path}" -vf bwdif -vframes 1 -q:v 2 "{preview_input}"'
        print(f"[*] Extracting preview frame: {cmd_extract}")
        subprocess.check_call(cmd_extract, shell=True)
        
        if not os.path.exists(preview_input):
            cmd_extract_0 = f'"{ffmpeg_path}" -hide_banner -y -ss 00:00:00 -i "{input_path}" -vf bwdif -vframes 1 -q:v 2 "{preview_input}"'
            subprocess.check_call(cmd_extract_0, shell=True)
            
        if not os.path.exists(preview_input):
            raise Exception("FFmpeg failed to extract a frame.")
            
        # Run AI 4x Upscale
        cmd_upscale = f'"{realesrgan_path}" -i "{preview_input}" -o "{preview_output}" -n {req.model} -s 4'
        print(f"[*] AI Upscaling preview frame: {cmd_upscale}")
        subprocess.check_call(cmd_upscale, shell=True)
        
        if not os.path.exists(preview_output):
            raise Exception("Real-ESRGAN failed to upscale the frame.")
            
        return {"status": "success", "message": "Preview frame generated."}
        
    except Exception as e:
        print(f"[-] Preview generation failed: {e}")
        raise HTTPException(status_code=500, detail=f"Failed to generate preview: {str(e)}")

@app.get("/api/preview/input")
def get_preview_input():
    path = os.path.join(TEMP_DIR, "preview_input.png")
    if os.path.exists(path):
        return FileResponse(path, media_type="image/png")
    raise HTTPException(status_code=404, detail="Preview input frame not found.")

@app.get("/api/preview/output")
def get_preview_output():
    path = os.path.join(TEMP_DIR, "preview_output.png")
    if os.path.exists(path):
        return FileResponse(path, media_type="image/png")
    raise HTTPException(status_code=404, detail="Preview output frame not found.")

web_dir = os.path.join(WORKSPACE_DIR, "web")
os.makedirs(web_dir, exist_ok=True)
app.mount("/", StaticFiles(directory=web_dir, html=True), name="web")

def get_server_ip():
    """Utility to fetch the local IP of the server so we can print the network link."""
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        # doesn't even have to be reachable
        s.connect(('10.255.255.255', 1))
        IP = s.getsockname()[0]
    except Exception:
        IP = '127.0.0.1'
    finally:
        s.close()
    return IP

def start_server():
    # Find available port
    import socket
    port = 8000
    while port < 8100:
        s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        try:
            s.bind(("0.0.0.0", port))
            s.close()
            break
        except OSError:
            port += 1
            
    server_ip = get_server_ip()
    
    print("\n" + "=" * 60)
    print("           VORTEX AI VIDEO UPSCALER LINUX SERVER STARTED")
    print("=" * 60)
    print(f"[+] Local Access:    http://localhost:{port}")
    print(f"[+] Network Access:  http://{server_ip}:{port}")
    print("=" * 60 + "\n")
    
    # Start server, bind to 0.0.0.0 for network access
    uvicorn.run("main:app", host="0.0.0.0", port=port, log_level="warning")

if __name__ == "__main__":
    if os.environ.get("DOCKER_ENV") == "true":
        start_server()
    else:
        try:
            from bootstrapper import run_bootstrap
            bootstrap_success = run_bootstrap()
        except ImportError:
            bootstrap_success = False
            
        if bootstrap_success:
            start_server()
        else:
            print("[-] Linux environment setup failed. Cannot start server.")
