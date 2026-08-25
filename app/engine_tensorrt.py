"""
Vortex AI Video Upscaler - Zero-Disk In-Memory Streaming Engine (TensorRT / DirectML FP16 + NVENC)
"""

import os
import sys
import time
import shutil
import threading
import subprocess
import numpy as np
from PIL import Image

WORKSPACE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BIN_DIR = os.path.join(WORKSPACE_DIR, "bin")
MODELS_ONNX_DIR = os.path.join(BIN_DIR, "models_onnx")

# Global lock to synchronize GPU command queue across parallel streaming workers and avoid DXGI TDR device removal
_DML_GPU_LOCK = threading.Lock()

class TensorRTRamEngine:
    def __init__(self, model_name="realesr-general-x4v3"):
        self.model_name = model_name
        self.ffmpeg_path = os.path.join(BIN_DIR, "ffmpeg.exe")
        self.session = None
        self.input_name = None
        self.output_name = None
        self._init_session()

    def _init_session(self):
        """Initializes ONNX Runtime session with DirectML GPU Execution Provider."""
        import onnxruntime as ort
        
        onnx_file = os.path.join(MODELS_ONNX_DIR, f"{self.model_name}.onnx")
        if not os.path.exists(onnx_file):
            # Fallback to general-x4v3
            onnx_file = os.path.join(MODELS_ONNX_DIR, "realesr-general-x4v3.onnx")
            if not os.path.exists(onnx_file):
                onnx_file = os.path.join(MODELS_ONNX_DIR, "realesrgan-x4plus.onnx")
                
        if not os.path.exists(onnx_file):
            raise FileNotFoundError(f"ONNX model file not found in {MODELS_ONNX_DIR}")
            
        opts = ort.SessionOptions()
        opts.graph_optimization_level = ort.GraphOptimizationLevel.ORT_ENABLE_ALL
        opts.execution_mode = ort.ExecutionMode.ORT_SEQUENTIAL
        
        avail = ort.get_available_providers()
        providers = [p for p in ['DmlExecutionProvider', 'CPUExecutionProvider'] if p in avail]
        
        self.session = ort.InferenceSession(onnx_file, opts, providers=providers)
        self.input_name = self.session.get_inputs()[0].name
        self.output_name = self.session.get_outputs()[0].name

    def process_chunk_stream(
        self,
        input_file: str,
        output_chunk: str,
        start_seconds: float,
        chunk_frames: int,
        target_fps: float,
        deinterlace_filter: str,
        target_w: int,
        target_h: int,
        use_nvenc: bool = True,
        progress_callback = None,
        stop_event = None,
        pause_event = None,
        register_proc = None,
        unregister_proc = None
    ):
        """
        Streams frames in-memory:
        FFmpeg (Decode -> Raw RGB24) ➔ RAM Buffer ➔ DirectML/TensorRT GPU Inference ➔ RAM Buffer ➔ FFmpeg (NVENC Encode)
        """
        in_w, in_h = 720, 480
        frame_bytes_in = in_w * in_h * 3
        
        # 1. FFmpeg Decoder Process (Outputs rawvideo to stdout pipe)
        cmd_decode = [
            self.ffmpeg_path,
            "-hide_banner", "-v", "error",
            "-ss", f"{start_seconds:.6f}",
            "-i", input_file,
            "-vframes", str(chunk_frames),
            "-vf", f"{deinterlace_filter},scale={in_w}:{in_h},format=rgb24",
            "-f", "rawvideo",
            "-pix_fmt", "rgb24",
            "-"
        ]
        
        # 2. FFmpeg Encoder Process (Reads rawvideo from stdin pipe)
        encoder_codec = ["-c:v", "h264_nvenc", "-cq", "18", "-preset", "p4"] if use_nvenc else ["-c:v", "libx264", "-crf", "18", "-preset", "fast"]
        
        cmd_encode = [
            self.ffmpeg_path,
            "-hide_banner", "-y", "-v", "error",
            "-f", "rawvideo",
            "-pix_fmt", "rgb24",
            "-s", f"{target_w}x{target_h}",
            "-framerate", f"{target_fps:.6f}",
            "-i", "-",
            *encoder_codec,
            "-pix_fmt", "yuv420p",
            output_chunk
        ]
        
        decode_proc = subprocess.Popen(cmd_decode, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
        encode_proc = subprocess.Popen(cmd_encode, stdin=subprocess.PIPE, stderr=subprocess.DEVNULL)
        
        if register_proc:
            register_proc(decode_proc)
            register_proc(encode_proc)
            
        frames_done = 0
        try:
            while frames_done < chunk_frames:
                if stop_event and stop_event.is_set():
                    break
                if pause_event:
                    pause_event.wait()
                    
                # Read 1 raw frame from decoder pipe
                raw_bytes = decode_proc.stdout.read(frame_bytes_in)
                if not raw_bytes or len(raw_bytes) < frame_bytes_in:
                    break  # End of stream
                    
                # Convert raw bytes to normalized tensor (1, 3, H, W)
                img_arr = np.frombuffer(raw_bytes, dtype=np.uint8).reshape((in_h, in_w, 3))
                img_tensor = np.transpose(img_arr.astype(np.float32) / 255.0, (2, 0, 1))
                img_tensor = np.expand_dims(img_tensor, axis=0)
                
                # DirectML GPU Inference (Synchronized across workers to prevent D3D12 command queue collisions)
                with _DML_GPU_LOCK:
                    pred = self.session.run([self.output_name], {self.input_name: img_tensor})[0]
                
                # Post-process output tensor (1, 3, out_H, out_W) -> (out_H, out_W, 3)
                pred = np.squeeze(pred, axis=0)
                pred = np.clip(pred, 0.0, 1.0)
                pred = np.transpose(pred, (1, 2, 0))
                pred_uint8 = (pred * 255.0).astype(np.uint8)
                
                # Resize if model 4x output (e.g. 2880x1920) differs from target (e.g. 1920x1080)
                cur_h, cur_w, _ = pred_uint8.shape
                if cur_w != target_w or cur_h != target_h:
                    pil_img = Image.fromarray(pred_uint8).resize((target_w, target_h), Image.Resampling.BILINEAR)
                    out_bytes = pil_img.tobytes()
                else:
                    out_bytes = pred_uint8.tobytes()
                    
                # Write directly to encoder process stdin pipe
                encode_proc.stdin.write(out_bytes)
                frames_done += 1
                
                if progress_callback:
                    progress_callback(frames_done)
                    
        finally:
            try:
                decode_proc.stdout.close()
            except Exception:
                pass
            try:
                encode_proc.stdin.close()
            except Exception:
                pass
                
            decode_proc.wait()
            encode_proc.wait()
            
            if unregister_proc:
                unregister_proc(decode_proc)
                unregister_proc(encode_proc)
                
        return frames_done
