import os
import re
import sys
import time
import ctypes
import psutil
import shutil
import queue
import threading
import subprocess
from concurrent.futures import ThreadPoolExecutor, as_completed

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
        
        # Parallel workers setting
        self.parallel_workers = max(1, int(self.settings.get("parallel_workers", 2)))
        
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
        self.thread = None
        self.start_time = None
        self.pause_start_time = None
        self.total_paused_duration = 0.0
        self._stop_event = threading.Event()
        self._pause_event = threading.Event()
        self._pause_event.set()  # set = running, clear = paused
        
        # Active subprocess tracker for multi-worker pause/resume/kill
        self._proc_lock = threading.Lock()
        self._active_procs = set()
        
        # Thread-safe frame progress tracker
        self._frame_lock = threading.Lock()
        self._chunk_progress = {}  # chunk_idx -> current_frames_done
        
        # Chunk settings (1500 frames = ~50s of video, optimal for GPU continuous throughput)
        self.chunk_size = 1500
        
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
            
            # Split by newline to handle multi-stream Matroska attachments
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
                w_str, h_str = res_str.split(",")[:2]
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
                "total_frames": 100000
            }

    def log(self, text):
        """Append log line and truncate log history."""
        timestamp = time.strftime("[%H:%M:%S]")
        log_line = f"{timestamp} {text}"
        with self._frame_lock:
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

    def _register_proc(self, proc):
        with self._proc_lock:
            self._active_procs.add(proc)

    def _unregister_proc(self, proc):
        with self._proc_lock:
            self._active_procs.discard(proc)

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
        self._chunk_progress.clear()
        
        self._stop_event.clear()
        self._pause_event.set()
        
        self.thread = threading.Thread(target=self._run_parallel_chunk_pipeline)
        self.thread.daemon = True
        self.thread.start()
        return True

    def pause(self):
        """Suspend all active worker subprocesses to pause GPU/CPU usage."""
        if self.status != "running":
            return False
            
        self.log("[*] Pausing all parallel worker streams...")
        self._pause_event.clear()
        self.pause_start_time = time.time()
        
        with self._proc_lock:
            for proc in list(self._active_procs):
                try:
                    p = psutil.Process(proc.pid)
                    for child in p.children(recursive=True):
                        child.suspend()
                    p.suspend()
                except Exception:
                    pass
                    
        self.status = "paused"
        self.log("[+] All worker streams successfully paused.")
        return True

    def resume(self):
        """Resume all suspended worker subprocesses."""
        if self.status != "paused":
            return False
            
        self.log("[*] Resuming parallel worker streams...")
        if self.pause_start_time:
            self.total_paused_duration += time.time() - self.pause_start_time
            self.pause_start_time = None
            
        with self._proc_lock:
            for proc in list(self._active_procs):
                try:
                    p = psutil.Process(proc.pid)
                    p.resume()
                    for child in p.children(recursive=True):
                        child.resume()
                except Exception:
                    pass
                    
        self._pause_event.set()
        self.status = "running"
        self.log("[+] All worker streams successfully resumed.")
        return True

    def stop(self):
        """Terminate all active parallel workers completely."""
        if self.status not in ["running", "paused"]:
            return False
            
        self.log("[*] Stopping all parallel workers...")
        self.status = "canceled"
        self._stop_event.set()
        self._pause_event.set()
        
        with self._proc_lock:
            for proc in list(self._active_procs):
                try:
                    p = psutil.Process(proc.pid)
                    try:
                        p.resume()
                        for child in p.children(recursive=True):
                            child.resume()
                    except Exception:
                        pass
                    for child in p.children(recursive=True):
                        child.kill()
                    p.kill()
                except Exception:
                    pass
            self._active_procs.clear()
            
        self.restore_sleep()
        self.log("[-] Upscale job stopped by user.")
        return True

    def _update_aggregate_stats(self):
        """Calculates total completed frames across all workers and updates FPS and ETA."""
        with self._frame_lock:
            total_done = sum(self._chunk_progress.values())
            self.current_frame = min(self.total_frames, total_done)
            if self.total_frames > 0:
                self.progress = min(99.9, (self.current_frame / self.total_frames) * 100.0)
                
            actual_dur = time.time() - self.start_time - self.total_paused_duration
            self.elapsed_time = max(0.0, actual_dur)
            if actual_dur > 0 and self.current_frame > 0:
                self.fps = self.current_frame / actual_dur
                remaining_frames = max(0, self.total_frames - self.current_frame)
                self.eta = remaining_frames / self.fps if self.fps > 0 else 0.0

    def _process_chunk_worker(self, chunk_idx, total_chunks, worker_id, target_fps, deinterlace_filter, w, h, model, chunks_dir):
        """Processes a single chunk within an isolated worker stream."""
        if self._stop_event.is_set():
            return chunk_idx, False
            
        chunk_file = os.path.join(chunks_dir, f"chunk_{chunk_idx}.mp4")
        
        # Resume Check: If chunk video already exists and is valid, skip
        if os.path.exists(chunk_file) and os.path.getsize(chunk_file) > 1000:
            self.log(f"[+] Chunk {chunk_idx+1}/{total_chunks} already completed (Resume Active).")
            with self._frame_lock:
                self._chunk_progress[chunk_idx] = self.chunk_size
            self._update_aggregate_stats()
            return chunk_idx, True
            
        engine_type = self.settings.get("engine", "tensorrt")
        use_nvenc = self.settings.get("encoder", "nvenc") == "nvenc"
        start_frame = chunk_idx * self.chunk_size
        source_start_seconds = start_frame / target_fps
        
        # 1. TENSORRT / DIRECTML ZERO-DISK RAM STREAMING PATH
        if engine_type == "tensorrt":
            try:
                from app.engine_tensorrt import TensorRTRamEngine
                self.log(f"[*] [Worker {worker_id+1}] Streaming Chunk {chunk_idx+1}/{total_chunks} via TensorRT FP16 RAM Pipe...")
                
                # Model name mapping
                model_onnx_name = "realesr-general-x4v3" if "anime" in model or "v3" in model else "realesrgan-x4plus"
                ram_engine = TensorRTRamEngine(model_name=model_onnx_name)
                
                def _prog_cb(done_count):
                    with self._frame_lock:
                        self._chunk_progress[chunk_idx] = done_count
                    self._update_aggregate_stats()
                    
                frames_done = ram_engine.process_chunk_stream(
                    input_file=self.input_file,
                    output_chunk=chunk_file,
                    start_seconds=source_start_seconds,
                    chunk_frames=self.chunk_size,
                    target_fps=target_fps,
                    deinterlace_filter=deinterlace_filter,
                    target_w=w,
                    target_h=h,
                    use_nvenc=use_nvenc,
                    progress_callback=_prog_cb,
                    stop_event=self._stop_event,
                    pause_event=self._pause_event,
                    register_proc=self._register_proc,
                    unregister_proc=self._unregister_proc
                )
                
                self.log(f"[+] [Worker {worker_id+1}] Chunk {chunk_idx+1}/{total_chunks} streamed in RAM successfully ({frames_done} frames).")
                return chunk_idx, True
            except Exception as e:
                self.log(f"[-] [Worker {worker_id+1}] Error in TensorRT RAM stream: {e}. Falling back to Vulkan engine...")
                # Fallback to Vulkan pipeline below
        
        # 2. VULKAN MULTI-WORKER DISK PIPELINE
        worker_dir = os.path.join(TEMP_DIR, f"worker_{worker_id}")
        frames_dir = os.path.join(worker_dir, f"frames_c{chunk_idx}")
        upscaled_dir = os.path.join(worker_dir, f"upscaled_c{chunk_idx}")
        
        try:
            # Clean and recreate isolated directories
            shutil.rmtree(frames_dir, ignore_errors=True)
            shutil.rmtree(upscaled_dir, ignore_errors=True)
            os.makedirs(frames_dir, exist_ok=True)
            os.makedirs(upscaled_dir, exist_ok=True)
            
            # Start time calculation
            start_frame = chunk_idx * self.chunk_size
            source_start_seconds = start_frame / target_fps
            
            self.log(f"[*] [Worker {worker_id+1}] Processing Chunk {chunk_idx+1}/{total_chunks} (Frames {start_frame} - {start_frame+self.chunk_size})...")
            
            # 1. Extract deinterlaced frames with fast compression and instant keyframe seek
            cmd_extract = (
                f'"{self.ffmpeg_path}" -hide_banner -y -noaccurate_seek -ss {source_start_seconds:.6f} -i "{self.input_file}" '
                f'-vframes {self.chunk_size} -vf "{deinterlace_filter}" -compression_level 1 "{frames_dir}/frame_%06d.png"'
            )
            subprocess.check_call(cmd_extract, shell=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            
            extracted_count = len(os.listdir(frames_dir))
            if extracted_count == 0:
                self.log(f"[-] Chunk {chunk_idx+1} yielded 0 frames (end of stream).")
                return chunk_idx, True
                
            # 2. Run Real-ESRGAN Vulkan AI inference with multi-threaded I/O (-j 4:4:4)
            models_dir = os.path.join(BIN_DIR, "models")
            cmd_upscale = f'"{self.realesrgan_path}" -i "{frames_dir}" -o "{upscaled_dir}" -m "{models_dir}" -n {model} -s 4 -j 4:4:4'
            
            proc = subprocess.Popen(
                cmd_upscale,
                shell=True,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL
            )
            self._register_proc(proc)
            
            # Non-blocking real-time progress monitor
            while proc.poll() is None:
                if self._stop_event.is_set():
                    break
                self._pause_event.wait()
                
                try:
                    if os.path.exists(upscaled_dir):
                        upscaled_count = len(os.listdir(upscaled_dir))
                        with self._frame_lock:
                            self._chunk_progress[chunk_idx] = upscaled_count
                        self._update_aggregate_stats()
                except Exception:
                    pass
                    
                time.sleep(0.15)
                
            exit_code = proc.wait()
            self._unregister_proc(proc)
            
            if self._stop_event.is_set():
                return chunk_idx, False
                
            if exit_code != 0:
                raise RuntimeError(f"Real-ESRGAN Vulkan failed on chunk {chunk_idx+1} with code {exit_code}")
                
            # 3. Encode chunk to MP4 using NVIDIA NVENC GPU hardware encoder
            encoder_codec = "-c:v h264_nvenc -cq 18 -preset p4" if use_nvenc else "-c:v libx264 -crf 18 -preset fast"
            cmd_encode = (
                f'"{self.ffmpeg_path}" -hide_banner -y -f image2 -framerate {target_fps:.6f} '
                f'-i "{upscaled_dir}/frame_%06d.png" -vf "scale={w}:{h}:flags=lanczos,format=yuv420p" '
                f'{encoder_codec} "{chunk_file}"'
            )
            subprocess.check_call(cmd_encode, shell=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            
            # Mark chunk complete
            with self._frame_lock:
                self._chunk_progress[chunk_idx] = extracted_count
            self._update_aggregate_stats()
            
            # Cleanup temporary PNGs for this chunk
            shutil.rmtree(frames_dir, ignore_errors=True)
            shutil.rmtree(upscaled_dir, ignore_errors=True)
            
            self.log(f"[+] [Worker {worker_id+1}] Chunk {chunk_idx+1}/{total_chunks} finished.")
            return chunk_idx, True
            
        except Exception as e:
            self.log(f"[-] [Worker {worker_id+1}] Error on Chunk {chunk_idx+1}: {e}")
            return chunk_idx, False
        finally:
            shutil.rmtree(frames_dir, ignore_errors=True)
            shutil.rmtree(upscaled_dir, ignore_errors=True)

    def _run_parallel_chunk_pipeline(self):
        self.prevent_sleep()
        self.start_time = time.time()
        chunks_dir = os.path.join(TEMP_DIR, "chunks")
        
        try:
            # 1. Analyze video metadata
            self.log(f"[*] Analyzing video file: {self.input_file}")
            meta = self.get_metadata()
            
            double_fps = self.settings.get("framerate_mode", "standard") == "fluid"
            original_fps = meta["framerate"]
            
            if double_fps:
                self.total_frames = meta["total_frames"] * 2
                deinterlace_filter = "bwdif=mode=1"
                target_fps = original_fps * 2
                self.log(f"[*] Fluid Mode (Double FPS) enabled: {target_fps:.2f} FPS. Total frames: {self.total_frames}")
            else:
                self.total_frames = meta["total_frames"]
                deinterlace_filter = "bwdif=mode=0"
                target_fps = original_fps
                self.log(f"[*] Standard Framerate Mode: {target_fps:.2f} FPS. Total frames: {self.total_frames}")
                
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
            
            model = self.settings.get("model", "realesrgan-x4plus")
            
            os.makedirs(chunks_dir, exist_ok=True)
            total_chunks = max(1, (self.total_frames + self.chunk_size - 1) // self.chunk_size)
            
            num_workers = min(self.parallel_workers, total_chunks)
            self.log(f"[*] PARALLEL ENGINE: Launching {num_workers} simultaneous worker streams across {total_chunks} chunks.")
            
            # Worker ID allocation queue
            worker_id_queue = queue.Queue()
            for wid in range(num_workers):
                worker_id_queue.put(wid)
                
            # Helper to execute chunk with an acquired worker ID
            def _worker_wrapper(c_idx):
                wid = worker_id_queue.get()
                try:
                    return self._process_chunk_worker(c_idx, total_chunks, wid, target_fps, deinterlace_filter, w, h, model, chunks_dir)
                finally:
                    worker_id_queue.put(wid)
                    
            # 2. CONCURRENT THREAD POOL EXECUTION
            with ThreadPoolExecutor(max_workers=num_workers) as executor:
                futures = {executor.submit(_worker_wrapper, i): i for i in range(total_chunks)}
                for future in as_completed(futures):
                    if self._stop_event.is_set():
                        break
                    c_idx, success = future.result()
                    if not success and not self._stop_event.is_set():
                        raise RuntimeError(f"Chunk {c_idx+1} processing failed.")
                        
            if self._stop_event.is_set():
                self.status = "canceled"
                self.restore_sleep()
                return
                
            # 3. CONCATENATE ALL CHUNKS AND MERGE AUDIO
            self.log("[*] All parallel chunks completed successfully! Concatenating video streams...")
            
            concat_list = os.path.join(TEMP_DIR, "concat_list.txt")
            valid_chunk_count = 0
            with open(concat_list, "w", encoding="utf-8") as f:
                for j in range(total_chunks):
                    chunk_path = os.path.join(chunks_dir, f"chunk_{j}.mp4")
                    if os.path.exists(chunk_path) and os.path.getsize(chunk_path) > 1000:
                        escaped_path = chunk_path.replace("\\", "/")
                        f.write(f"file '{escaped_path}'\n")
                        valid_chunk_count += 1
                        
            if valid_chunk_count == 0:
                raise RuntimeError("No valid video chunks were produced.")
                
            audio_mode = self.settings.get("audio_mode", "copy")
            if audio_mode == "aac":
                audio_args = "-c:a aac -b:a 192k"
                self.log("[*] Audio: Re-encoding original audio tracks to stereo AAC...")
            else:
                audio_args = "-c:a copy"
                self.log("[*] Audio: Losslessly copying original audio tracks...")
                
            cmd_merge = (
                f'"{self.ffmpeg_path}" -hide_banner -y -f concat -safe 0 -i "{concat_list}" -i "{self.input_file}" '
                f'-map 0:v -map 1:a? {audio_args} -c:v copy -y "{self.output_file}"'
            )
            self.log(f"[*] Final Merge Command:\n    {cmd_merge}")
            subprocess.check_call(cmd_merge, shell=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            
            if os.path.exists(self.output_file) and os.path.getsize(self.output_file) > 1000:
                self.progress = 100.0
                self.status = "completed"
                self.eta = 0.0
                self.current_frame = self.total_frames
                self.log("[+] SUCCESS! Full video upscale process completed!")
                self.log(f"[+] Output file saved to: {self.output_file}")
                
                # Cleanup temp workspace
                self.log("[*] Cleaning up temporary workspace files...")
                shutil.rmtree(TEMP_DIR, ignore_errors=True)
                os.makedirs(TEMP_DIR, exist_ok=True)
            else:
                raise RuntimeError("Final concatenated video file is empty or missing.")
                
        except Exception as e:
            self.status = "failed"
            self.error_message = str(e)
            self.log(f"[-] Exception in parallel upscaler pipeline: {e}")
        finally:
            self.restore_sleep()

    def get_status_dict(self):
        """Returns a snapshot of the current job state."""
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

def generate_preview(input_path, model="realesrgan-x4plus", timestamp="00:00:10"):
    """
    Extracts a frame from input_path at timestamp and upscales it 4x with Real-ESRGAN Vulkan.
    """
    ffmpeg_path = os.path.join(BIN_DIR, "ffmpeg.exe")
    realesrgan_path = os.path.join(BIN_DIR, "realesrgan-ncnn-vulkan.exe")
    
    if not os.path.exists(ffmpeg_path) or not os.path.exists(realesrgan_path):
        raise FileNotFoundError("Required binaries (ffmpeg/realesrgan) not found in bin/ folder.")
        
    os.makedirs(TEMP_DIR, exist_ok=True)
    preview_input = os.path.join(TEMP_DIR, "preview_input.png")
    preview_output = os.path.join(TEMP_DIR, "preview_output.png")
    
    for f in [preview_input, preview_output]:
        if os.path.exists(f):
            try:
                os.remove(f)
            except Exception:
                pass
                
    # Extract deinterlaced frame
    cmd_extract = f'"{ffmpeg_path}" -hide_banner -y -ss {timestamp} -i "{input_path}" -vf bwdif -vframes 1 -q:v 2 "{preview_input}"'
    subprocess.check_call(cmd_extract, shell=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    
    if not os.path.exists(preview_input):
        cmd_extract_0 = f'"{ffmpeg_path}" -hide_banner -y -ss 00:00:00 -i "{input_path}" -vf bwdif -vframes 1 -q:v 2 "{preview_input}"'
        subprocess.check_call(cmd_extract_0, shell=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        
    if not os.path.exists(preview_input):
        raise RuntimeError("Failed to extract preview frame from video.")
        
    # AI 4x Upscale the frame
    models_dir = os.path.join(BIN_DIR, "models")
    cmd_upscale = f'"{realesrgan_path}" -i "{preview_input}" -o "{preview_output}" -m "{models_dir}" -n {model} -s 4'
    subprocess.check_call(cmd_upscale, shell=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    
    if not os.path.exists(preview_output):
        raise RuntimeError("Failed to upscale preview frame with Real-ESRGAN.")
        
    return preview_input, preview_output
