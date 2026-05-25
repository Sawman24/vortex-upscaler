import os
import re
import sys
import time
import ctypes
import psutil
import shutil
import threading
import subprocess

WORKSPACE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BIN_DIR = os.path.join(WORKSPACE_DIR, "bin")
TEMP_DIR = os.path.join(WORKSPACE_DIR, "temp")

class UpscaleJob:
    def __init__(self, input_file, output_file, settings):
        self.input_file = input_file
        self.output_file = output_file
        self.settings = settings
        
        # Paths to executables
        self.ffmpeg_path = os.path.join(BIN_DIR, "ffmpeg.exe")
        self.ffprobe_path = os.path.join(BIN_DIR, "ffprobe.exe")
        self.realesrgan_path = os.path.join(BIN_DIR, "realesrgan-ncnn-vulkan.exe")
        
        # State tracking
        self.status = "idle"  # idle, running, paused, completed, failed, canceled
        self.progress = 0.0  # 0.0 to 100.0
        self.current_frame = 0
        self.total_frames = 0
        self.fps = 0.0
        self.elapsed_time = 0.0
        self.eta = 0.0
        self.error_message = ""
        self.logs = []
        
        # Process and thread control
        self.process = None
        self.thread = None
        self.start_time = None
        self.pause_start_time = None
        self.total_paused_duration = 0.0
        self._stop_event = threading.Event()
        
        # Chunk settings
        self.chunk_size = 300  # 10 seconds of 30fps video
        
    def get_metadata(self):
        """Analyze the input file to gather metadata for scaling and frame count."""
        if not os.path.exists(self.ffprobe_path):
            raise FileNotFoundError("ffprobe.exe not found. Please run bootstrapper.")
            
        # Get duration
        cmd_dur = [self.ffprobe_path, "-v", "error", "-select_streams", "v:0", "-show_entries", "format=duration", "-of", "csv=p=0", self.input_file]
        # Get frame rate
        cmd_fps = [self.ffprobe_path, "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=r_frame_rate", "-of", "csv=p=0", self.input_file]
        # Get width & height
        cmd_res = [self.ffprobe_path, "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=width,height", "-of", "csv=p=0", self.input_file]
        
        try:
            dur_str = subprocess.check_output(cmd_dur, text=True, shell=True).strip()
            fps_str = subprocess.check_output(cmd_fps, text=True, shell=True).strip()
            res_str = subprocess.check_output(cmd_res, text=True, shell=True).strip()
            
            # Bulletproof: split by newline and take the first line to handle multi-stream Matroska attachments
            dur_str = dur_str.split("\n")[0].strip().replace(",", "")
            fps_str = fps_str.split("\n")[0].strip().replace(",", "")
            res_str = res_str.split("\n")[0].strip().replace(" ", "")
            
            duration = float(dur_str) if dur_str else 0.0
            
            if "/" in fps_str:
                num, den = map(float, fps_str.split("/"))
                framerate = num / den if den != 0 else 29.97
            else:
                framerate = float(fps_str) if fps_str else 29.97
                
            if "," in res_str:
                w_str, h_str = res_str.split(",")[:2] # Limit unpack to first 2 parameters
                width = int(w_str)
                height = int(h_str)
            else:
                width, height = 720, 480
            
            # Estimate total frames
            total_frames = int(duration * framerate)
            
            # Also try to get exact nb_frames
            cmd_frames = [self.ffprobe_path, "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=nb_frames", "-of", "csv=p=0", self.input_file]
            frames_str = subprocess.check_output(cmd_frames, text=True, shell=True).strip()
            frames_str = frames_str.split("\n")[0].strip().replace(",", "")
            if frames_str and frames_str.isdigit():
                total_frames = int(frames_str)
                
            return {
                "duration": duration,
                "framerate": framerate,
                "width": width,
                "height": height,
                "total_frames": total_frames
            }
        except Exception as e:
            self.log(f"[-] Warning: Failed to extract precise metadata: {e}. Using NTSC DVD defaults.")
            return {
                "duration": 0.0,
                "framerate": 29.97,
                "width": 720,
                "height": 480,
                "total_frames": 100000 # Dummy fallback
            }

    def log(self, text):
        """Append log line and truncate log history to prevent memory leak."""
        timestamp = time.strftime("[%H:%M:%S]")
        log_line = f"{timestamp} {text}"
        self.logs.append(log_line)
        if len(self.logs) > 1000:
            self.logs = self.logs[-1000:]
        print(log_line)

    def prevent_sleep(self):
        """Prevent Windows from putting the computer to sleep during upscaling."""
        try:
            ctypes.windll.kernel32.SetThreadExecutionState(0x80000000 | 0x00000001)
            self.log("[*] Sleep prevention activated.")
        except Exception as e:
            self.log(f"[-] Failed to set thread execution state: {e}")

    def restore_sleep(self):
        """Restore normal Windows sleep settings."""
        try:
            ctypes.windll.kernel32.SetThreadExecutionState(0x80000000)
            self.log("[*] Sleep prevention deactivated.")
        except Exception as e:
            self.log(f"[-] Failed to restore thread execution state: {e}")

    def start(self):
        """Start the upscaling job in a background thread."""
        if self.status in ["running", "paused"]:
            return False
            
        self.status = "running"
        self.progress = 0.0
        self.current_frame = 0
        self.fps = 0.0
        self.elapsed_time = 0.0
        self.eta = 0.0
        self.total_paused_duration = 0.0
        self.logs = []
        
        self._stop_event.clear()
        self.thread = threading.Thread(target=self._run_chunk_pipeline)
        self.thread.daemon = True
        self.thread.start()
        return True

    def pause(self):
        """Suspend the subprocess tree to pause GPU/CPU usage."""
        if self.status != "running" or not self.process:
            return False
            
        self.log("[*] Pausing upscale job...")
        try:
            self.pause_start_time = time.time()
            parent = psutil.Process(self.process.pid)
            for child in parent.children(recursive=True):
                child.suspend()
            parent.suspend()
            
            self.status = "paused"
            self.log("[+] Upscale job successfully paused.")
            return True
        except Exception as e:
            self.log(f"[-] Error pausing process: {e}")
            return False

    def resume(self):
        """Resume the suspended subprocess tree."""
        if self.status != "paused" or not self.process:
            return False
            
        self.log("[*] Resuming upscale job...")
        try:
            if self.pause_start_time:
                self.total_paused_duration += time.time() - self.pause_start_time
                self.pause_start_time = None
                
            parent = psutil.Process(self.process.pid)
            parent.resume()
            for child in parent.children(recursive=True):
                child.resume()
                
            self.status = "running"
            self.log("[+] Upscale job successfully resumed.")
            return True
        except Exception as e:
            self.log(f"[-] Error resuming process: {e}")
            return False

    def stop(self):
        """Terminate the active pipeline completely."""
        if self.status not in ["running", "paused"]:
            return False
            
        self.log("[*] Stopping upscale job...")
        self.status = "canceled"
        self._stop_event.set()
        
        try:
            if self.pause_start_time:
                parent_process = psutil.Process(self.process.pid)
                parent_process.resume()
                for child in parent_process.children(recursive=True):
                    child.resume()
        except Exception:
            pass
            
        try:
            if self.process:
                parent = psutil.Process(self.process.pid)
                for child in parent.children(recursive=True):
                    child.kill()
                parent.kill()
        except Exception as e:
            self.log(f"[-] Error killing processes: {e}")
            
        self.restore_sleep()
        self.log("[-] Upscale job stopped by user.")
        return True

    def _run_chunk_pipeline(self):
        self.prevent_sleep()
        self.start_time = time.time()
        
        # Temp paths for chunk processing
        frames_dir = os.path.join(TEMP_DIR, "frames")
        upscaled_dir = os.path.join(TEMP_DIR, "upscaled")
        chunks_dir = os.path.join(TEMP_DIR, "chunks")
        
        try:
            # 1. Analyze video metadata
            self.log(f"[*] Analyzing video file: {self.input_file}")
            meta = self.get_metadata()
            
            # Check if double framerate is requested
            double_fps = self.settings.get("framerate_mode", "standard") == "fluid"
            original_fps = meta["framerate"]
            
            if double_fps:
                self.total_frames = meta["total_frames"] * 2
                deinterlace_filter = "bwdif=mode=1"
                target_fps = original_fps * 2
                self.log(f"[*] Fluid Mode (Double FPS) enabled. Target framerate: {target_fps:.2f} FPS. Total frames: {self.total_frames}")
            else:
                self.total_frames = meta["total_frames"]
                deinterlace_filter = "bwdif=mode=0"
                target_fps = original_fps
                self.log(f"[*] Standard Framerate Mode enabled. Target framerate: {target_fps:.2f} FPS. Total frames: {self.total_frames}")
                
            # Define target scaling dimensions
            target_res = self.settings.get("resolution", "1080p")
            if target_res == "720p":
                w, h = 1280, 720
            elif target_res == "4K":
                w, h = 3840, 2160
            else:  # 1080p default
                aspect = self.settings.get("aspect_ratio", "auto")
                original_aspect = meta["width"] / meta["height"] if meta["height"] > 0 else 1.5
                is_16_9 = aspect == "16:9" or (aspect == "auto" and original_aspect > 1.4)
                
                if is_16_9:
                    w, h = 1920, 1080
                    self.log("[*] Scaling target: 1920x1080 (16:9 Widescreen)")
                else:
                    w, h = 1440, 1080
                    self.log("[*] Scaling target: 1440x1080 (4:3 Standard)")
            
            # Model & settings
            model = self.settings.get("model", "realesrgan-x4plus")
            
            # Clean and prepare local chunk dirs
            os.makedirs(frames_dir, exist_ok=True)
            os.makedirs(upscaled_dir, exist_ok=True)
            os.makedirs(chunks_dir, exist_ok=True)
            
            # Calculate total chunks
            total_chunks = (self.total_frames + self.chunk_size - 1) // self.chunk_size
            self.log(f"[*] Processing divided into {total_chunks} chunks ({self.chunk_size} frames each).")
            
            # CHUNK PROCESSING LOOP
            for i in range(total_chunks):
                if self._stop_event.is_set():
                    break
                    
                # Pause block
                while self.status == "paused":
                    time.sleep(0.5)
                    if self._stop_event.is_set():
                        break
                if self._stop_event.is_set():
                    break
                    
                chunk_file = os.path.join(chunks_dir, f"chunk_{i}.mp4")
                
                # Check for Resume: Skip if chunk file already exists
                if os.path.exists(chunk_file) and os.path.getsize(chunk_file) > 1000:
                    self.log(f"[+] Chunk {i+1}/{total_chunks} already processed (Skipping - Resume Active).")
                    self.current_frame = min(self.total_frames, (i + 1) * self.chunk_size)
                    self.progress = min(99.9, (self.current_frame / self.total_frames) * 100.0)
                    continue
                    
                self.log(f"[*] Processing Chunk {i+1}/{total_chunks}...")
                
                # Clean frame temp folders
                shutil.rmtree(frames_dir, ignore_errors=True)
                shutil.rmtree(upscaled_dir, ignore_errors=True)
                os.makedirs(frames_dir, exist_ok=True)
                os.makedirs(upscaled_dir, exist_ok=True)
                
                # Start frame index of the current chunk relative to the TARGET framerate
                start_frame = i * self.chunk_size
                # Convert start frame to source seconds (if double FPS, seeking uses original FPS seconds)
                source_start_seconds = start_frame / target_fps
                
                # Extract frames for this chunk
                cmd_extract = (
                    f'"{self.ffmpeg_path}" -hide_banner -y -ss {source_start_seconds:.6f} -i "{self.input_file}" '
                    f'-vframes {self.chunk_size} -vf "{deinterlace_filter}" "{frames_dir}/frame_%06d.png"'
                )
                
                self.log(f"    [1/3] Extracting deinterlaced frames...")
                subprocess.check_call(cmd_extract, shell=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                
                extracted_count = len(os.listdir(frames_dir))
                if extracted_count == 0:
                    self.log(f"[-] Chunk {i+1} extraction yielded 0 frames. Reached end of video stream.")
                    break
                    
                # Run AI 4x upscale on the directory on the RTX 3050 GPU
                cmd_upscale = f'"{self.realesrgan_path}" -i "{frames_dir}" -o "{upscaled_dir}" -n {model} -s 4'
                self.log(f"    [2/3] Running AI model on GPU ({extracted_count} frames)...")
                
                # Run as subprocess to track status and handle Pause/Resume/Termination
                self.process = subprocess.Popen(
                    cmd_upscale,
                    shell=True,
                    stdout=subprocess.PIPE,
                    stderr=subprocess.STDOUT,
                    text=True,
                    bufsize=1
                )
                
                # Monotonically track progress by counting successfully upscaled files on disk
                while self.process.poll() is None:
                    if self._stop_event.is_set():
                        break
                    
                    # Read lines to prevent stdout pipe buffer overflow
                    line = self.process.stdout.readline()
                    
                    try:
                        # Count how many upscaled files are written to disk
                        upscaled_count = len(os.listdir(upscaled_dir))
                        self.current_frame = start_frame + upscaled_count
                        
                        if self.total_frames > 0:
                            self.progress = min(99.9, (self.current_frame / self.total_frames) * 100.0)
                            
                        # Calculate speed and ETA
                        actual_dur = time.time() - self.start_time - self.total_paused_duration
                        self.elapsed_time = actual_dur
                        if actual_dur > 0 and self.current_frame > 0:
                            self.fps = self.current_frame / actual_dur
                            self.eta = (self.total_frames - self.current_frame) / self.fps
                    except Exception:
                        pass
                            
                exit_code = self.process.wait()
                self.process = None
                
                if self._stop_event.is_set():
                    break
                    
                if exit_code != 0:
                    raise Exception(f"Real-ESRGAN Vulkan model failed during chunk {i} with code: {exit_code}")
                    
                # Encode upscaled PNG frames to local chunk video
                cmd_encode = (
                    f'"{self.ffmpeg_path}" -hide_banner -y -f image2 -framerate {target_fps:.6f} '
                    f'-i "{upscaled_dir}/frame_%06d.png" -vf "scale={w}:{h}:flags=lanczos,format=yuv420p" '
                    f'-c:v libx264 -crf 18 -preset medium "{chunk_file}"'
                )
                self.log(f"    [3/3] Encoding progressive video chunk...")
                subprocess.check_call(cmd_encode, shell=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                
                # Delete temporary frame PNG directories to save disk space
                shutil.rmtree(frames_dir, ignore_errors=True)
                shutil.rmtree(upscaled_dir, ignore_errors=True)
                
                # Update precise chunk end progress
                self.current_frame = start_frame + extracted_count
                if self.total_frames > 0:
                    self.progress = min(99.9, (self.current_frame / self.total_frames) * 100.0)
                
                # Speed stats
                actual_dur = time.time() - self.start_time - self.total_paused_duration
                self.elapsed_time = actual_dur
                if actual_dur > 0:
                    self.fps = self.current_frame / actual_dur
                    self.eta = (self.total_frames - self.current_frame) / self.fps
                    
                self.log(f"[+] Chunk {i+1}/{total_chunks} completed successfully.")
                
            # END LOOP - Check if canceled
            if self._stop_event.is_set():
                self.status = "canceled"
                self.restore_sleep()
                return
                
            # 2. CONCATENATE ALL CHUNKS AND LOSSLESSLY MERGE ORIGINAL AUDIO
            self.log("[*] Upscaling phases complete. Concatenating video chunks...")
            
            # Generate the file list for FFmpeg concat demuxer
            concat_list = os.path.join(TEMP_DIR, "concat_list.txt")
            with open(concat_list, "w", encoding="utf-8") as f:
                for j in range(total_chunks):
                    chunk_path = os.path.join(chunks_dir, f"chunk_{j}.mp4")
                    escaped_path = chunk_path.replace("\\", "/")
                    f.write(f"file '{escaped_path}'\n")
                    
            # Set Audio handling
            audio_mode = self.settings.get("audio_mode", "copy")
            if audio_mode == "aac":
                audio_args = "-c:a aac -b:a 192k"
                self.log("[*] Audio: Re-encoding original audio tracks to stereo AAC...")
            else:
                audio_args = "-c:a copy"
                self.log("[*] Audio: Losslessly mapping original Dolby/DTS tracks...")
                
            # Final merge pipeline command
            cmd_merge = (
                f'"{self.ffmpeg_path}" -hide_banner -y -f concat -safe 0 -i "{concat_list}" -i "{self.input_file}" '
                f'-map 0:v -map 1:a? {audio_args} -c:v copy -y "{self.output_file}"'
            )
            
            self.log(f"[*] Merging pipeline command:\n    {cmd_merge}")
            subprocess.check_call(cmd_merge, shell=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            
            # Verify output
            if os.path.exists(self.output_file) and os.path.getsize(self.output_file) > 1000:
                self.progress = 100.0
                self.status = "completed"
                self.eta = 0.0
                self.log("[+] SUCCESS! Full video upscale process completed!")
                self.log(f"[+] Output file saved to: {self.output_file}")
                
                # Cleanup temp directories entirely
                self.log("[*] Cleaning up temporary workspace files...")
                shutil.rmtree(TEMP_DIR, ignore_errors=True)
                os.makedirs(TEMP_DIR, exist_ok=True)
                self.log("[+] Temporary workspace files successfully cleaned.")
            else:
                raise Exception("Concatenated output file is empty or missing.")
                
        except Exception as e:
            self.status = "failed"
            self.error_message = str(e)
            self.log(f"[-] Exception in upscaler thread: {e}")
        finally:
            self.restore_sleep()
            
    def get_status_dict(self):
        """Returns a snapshot of the current job state for API responses."""
        return {
            "status": self.status,
            "progress": round(self.progress, 1),
            "current_frame": self.current_frame,
            "total_frames": self.total_frames,
            "fps": round(self.fps, 2),
            "elapsed_time": int(self.elapsed_time),
            "eta": int(self.eta),
            "error_message": self.error_message,
            "logs": self.logs[-50:]
        }
