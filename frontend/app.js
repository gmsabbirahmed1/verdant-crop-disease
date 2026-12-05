document.addEventListener('DOMContentLoaded', () => {
    // --- DOM References ---
    const imageInput    = document.getElementById('imageInput');
    const uploadZone    = document.getElementById('uploadZone');
    const stateUpload   = document.getElementById('stateUpload');
    const stateLoading  = document.getElementById('stateLoading');
    const stateResults  = document.getElementById('stateResults');
    const heroSection   = document.getElementById('heroSection');
    const sourceImage   = document.getElementById('sourceImage');
    const detectionCanvas = document.getElementById('detectionCanvas');
    const resetBtn      = document.getElementById('resetBtn');
    const detectionsGrid = document.getElementById('detectionsGrid');

    // When Django serves this page (local runserver or a deployment), call the API
    // on the same origin. When the page is opened from disk or another dev server,
    // fall back to the local Django backend.
    const API_URL = (location.protocol === 'file:' || location.port === '5500')
        ? 'http://localhost:8000/api/detect/'
        : '/api/detect/';

    // --- Disease treatment tips (keyed by canonical names from backend) ---
    const treatmentTips = {
        'apple scab':                'Apply fungicide sprays (myclobutanil). Remove fallen leaves to reduce spore spread.',
        'apple rust':                'Apply fungicide in spring. Remove nearby juniper hosts if possible.',
        'bell pepper leaf spot':     'Use copper-based fungicides. Improve air circulation around plants.',
        'corn gray leaf spot':       'Use resistant hybrids. Apply foliar fungicides during silking.',
        'corn leaf blight':          'Rotate crops and use resistant varieties. Apply strobilurin fungicides.',
        'corn rust':                 'Plant resistant varieties. Apply fungicide at first sign of pustules.',
        'early blight':              'Apply chlorothalonil, mancozeb, or copper fungicide. Remove infected lower leaves. Mulch to prevent soil splash.',
        'late blight':               'Apply metalaxyl-based fungicides immediately. Remove and destroy infected plants. Avoid overhead watering.',
        'squash powdery mildew':     'Apply sulfur or neem oil. Ensure good air circulation.',
        'tomato septoria leaf spot': 'Remove infected leaves. Apply mancozeb or chlorothalonil.',
        'tomato bacterial spot':     'Apply copper sprays. Avoid overhead watering.',
        'tomato mosaic virus':       'No cure — remove infected plants. Disinfect tools between plants.',
        'tomato yellow leaf curl':   'Control whitefly vectors. Use reflective mulches.',
        'tomato leaf mold':          'Improve ventilation. Reduce humidity. Apply fungicide if needed.',
        'tomato spider mites':       'Apply miticide or neem oil. Increase humidity around plants.',
        'grape black rot':           'Apply mancozeb or myclobutanil before bloom. Remove mummies and infected leaves.',
    };

    // --- Healthy leaf class names (matching canonical names from backend) ---
    const healthyClasses = new Set([
        'apple leaf (healthy)', 'bell pepper leaf (healthy)', 'blueberry leaf (healthy)',
        'cherry leaf (healthy)', 'peach leaf (healthy)', 'potato leaf (healthy)',
        'raspberry leaf (healthy)', 'soybean leaf (healthy)', 'strawberry leaf (healthy)',
        'tomato leaf (healthy)', 'grape leaf (healthy)'
    ]);

    // --- State Management ---
    function showState(state) {
        stateUpload.classList.toggle('state-hidden', state !== 'upload');
        stateLoading.classList.toggle('state-hidden', state !== 'loading');
        stateResults.classList.toggle('state-hidden', state !== 'results');

        if (state === 'upload') {
            heroSection.style.display = '';
        } else {
            heroSection.style.display = 'none';
        }
    }

    // --- Drag & Drop Visual Feedback ---
    uploadZone.addEventListener('dragenter', (e) => {
        e.preventDefault();
        uploadZone.classList.add('drag-over');
    });

    uploadZone.addEventListener('dragover', (e) => {
        e.preventDefault();
        uploadZone.classList.add('drag-over');
    });

    uploadZone.addEventListener('dragleave', () => {
        uploadZone.classList.remove('drag-over');
    });

    uploadZone.addEventListener('drop', (e) => {
        e.preventDefault();
        uploadZone.classList.remove('drag-over');
        if (e.dataTransfer.files && e.dataTransfer.files[0]) {
            processImage(e.dataTransfer.files[0]);
        }
    });

    // --- File Input ---
    imageInput.addEventListener('change', (e) => {
        if (e.target.files && e.target.files[0]) {
            processImage(e.target.files[0]);
        }
    });

    // --- Reset ---
    resetBtn.addEventListener('click', () => {
        imageInput.value = '';
        sourceImage.src = '';
        const ctx = detectionCanvas.getContext('2d');
        ctx.clearRect(0, 0, detectionCanvas.width, detectionCanvas.height);
        detectionsGrid.innerHTML = '';
        showState('upload');
    });

    // --- Process Image ---
    async function processImage(file) {
        // Preview image
        const reader = new FileReader();
        reader.onload = (e) => {
            sourceImage.src = e.target.result;
            sourceImage.onload = () => {
                detectionCanvas.width  = sourceImage.naturalWidth;
                detectionCanvas.height = sourceImage.naturalHeight;
            };
        };
        reader.readAsDataURL(file);

        // Show loading
        showState('loading');

        // Send to API
        const formData = new FormData();
        formData.append('image', file);

        let response;
        try {
            response = await fetch(API_URL, {
                method: 'POST',
                body: formData,
            });
        } catch (error) {
            // Network failure: the backend is not reachable at all.
            console.error('Error contacting backend:', error);
            showState('upload');
            showToast('Could not reach the server. Make sure the Django backend is running on port 8000.');
            return;
        }

        try {
            const data = await response.json().catch(() => ({}));
            if (!response.ok) {
                // The backend explains what went wrong (bad file, model not installed, ...).
                throw new Error(data.error || `Server error (${response.status}).`);
            }
            showState('results');
            renderDetections(data.detections);
        } catch (error) {
            console.error('Error processing image:', error);
            showState('upload');
            showToast(error.message);
        }
    }

    // --- Confidence threshold (ignore noisy low-confidence detections) ---
    const CONFIDENCE_THRESHOLD = 0.20;

    // --- Render Detections ---
    function renderDetections(detections) {
        const ctx = detectionCanvas.getContext('2d');
        ctx.clearRect(0, 0, detectionCanvas.width, detectionCanvas.height);
        detectionsGrid.innerHTML = '';

        if (!detections || detections.length === 0) {
            renderHealthyResult();
            return;
        }

        // Filter out very low-confidence noise
        const filtered = detections.filter(d => d.confidence >= CONFIDENCE_THRESHOLD);

        if (filtered.length === 0) {
            renderHealthyResult();
            return;
        }

        // Separate disease detections from healthy ones
        const diseaseDetections = filtered.filter(d => !healthyClasses.has(d.class_name.toLowerCase()));
        const healthyDetections = filtered.filter(d => healthyClasses.has(d.class_name.toLowerCase()));

        if (diseaseDetections.length === 0) {
            drawBoundingBoxes(ctx, filtered);
            renderHealthyResult();
            return;
        }

        // Sort diseases by confidence (highest first)
        diseaseDetections.sort((a, b) => b.confidence - a.confidence);
        const allSorted = [...diseaseDetections, ...healthyDetections];

        // Draw bounding boxes for all
        drawBoundingBoxes(ctx, allSorted);

        // === Primary Diagnosis (top detection) ===
        const primary = diseaseDetections[0];
        const primaryCard = createPrimaryDiagnosisCard(primary);
        detectionsGrid.appendChild(primaryCard);

        // === Other Possibilities (remaining detections) ===
        const others = diseaseDetections.slice(1);
        if (others.length > 0 || healthyDetections.length > 0) {
            const divider = document.createElement('div');
            divider.className = 'other-possibilities-header';
            divider.style.cssText = 'grid-column: 1 / -1;';
            divider.innerHTML = `<span class="other-label">Other Possibilities</span>`;
            detectionsGrid.appendChild(divider);

            [...others, ...healthyDetections].forEach((det, index) => {
                const card = createDetectionCard(det, index + 1);
                detectionsGrid.appendChild(card);
            });
        }
    }

    // --- Draw Bounding Boxes ---
    function drawBoundingBoxes(ctx, detections) {
        const colors = ['#ef4444', '#f97316', '#eab308', '#3b82f6', '#a855f7', '#ec4899', '#14b8a6'];

        detections.forEach((det, index) => {
            const { x1, y1, x2, y2, class_name, confidence } = det;
            const w = x2 - x1;
            const h = y2 - y1;
            const isHealthy = healthyClasses.has(class_name.toLowerCase());
            const color = isHealthy ? '#10b981' : colors[index % colors.length];

            // Glow
            ctx.shadowColor = color;
            ctx.shadowBlur = 15;
            ctx.strokeStyle = color;
            ctx.lineWidth = Math.max(3, detectionCanvas.width / 250);
            ctx.strokeRect(x1, y1, w, h);
            ctx.shadowBlur = 0;

            // Label background
            const label = `${formatClassName(class_name)} (${(confidence * 100).toFixed(1)}%)`;
            const fontSize = Math.max(14, detectionCanvas.width / 55);
            ctx.font = `600 ${fontSize}px 'Outfit', sans-serif`;
            const textMetrics = ctx.measureText(label);
            const textW = textMetrics.width + 16;
            const textH = fontSize + 10;

            // Rounded label background
            const lx = x1;
            const ly = y1 - textH;
            ctx.fillStyle = color;
            roundRect(ctx, lx, ly, textW, textH, 6);
            ctx.fill();

            // Label text
            ctx.fillStyle = '#ffffff';
            ctx.fillText(label, lx + 8, y1 - 7);
        });
    }

    // --- Helper: Rounded Rectangle ---
    function roundRect(ctx, x, y, w, h, r) {
        ctx.beginPath();
        ctx.moveTo(x + r, y);
        ctx.lineTo(x + w - r, y);
        ctx.quadraticCurveTo(x + w, y, x + w, y + r);
        ctx.lineTo(x + w, y + h - r);
        ctx.quadraticCurveTo(x + w, y + h, x + w - r, y + h);
        ctx.lineTo(x + r, y + h);
        ctx.quadraticCurveTo(x, y + h, x, y + h - r);
        ctx.lineTo(x, y + r);
        ctx.quadraticCurveTo(x, y, x + r, y);
        ctx.closePath();
    }

    // --- Format class name for display ---
    function formatClassName(name) {
        return name.replace(/_/g, ' ').replace(/\b\w/g, c => c.toUpperCase());
    }

    // --- Get severity based on confidence ---
    function getSeverity(confidence) {
        if (confidence >= 0.75) return { label: 'High', class: 'high' };
        if (confidence >= 0.45) return { label: 'Medium', class: 'medium' };
        return { label: 'Low', class: 'low' };
    }

    // --- Get treatment tip ---
    function getTip(className) {
        const key = className.toLowerCase().replace(/_/g, ' ');
        for (const [pattern, tip] of Object.entries(treatmentTips)) {
            if (key.includes(pattern) || pattern.includes(key)) {
                return tip;
            }
        }
        return 'Monitor the plant closely. Consult a local agricultural extension for specific treatment.';
    }

    // --- Create Primary Diagnosis Card (prominent, full-width) ---
    function createPrimaryDiagnosisCard(det) {
        const pct = (det.confidence * 100).toFixed(1);
        const severity = getSeverity(det.confidence);
        const displayName = formatClassName(det.class_name);
        const tip = getTip(det.class_name);

        const card = document.createElement('div');
        card.className = 'primary-diagnosis-card';
        card.style.cssText = 'grid-column: 1 / -1;';
        card.innerHTML = `
            <div class="primary-badge">🔬 Primary Diagnosis</div>
            <div class="primary-content">
                <div class="primary-left">
                    <h3 class="primary-disease-name">${displayName}</h3>
                    <div class="primary-confidence-row">
                        <span class="primary-confidence-pct">${pct}%</span>
                        <span class="severity-badge ${severity.class}">⚠ ${severity.label} Confidence</span>
                    </div>
                    <div class="confidence-bar-track" style="margin-top: 12px;">
                        <div class="confidence-bar-fill ${severity.class}" style="width:${pct}%"></div>
                    </div>
                </div>
            </div>
            <div class="detection-tip" style="margin-top: 16px;">
                <strong>💡 Recommended Action:</strong> ${tip}
            </div>
        `;
        return card;
    }

    // --- Create Detection Card ---
    function createDetectionCard(det, index) {
        const colors = ['#ef4444', '#f97316', '#eab308', '#3b82f6', '#a855f7', '#ec4899', '#14b8a6'];
        const isHealthy = healthyClasses.has(det.class_name.toLowerCase());
        const color = isHealthy ? '#10b981' : colors[index % colors.length];
        const pct = (det.confidence * 100).toFixed(1);
        const severity = getSeverity(det.confidence);
        const displayName = formatClassName(det.class_name);

        const card = document.createElement('div');
        card.className = 'detection-card';

        if (isHealthy) {
            card.innerHTML = `
                <div class="detection-card-header">
                    <div class="detection-info">
                        <div class="detection-color-dot" style="background:${color}; color:${color}"></div>
                        <span class="detection-name">${displayName}</span>
                    </div>
                    <span class="detection-confidence-value" style="color:${color}">${pct}%</span>
                </div>
                <div class="confidence-bar-track">
                    <div class="confidence-bar-fill high" style="width:${pct}%"></div>
                </div>
                <div class="severity-row">
                    <span class="severity-badge low">✓ Healthy</span>
                </div>
            `;
        } else {
            const tip = getTip(det.class_name);
            card.innerHTML = `
                <div class="detection-card-header">
                    <div class="detection-info">
                        <div class="detection-color-dot" style="background:${color}; color:${color}"></div>
                        <span class="detection-name">${displayName}</span>
                    </div>
                    <span class="detection-confidence-value">${pct}%</span>
                </div>
                <div class="confidence-bar-track">
                    <div class="confidence-bar-fill ${severity.class}" style="width:${pct}%"></div>
                </div>
                <div class="severity-row">
                    <span class="severity-badge ${severity.class}">⚠ ${severity.label} Confidence</span>
                </div>
                <div class="detection-tip">
                    <strong>💡 Tip:</strong> ${tip}
                </div>
            `;
        }

        return card;
    }

    // --- Healthy Result (no disease) ---
    function renderHealthyResult() {
        detectionsGrid.innerHTML = `
            <div class="healthy-result" style="grid-column: 1 / -1;">
                <div class="healthy-icon">
                    <svg fill="none" stroke="currentColor" viewBox="0 0 24 24">
                        <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M5 13l4 4L19 7"></path>
                    </svg>
                </div>
                <h3 class="healthy-title">No Diseases Detected!</h3>
                <p class="healthy-subtitle">Your plant leaf appears healthy. Keep up the great care! 🌱</p>
            </div>
        `;
    }

    // --- Toast notification ---
    function showToast(message) {
        const toast = document.createElement('div');
        toast.style.cssText = `
            position: fixed;
            bottom: 24px;
            left: 50%;
            transform: translateX(-50%);
            background: rgba(239, 68, 68, 0.9);
            backdrop-filter: blur(10px);
            color: white;
            padding: 12px 24px;
            border-radius: 12px;
            font-family: 'Outfit', sans-serif;
            font-size: 0.9rem;
            font-weight: 500;
            z-index: 1000;
            animation: fadeInUp 0.4s ease;
            box-shadow: 0 8px 32px rgba(239, 68, 68, 0.3);
        `;
        toast.textContent = message;
        document.body.appendChild(toast);

        setTimeout(() => {
            toast.style.opacity = '0';
            toast.style.transition = 'opacity 0.4s ease';
            setTimeout(() => toast.remove(), 400);
        }, 4000);
    }
});
