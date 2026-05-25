/* -------------------------------------------------------------
   VORTEX FRONTEND APPLICATION LOGIC (VANILLA JS)
------------------------------------------------------------- */

document.addEventListener('DOMContentLoaded', () => {
    // UI Elements
    const videoSelect = document.getElementById('video-select');
    const refreshVideosBtn = document.getElementById('refresh-videos-btn');
    const videoDetails = document.getElementById('video-details');
    const emptyInputHelper = document.getElementById('empty-input-helper');
    
    // Settings elements
    const presetButtons = document.querySelectorAll('.preset-btn');
    const settingModel = document.getElementById('setting-model');
    const settingRes = document.getElementById('setting-res');
    const settingDeinterlace = document.getElementById('setting-deinterlace');
    const settingAspect = document.getElementById('setting-aspect');
    const settingAudio = document.getElementById('setting-audio');
    
    // Action buttons
    const previewBtn = document.getElementById('preview-btn');
    const startBtn = document.getElementById('start-btn');
    
    // Tab controls
    const tabProgressBtn = document.getElementById('tab-progress-btn');
    const tabPreviewBtn = document.getElementById('tab-preview-btn');
    const tabProgress = document.getElementById('tab-progress');
    const tabPreview = document.getElementById('tab-preview');
    
    // Job states view containers
    const jobIdleView = document.getElementById('job-idle-view');
    const jobActiveView = document.getElementById('job-active-view');
    
    // Active job dashboard stats
    const activeFilename = document.getElementById('active-filename');
    const progressPercent = document.getElementById('progress-percent');
    const progressIndicator = document.getElementById('progress-indicator');
    const linearProgressBar = document.getElementById('linear-progress-bar');
    const jobStateBadge = document.getElementById('job-state-badge');
    const statSpeed = document.getElementById('stat-speed');
    const statElapsed = document.getElementById('stat-elapsed');
    const statEta = document.getElementById('stat-eta');
    const statFrames = document.getElementById('stat-frames');
    const consoleLogs = document.getElementById('console-logs');
    
    // Process control buttons
    const pauseBtn = document.getElementById('pause-btn');
    const resumeBtn = document.getElementById('resume-btn');
    const stopBtn = document.getElementById('stop-btn');
    
    // Before/After Preview elements
    const previewNoFrame = document.getElementById('preview-no-frame');
    const previewSliderView = document.getElementById('preview-slider-view');
    const previewImgOriginal = document.getElementById('preview-img-original');
    const previewImgUpscaled = document.getElementById('preview-img-upscaled');
    const comparisonSlider = document.getElementById('image-comparison-slider');
    const sliderResizeWrapper = document.getElementById('slider-resize-wrapper');
    const sliderDragHandle = document.getElementById('slider-drag-handle');
    
    // Gallery grid
    const outputsGrid = document.getElementById('outputs-grid');

    // Global variables
    let videoList = [];
    let isPolling = false;
    let pollInterval = null;
    let lastLogLength = 0;
    
    // Circular progress metrics (R=70, C=2*PI*70 = 439.82)
    const CIRCUMFERENCE = 2 * Math.PI * 70;
    progressIndicator.style.strokeDasharray = `${CIRCUMFERENCE} ${CIRCUMFERENCE}`;
    progressIndicator.style.strokeDashoffset = CIRCUMFERENCE;

    // ---------------------------------------------------------
    // 1. DIRECTORY INITIAL SCAN & METADATA LOADER
    // ---------------------------------------------------------
    async function scanVideos() {
        videoSelect.disabled = true;
        videoSelect.innerHTML = '<option value="" disabled selected>Scanning input folder...</option>';
        
        try {
            const res = await fetch('/api/videos');
            const data = await res.json();
            videoList = data.inputs || [];
            
            videoSelect.innerHTML = '';
            if (videoList.length === 0) {
                videoSelect.innerHTML = '<option value="" disabled selected>No videos found</option>';
                videoDetails.classList.add('hidden');
                emptyInputHelper.classList.remove('hidden');
                previewBtn.disabled = true;
                startBtn.disabled = true;
            } else {
                emptyInputHelper.classList.add('hidden');
                
                // Add select instruction
                const placeholderOpt = document.createElement('option');
                placeholderOpt.value = "";
                placeholderOpt.disabled = true;
                placeholderOpt.selected = true;
                placeholderOpt.textContent = "Select a video from input/";
                videoSelect.appendChild(placeholderOpt);
                
                videoList.forEach(vid => {
                    const opt = document.createElement('option');
                    opt.value = vid.filename;
                    opt.textContent = `${vid.filename} (${vid.size_mb} MB)`;
                    videoSelect.appendChild(opt);
                });
                
                videoSelect.disabled = false;
            }
            
            // Render outputs gallery
            renderOutputs(data.outputs || []);
            
        } catch (err) {
            console.error("Failed to fetch videos:", err);
            videoSelect.innerHTML = '<option value="" disabled selected>Failed to scan directory</option>';
        }
    }

    // Selected Video Details Rendering
    videoSelect.addEventListener('change', () => {
        const selectedVal = videoSelect.value;
        if (!selectedVal) return;
        
        const vid = videoList.find(v => v.filename === selectedVal);
        if (vid) {
            document.getElementById('meta-res').textContent = `${vid.width} x ${vid.height}`;
            document.getElementById('meta-fps').textContent = `${vid.framerate} FPS`;
            document.getElementById('meta-dur').textContent = formatSeconds(vid.duration);
            document.getElementById('meta-size').textContent = `${vid.size_mb} MB`;
            videoDetails.classList.remove('hidden');
            
            // Enable triggers
            previewBtn.disabled = false;
            startBtn.disabled = false;
        }
    });

    refreshVideosBtn.addEventListener('click', scanVideos);

    // ---------------------------------------------------------
    // 2. SETTINGS PRESETS SELECTION
    // ---------------------------------------------------------
    presetButtons.forEach(btn => {
        btn.addEventListener('click', () => {
            presetButtons.forEach(b => b.classList.remove('active'));
            btn.classList.add('active');
            
            const presetType = btn.getAttribute('data-preset');
            applyPreset(presetType);
        });
    });

    function applyPreset(preset) {
        if (preset === '1080p-high') {
            settingModel.value = 'realesr-animevideov3';
            settingRes.value = '1080p';
            settingDeinterlace.value = 'standard';
            settingAudio.value = 'copy';
        } else if (preset === '1080p-fluid') {
            settingModel.value = 'realesr-animevideov3';
            settingRes.value = '1080p';
            settingDeinterlace.value = 'fluid';
            settingAudio.value = 'copy';
        } else if (preset === '720p-fast') {
            settingModel.value = 'realesr-animevideov3';
            settingRes.value = '720p';
            settingDeinterlace.value = 'standard';
            settingAudio.value = 'aac';
        }
    }

    // ---------------------------------------------------------
    // 3. TAB CONTROLS AND TRANSITIONS
    // ---------------------------------------------------------
    tabProgressBtn.addEventListener('click', () => switchTab('progress'));
    tabPreviewBtn.addEventListener('click', () => switchTab('preview'));

    function switchTab(tabName) {
        if (tabName === 'progress') {
            tabProgressBtn.classList.add('active');
            tabPreviewBtn.classList.remove('active');
            tabProgress.classList.add('active');
            tabPreview.classList.remove('active');
        } else {
            tabProgressBtn.classList.remove('active');
            tabPreviewBtn.classList.add('active');
            tabProgress.classList.remove('active');
            tabPreview.classList.add('active');
        }
    }

    // ---------------------------------------------------------
    // 4. BEFORE/AFTER IMAGE SLIDER COORDINATES
    // ---------------------------------------------------------
    let isResizing = false;

    // Mouse events
    sliderDragHandle.addEventListener('mousedown', (e) => {
        isResizing = true;
        e.preventDefault();
    });

    window.addEventListener('mouseup', () => {
        isResizing = false;
    });

    window.addEventListener('mousemove', (e) => {
        if (!isResizing) return;
        moveSlider(e.clientX);
    });

    // Touch events for compatibility
    sliderDragHandle.addEventListener('touchstart', (e) => {
        isResizing = true;
    });

    window.addEventListener('touchend', () => {
        isResizing = false;
    });

    window.addEventListener('touchmove', (e) => {
        if (!isResizing) return;
        if (e.touches && e.touches.length > 0) {
            moveSlider(e.touches[0].clientX);
        }
    });

    function moveSlider(clientX) {
        const sliderRect = comparisonSlider.getBoundingClientRect();
        const offsetX = clientX - sliderRect.left;
        let percentage = (offsetX / sliderRect.width) * 100;
        
        // Boundaries
        percentage = Math.max(0, Math.min(100, percentage));
        
        sliderDragHandle.style.left = `${percentage}%`;
        sliderResizeWrapper.style.width = `${percentage}%`;
    }

    // ---------------------------------------------------------
    // 5. GENERATE QUALITY FRAME PREVIEW
    // ---------------------------------------------------------
    previewBtn.addEventListener('click', async () => {
        const filename = videoSelect.value;
        if (!filename) return;
        
        previewBtn.disabled = true;
        startBtn.disabled = true;
        previewBtn.innerHTML = '<span class="btn-icon">⏳</span> Generating (GPU Processing)...';
        
        try {
            const res = await fetch('/api/preview/generate', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({
                    filename: filename,
                    model: settingModel.value
                })
            });
            
            if (!res.ok) {
                const errData = await res.json();
                throw new Error(errData.detail || "Server error generating preview.");
            }
            
            // Set slider image sources with cache busters
            const ts = new Date().getTime();
            previewImgOriginal.src = `/api/preview/input?t=${ts}`;
            previewImgUpscaled.src = `/api/preview/output?t=${ts}`;
            
            // Adjust slider dimensions to match frame once loaded
            previewImgUpscaled.onload = () => {
                // Reset slider position to 50%
                sliderDragHandle.style.left = '50%';
                sliderResizeWrapper.style.width = '50%';
                
                previewNoFrame.classList.add('hidden');
                previewSliderView.classList.remove('hidden');
                switchTab('preview');
            };
            
        } catch (err) {
            alert(`Preview Generation Failed: ${err.message}`);
        } finally {
            previewBtn.disabled = false;
            startBtn.disabled = false;
            previewBtn.innerHTML = '<span class="btn-icon">👁️</span> Generate Quality Preview';
        }
    });

    // ---------------------------------------------------------
    // 6. PROCESS START / PROGRESS MONITORING HUB
    // ---------------------------------------------------------
    startBtn.addEventListener('click', async () => {
        const filename = videoSelect.value;
        if (!filename) return;
        
        startBtn.disabled = true;
        previewBtn.disabled = true;
        
        const reqData = {
            filename: filename,
            model: settingModel.value,
            resolution: settingRes.value,
            framerate_mode: settingDeinterlace.value,
            aspect_ratio: settingAspect.value,
            audio_mode: settingAudio.value
        };
        
        try {
            const res = await fetch('/api/upscale/start', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify(reqData)
            });
            
            if (!res.ok) {
                const errData = await res.json();
                throw new Error(errData.detail || "Failed to start upscale.");
            }
            
            // Switch view tabs and enter polling state
            switchTab('progress');
            jobIdleView.classList.add('hidden');
            jobActiveView.classList.remove('hidden');
            
            activeFilename.textContent = filename;
            lastLogLength = 0;
            consoleLogs.innerHTML = '<div class="log-line text-muted">Launching pipeline process...</div>';
            
            startProgressPolling();
            
        } catch (err) {
            alert(`Process Failed: ${err.message}`);
            startBtn.disabled = false;
            previewBtn.disabled = false;
        }
    });

    function startProgressPolling() {
        if (isPolling) return;
        isPolling = true;
        
        // Disable settings sidebar
        videoSelect.disabled = true;
        presetButtons.forEach(b => b.disabled = true);
        settingModel.disabled = true;
        settingRes.disabled = true;
        settingDeinterlace.disabled = true;
        settingAspect.disabled = true;
        settingAudio.disabled = true;
        startBtn.disabled = true;
        previewBtn.disabled = true;
        
        pollInterval = setInterval(pollJobStatus, 1000);
    }

    function stopProgressPolling() {
        if (!isPolling) return;
        isPolling = false;
        clearInterval(pollInterval);
        pollInterval = null;
        
        // Re-enable settings sidebar
        videoSelect.disabled = false;
        presetButtons.forEach(b => b.disabled = false);
        settingModel.disabled = false;
        settingRes.disabled = false;
        settingDeinterlace.disabled = false;
        settingAspect.disabled = false;
        settingAudio.disabled = false;
        
        const filename = videoSelect.value;
        if (filename) {
            startBtn.disabled = false;
            previewBtn.disabled = false;
        }
        
        // Trigger rescan of output directory
        scanVideos();
    }

    async function pollJobStatus() {
        try {
            const res = await fetch('/api/upscale/status');
            const data = await res.json();
            
            if (data.status === 'idle') {
                stopProgressPolling();
                jobActiveView.classList.add('hidden');
                jobIdleView.classList.remove('hidden');
                return;
            }
            
            // Update stats
            progressPercent.textContent = `${data.progress}%`;
            setCircularProgress(data.progress);
            linearProgressBar.style.width = `${data.progress}%`;
            
            statSpeed.textContent = `${data.fps} FPS`;
            statElapsed.textContent = formatSeconds(data.elapsed_time);
            
            if (data.status === 'running') {
                statEta.textContent = formatSeconds(data.eta);
                jobStateBadge.textContent = "Running";
                jobStateBadge.className = "state-badge";
                
                pauseBtn.classList.remove('hidden');
                resumeBtn.classList.add('hidden');
            } else if (data.status === 'paused') {
                statEta.textContent = "Paused";
                jobStateBadge.textContent = "Paused";
                jobStateBadge.className = "state-badge paused";
                
                pauseBtn.classList.add('hidden');
                resumeBtn.classList.remove('hidden');
            } else if (data.status === 'completed') {
                statEta.textContent = "Completed";
                jobStateBadge.textContent = "Completed";
                jobStateBadge.className = "state-badge completed";
                
                pauseBtn.classList.add('hidden');
                resumeBtn.classList.add('hidden');
                stopProgressPolling();
            } else if (data.status === 'failed') {
                statEta.textContent = "Failed";
                jobStateBadge.textContent = "Failed";
                jobStateBadge.className = "state-badge failed";
                
                pauseBtn.classList.add('hidden');
                resumeBtn.classList.add('hidden');
                stopProgressPolling();
            } else if (data.status === 'canceled') {
                statEta.textContent = "Canceled";
                jobStateBadge.textContent = "Canceled";
                jobStateBadge.className = "state-badge failed";
                
                pauseBtn.classList.add('hidden');
                resumeBtn.classList.add('hidden');
                stopProgressPolling();
            }
            
            statFrames.textContent = `${data.current_frame} / ${data.total_frames}`;
            
            // Append terminal logs
            if (data.logs && data.logs.length > 0) {
                renderLogs(data.logs);
            }
            
        } catch (err) {
            console.error("Error polling status:", err);
        }
    }

    function setCircularProgress(percent) {
        const offset = CIRCUMFERENCE - (percent / 100) * CIRCUMFERENCE;
        progressIndicator.style.strokeDashoffset = offset;
    }

    function renderLogs(logs) {
        // If length of logs has grown or was cleared
        if (logs.length !== lastLogLength) {
            consoleLogs.innerHTML = '';
            
            logs.forEach(log => {
                const line = document.createElement('div');
                line.className = 'log-line';
                
                // Color formatting checks
                if (log.includes('[-]')) {
                    line.classList.add('text-red-log');
                } else if (log.includes('[+]')) {
                    line.classList.add('text-green-log');
                } else if (log.includes('[*]')) {
                    line.classList.add('text-yellow-log');
                }
                
                line.textContent = log;
                consoleLogs.appendChild(line);
            });
            
            // Scroll to bottom
            consoleLogs.scrollTop = consoleLogs.scrollHeight;
            lastLogLength = logs.length;
        }
    }

    // ---------------------------------------------------------
    // 7. ACTIVE PROCESS ACTIONS (PAUSE, RESUME, CANCEL)
    // ---------------------------------------------------------
    pauseBtn.addEventListener('click', async () => {
        try {
            await fetch('/api/upscale/pause', { method: 'POST' });
        } catch (err) {
            console.error("Pause command failed:", err);
        }
    });

    resumeBtn.addEventListener('click', async () => {
        try {
            await fetch('/api/upscale/resume', { method: 'POST' });
        } catch (err) {
            console.error("Resume command failed:", err);
        }
    });

    stopBtn.addEventListener('click', async () => {
        if (!confirm("Are you sure you want to stop the upscale process? Any unfinished work will be lost.")) return;
        try {
            await fetch('/api/upscale/stop', { method: 'POST' });
        } catch (err) {
            console.error("Stop command failed:", err);
        }
    });

    // ---------------------------------------------------------
    // 8. GALLERY COMPLETED JOBS CARD GENERATOR
    // ---------------------------------------------------------
    function renderOutputs(outputs) {
        outputsGrid.innerHTML = '';
        
        if (outputs.length === 0) {
            outputsGrid.innerHTML = `
                <div class="empty-gallery-card">
                    <p>No upscaled videos found in your <code>output/</code> directory yet. Start a job to fill this gallery!</p>
                </div>`;
            return;
        }
        
        outputs.forEach(out => {
            const card = document.createElement('div');
            card.className = 'output-card';
            
            // Since we host a local FastAPI, we can't naturally stream video locally via simple HTML 
            // unless we support stream endpoints, but the user can easily play it or double click.
            // Let's provide a link that opens the parent folder in explorer, or is direct file anchor!
            
            card.innerHTML = `
                <div class="output-info">
                    <div class="output-title" title="${out.filename}">${out.filename}</div>
                    <div class="output-meta">File Size: ${out.size_mb} MB</div>
                </div>
                <div class="output-actions">
                    <button class="card-btn btn-play" onclick="window.open('file:///${out.path.replace(/\\/g, '/')}')">
                        📺 Play Video
                    </button>
                    <button class="card-btn" onclick="alert('File located at: ${out.path.replace(/\\/g, '\\\\')}')">
                        📂 File Path
                    </button>
                </div>
            `;
            outputsGrid.appendChild(card);
        });
    }

    // ---------------------------------------------------------
    // 9. COLD RECOVERY POLLING CHECK ON LOAD
    // ---------------------------------------------------------
    async function checkActiveJobOnLoad() {
        try {
            const res = await fetch('/api/upscale/status');
            const data = await res.json();
            
            if (data && data.status && data.status !== 'idle') {
                // A job is already active! Enter monitoring state
                switchTab('progress');
                jobIdleView.classList.add('hidden');
                jobActiveView.classList.remove('hidden');
                
                // Set placeholder select dropdown values if possible
                // We'll query folder scans first, then start progress polling
                await scanVideos();
                
                // Estimate the source filename being upscaled
                // Set the title
                activeFilename.textContent = "Recovered Active Upscaling Job";
                
                startProgressPolling();
            } else {
                // Standard start
                scanVideos();
            }
        } catch (err) {
            console.error("Cold recovery check failed:", err);
            scanVideos();
        }
    }

    // ---------------------------------------------------------
    // UTILITY HELPER: TIME FORMATTER
    // ---------------------------------------------------------
    function formatSeconds(secs) {
        if (!secs || isNaN(secs) || secs === Infinity) return "00:00:00";
        const hours = Math.floor(secs / 3600);
        const minutes = Math.floor((secs % 3600) / 60);
        const seconds = Math.floor(secs % 60);
        
        const pad = num => String(num).padStart(2, '0');
        return `${pad(hours)}:${pad(minutes)}:${pad(seconds)}`;
    }

    // Trigger Cold Startup Recovery
    checkActiveJobOnLoad();
});
