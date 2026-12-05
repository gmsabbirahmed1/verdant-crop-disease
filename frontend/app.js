document.addEventListener('DOMContentLoaded', () => {
    const { PLANTS, DISEASES, HEALTHY } = window.VERDANT;

    // --- DOM References ---
    const imageInput      = document.getElementById('imageInput');
    const uploadZone      = document.getElementById('uploadZone');
    const stateUpload     = document.getElementById('stateUpload');
    const stateLoading    = document.getElementById('stateLoading');
    const stateResults    = document.getElementById('stateResults');
    const heroSection     = document.getElementById('heroSection');
    const sourceImage     = document.getElementById('sourceImage');
    const detectionCanvas = document.getElementById('detectionCanvas');
    const resetBtn        = document.getElementById('resetBtn');
    const detectionsGrid  = document.getElementById('detectionsGrid');
    const resultSummary   = document.getElementById('resultSummary');
    const loadingText     = document.getElementById('loadingText');
    const loadingSubtext  = document.getElementById('loadingSubtext');
    const loadingTimer    = document.getElementById('loadingTimer');

    // When Django serves this page (local runserver or a deployment), call the API
    // on the same origin. When the page is opened from disk or another dev server,
    // fall back to the local Django backend.
    const API_URL = (location.protocol === 'file:' || location.port === '5500')
        ? 'http://localhost:8000/api/detect/'
        : '/api/detect/';

    // Ignore very weak detections (the API already drops anything below 15%).
    const CONFIDENCE_THRESHOLD = 0.20;
    const MAX_UPLOAD_BYTES = 10 * 1024 * 1024;
    const BOX_COLORS = ['#ef4444', '#f97316', '#eab308', '#3b82f6', '#ec4899', '#14b8a6'];
    const HEALTHY_COLOR = '#10b981';

    // ============================================================
    // Helpers
    // ============================================================

    function escapeHtml(value) {
        return String(value).replace(/[&<>"']/g, c => ({
            '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;',
        })[c]);
    }

    const keyOf = name => name.toLowerCase().trim();
    const isHealthy = name => keyOf(name) in HEALTHY || keyOf(name).endsWith('(healthy)');

    function plantLabel(plantKey) {
        const plant = PLANTS[plantKey];
        return plant ? plant.name : '';
    }

    function confidenceLevel(confidence) {
        if (confidence >= 0.75) return { label: 'High confidence', cls: 'high' };
        if (confidence >= 0.45) return { label: 'Medium confidence', cls: 'medium' };
        return { label: 'Low confidence', cls: 'low' };
    }

    function reliability(score) {
        if (score === null || score === undefined) {
            return { label: 'Not measured', cls: 'unknown', text: 'This class had no examples in the test photos, so its accuracy is unknown.' };
        }
        const pct = Math.round(score * 100);
        if (score >= 0.7) return { label: 'High', cls: 'good', text: `The model scores ${pct}% (mAP50) on this class in testing.` };
        if (score >= 0.45) return { label: 'Moderate', cls: 'fair', text: `The model scores ${pct}% (mAP50) on this class in testing; double-check the symptoms below.` };
        return { label: 'Low', cls: 'weak', text: `The model scores only ${pct}% (mAP50) on this class in testing and often confuses it with similar diseases. Check the symptoms carefully.` };
    }

    const URGENCY = {
        high:   { label: 'Act quickly', cls: 'high', text: 'Spreads fast or causes serious losses.' },
        medium: { label: 'Act soon', cls: 'medium', text: 'Manageable if treated early.' },
        low:    { label: 'Monitor', cls: 'low', text: 'Usually limited damage.' },
    };

    function listHtml(items) {
        return `<ul>${items.map(i => `<li>${escapeHtml(i)}</li>`).join('')}</ul>`;
    }

    /** Full information block for a disease (used in results and the library). */
    function diseaseInfoHtml(info) {
        return `
            <p class="info-summary">${escapeHtml(info.summary)}</p>
            <div class="info-columns">
                <div class="info-block">
                    <h4><svg class="icon icon-sm" aria-hidden="true"><use href="#i-scan"/></svg> Symptoms to check</h4>
                    ${listHtml(info.symptoms)}
                </div>
                <div class="info-block">
                    <h4><svg class="icon icon-sm" aria-hidden="true"><use href="#i-leaf"/></svg> Treatment</h4>
                    ${listHtml(info.treatment)}
                </div>
                <div class="info-block">
                    <h4><svg class="icon icon-sm" aria-hidden="true"><use href="#i-lock"/></svg> Prevention</h4>
                    ${listHtml(info.prevention)}
                </div>
            </div>`;
    }

    function factsHtml(info) {
        const urgency = URGENCY[info.urgency];
        const plants = info.plants.map(plantLabel).join(', ');
        return `
            <div class="fact-row">
                <span class="fact"><span class="fact-label">Plant</span>${escapeHtml(plants)}</span>
                <span class="fact"><span class="fact-label">Cause</span>${escapeHtml(info.type)}</span>
                <span class="fact"><span class="fact-label">Pathogen</span><em>${escapeHtml(info.pathogen)}</em></span>
                <span class="fact urgency-${urgency.cls}" title="${escapeHtml(urgency.text)}"><span class="fact-label">Urgency</span>${escapeHtml(urgency.label)}</span>
            </div>`;
    }

    // ============================================================
    // Static content built from the knowledge base
    // ============================================================

    function buildPlantTags() {
        document.getElementById('plantTags').innerHTML = Object.values(PLANTS)
            .map(p => `<span class="plant-tag">${escapeHtml(p.name)}</span>`).join('');
    }

    function buildLibrary() {
        const grid = document.getElementById('libraryGrid');
        const detail = document.getElementById('libraryDetail');

        const byPlant = {};
        Object.keys(PLANTS).forEach(k => { byPlant[k] = { diseases: [], healthy: false }; });
        Object.entries(DISEASES).forEach(([key, info]) => {
            info.plants.forEach(p => byPlant[p].diseases.push(key));
        });
        Object.values(HEALTHY).forEach(h => { byPlant[h.plant].healthy = true; });

        grid.innerHTML = Object.entries(byPlant).map(([plantKey, entry]) => {
            const plant = PLANTS[plantKey];
            const chips = entry.diseases.map(key => `
                <button type="button" class="disease-chip" data-disease="${escapeHtml(key)}">
                    ${escapeHtml(titleCase(key))}
                </button>`).join('');
            return `
                <div class="library-card">
                    <h3>${escapeHtml(plant.name)}</h3>
                    <div class="chip-row">
                        ${chips}
                        ${entry.healthy ? '<span class="healthy-chip">Healthy leaf</span>' : ''}
                    </div>
                </div>`;
        }).join('');

        grid.addEventListener('click', (e) => {
            const chip = e.target.closest('.disease-chip');
            if (!chip) return;
            const key = chip.dataset.disease;
            const info = DISEASES[key];
            const rel = reliability(info.modelScore);
            grid.querySelectorAll('.disease-chip').forEach(c => c.classList.toggle('active', c === chip));
            detail.innerHTML = `
                <div class="detail-header">
                    <h3>${escapeHtml(titleCase(key))}</h3>
                    <button type="button" class="detail-close" aria-label="Close">&times;</button>
                </div>
                ${factsHtml(info)}
                <p class="reliability-line reliability-${rel.cls}">Model reliability: <strong>${rel.label}</strong> · ${escapeHtml(rel.text)}</p>
                ${diseaseInfoHtml(info)}`;
            detail.classList.remove('state-hidden');
            detail.querySelector('.detail-close').addEventListener('click', () => {
                detail.classList.add('state-hidden');
                chip.classList.remove('active');
            });
            detail.scrollIntoView({ behavior: 'smooth', block: 'nearest' });
        });
    }

    function titleCase(text) {
        return text.replace(/\b\w/g, c => c.toUpperCase());
    }

    function buildScoreList() {
        const list = document.getElementById('scoreList');
        const rows = Object.entries(DISEASES)
            .filter(([, info]) => typeof info.modelScore === 'number')
            .sort((a, b) => b[1].modelScore - a[1].modelScore);
        list.innerHTML = rows.map(([key, info]) => {
            const rel = reliability(info.modelScore);
            const pct = Math.round(info.modelScore * 100);
            return `
                <li class="score-row ${rel.cls}">
                    <span class="score-name" title="${escapeHtml(titleCase(key))}">${escapeHtml(titleCase(key))}</span>
                    <span class="score-track" aria-hidden="true"><span class="score-fill" style="width:${pct}%"></span></span>
                    <span class="score-value">${pct}%</span>
                </li>`;
        }).join('');
    }

    /** Mark the nav link of the section on screen. */
    function trackCurrentSection() {
        const links = [...document.querySelectorAll('.navbar-links a[href^="#"]')];
        const sections = links.map(a => document.querySelector(a.getAttribute('href'))).filter(Boolean);
        if (!('IntersectionObserver' in window) || sections.length === 0) return;
        const io = new IntersectionObserver((entries) => {
            entries.forEach(entry => {
                if (!entry.isIntersecting) return;
                links.forEach(a => {
                    if (a.getAttribute('href') === `#${entry.target.id}`) a.setAttribute('aria-current', 'true');
                    else a.removeAttribute('aria-current');
                });
            });
        }, { rootMargin: '-45% 0px -50% 0px' });
        sections.forEach(s => io.observe(s));
    }

    /** Light and dark theme switch; the choice is saved for the next visit. */
    function setupThemeToggle() {
        const root = document.documentElement;
        const button = document.getElementById('themeToggle');
        const meta = document.querySelector('meta[name="theme-color"]');
        const apply = (theme) => {
            root.dataset.theme = theme;
            const next = theme === 'light' ? 'dark' : 'light';
            button.setAttribute('aria-label', `Switch to ${next} theme`);
            button.title = `Switch to ${next} theme`;
            if (meta) meta.setAttribute('content', theme === 'light' ? '#f5f7f3' : '#060d09');
        };
        apply(root.dataset.theme === 'light' ? 'light' : 'dark');
        button.addEventListener('click', () => {
            const theme = root.dataset.theme === 'light' ? 'dark' : 'light';
            apply(theme);
            try { localStorage.setItem('verdant-theme', theme); } catch (e) { /* private mode */ }
        });
    }

    setupThemeToggle();
    buildPlantTags();
    buildLibrary();
    buildScoreList();
    trackCurrentSection();

    // ============================================================
    // Upload flow
    // ============================================================

    function showState(state) {
        stateUpload.classList.toggle('state-hidden', state !== 'upload');
        stateLoading.classList.toggle('state-hidden', state !== 'loading');
        stateResults.classList.toggle('state-hidden', state !== 'results');
        heroSection.style.display = state === 'upload' ? '' : 'none';
        document.body.classList.toggle('has-results', state !== 'upload');
    }

    uploadZone.addEventListener('dragenter', (e) => { e.preventDefault(); uploadZone.classList.add('drag-over'); });
    uploadZone.addEventListener('dragover', (e) => { e.preventDefault(); uploadZone.classList.add('drag-over'); });
    uploadZone.addEventListener('dragleave', () => uploadZone.classList.remove('drag-over'));
    uploadZone.addEventListener('drop', (e) => {
        e.preventDefault();
        uploadZone.classList.remove('drag-over');
        if (e.dataTransfer.files && e.dataTransfer.files[0]) processImage(e.dataTransfer.files[0]);
    });

    // Every "Check a leaf" button opens the file picker from the tool card.
    document.querySelectorAll('[data-pick]').forEach(btn => btn.addEventListener('click', () => {
        if (!stateLoading.classList.contains('state-hidden')) return;
        if (!stateResults.classList.contains('state-hidden')) resetBtn.click();
        imageInput.click();
        uploadZone.scrollIntoView({ behavior: 'smooth', block: 'center' });
    }));

    imageInput.addEventListener('change', (e) => {
        if (e.target.files && e.target.files[0]) processImage(e.target.files[0]);
    });

    resetBtn.addEventListener('click', () => {
        imageInput.value = '';
        sourceImage.removeAttribute('src');
        const ctx = detectionCanvas.getContext('2d');
        ctx.clearRect(0, 0, detectionCanvas.width, detectionCanvas.height);
        detectionsGrid.innerHTML = '';
        resultSummary.innerHTML = '';
        showState('upload');
        window.scrollTo({ top: 0, behavior: 'smooth' });
    });

    /** Show what is happening while the request runs; explain slow wake-ups. */
    function startLoadingMessages() {
        const started = performance.now();
        const steps = [
            [0,  'Analyzing your leaf...', 'Uploading the image'],
            [2,  'Analyzing your leaf...', 'Running the AI model on the image'],
            [10, 'Waking up the server...', 'The free server sleeps when nobody is using it. Starting it and loading the model can take up to a minute.'],
            [45, 'Almost there...', 'Still loading the model. Thanks for waiting!'],
        ];
        const tick = () => {
            const seconds = (performance.now() - started) / 1000;
            const [, title, sub] = steps.filter(s => seconds >= s[0]).pop();
            loadingText.textContent = title;
            loadingSubtext.textContent = sub;
            loadingTimer.textContent = `${Math.floor(seconds)} s`;
        };
        tick();
        const id = setInterval(tick, 500);
        return () => clearInterval(id);
    }

    function loadPreview(file) {
        return new Promise((resolve, reject) => {
            const url = URL.createObjectURL(file);
            sourceImage.onload = () => resolve();
            sourceImage.onerror = () => reject(new Error('This file could not be opened as an image.'));
            sourceImage.src = url;
        });
    }

    async function processImage(file) {
        if (file.size > MAX_UPLOAD_BYTES) {
            showToast('This image is larger than 10 MB. Please choose a smaller photo.');
            imageInput.value = '';
            return;
        }

        showState('loading');
        const stopMessages = startLoadingMessages();
        const started = performance.now();

        try {
            const preview = loadPreview(file);
            const formData = new FormData();
            formData.append('image', file);

            let response;
            try {
                response = await fetch(API_URL, { method: 'POST', body: formData });
            } catch (networkError) {
                console.error('Error contacting backend:', networkError);
                throw new Error('Could not reach the server. Check your connection and try again.');
            }

            const data = await response.json().catch(() => ({}));
            if (!response.ok) {
                // The backend explains what went wrong (bad file, model not installed, ...).
                throw new Error(data.error || `Server error (${response.status}). Please try again.`);
            }

            await preview;
            const elapsed = (performance.now() - started) / 1000;
            showState('results');
            // Size the canvas to the image only now that the image has loaded.
            detectionCanvas.width = sourceImage.naturalWidth;
            detectionCanvas.height = sourceImage.naturalHeight;
            renderDetections(data.detections || [], elapsed);
        } catch (error) {
            console.error('Error processing image:', error);
            showState('upload');
            showToast(error.message);
        } finally {
            stopMessages();
            imageInput.value = '';
        }
    }

    // ============================================================
    // Results
    // ============================================================

    function renderDetections(detections, elapsed) {
        const ctx = detectionCanvas.getContext('2d');
        ctx.clearRect(0, 0, detectionCanvas.width, detectionCanvas.height);
        detectionsGrid.innerHTML = '';

        const filtered = detections.filter(d => d.confidence >= CONFIDENCE_THRESHOLD);
        const diseases = filtered.filter(d => !isHealthy(d.class_name)).sort((a, b) => b.confidence - a.confidence);
        const healthy = filtered.filter(d => isHealthy(d.class_name)).sort((a, b) => b.confidence - a.confidence);

        let status;
        if (filtered.length === 0) status = { cls: 'none', icon: 'help', text: 'Nothing recognised' };
        else if (diseases.length === 0) status = { cls: 'healthy', icon: 'check', text: 'Healthy leaf' };
        else status = { cls: 'disease', icon: 'alert', text: 'Disease detected' };

        const leafCount = filtered.length;
        resultSummary.innerHTML = `
            <span class="summary-status summary-${status.cls}"><svg class="icon icon-sm" aria-hidden="true"><use href="#i-${status.icon}"/></svg> ${status.text}</span>
            <span class="summary-item"><strong>${leafCount}</strong> ${leafCount === 1 ? 'leaf' : 'leaves'} found</span>
            <span class="summary-item">Analysed in <strong>${elapsed.toFixed(1)} s</strong></span>
            <span class="summary-item">${sourceImage.naturalWidth} × ${sourceImage.naturalHeight} px</span>`;

        if (filtered.length === 0) {
            renderNothingFound();
            return;
        }

        const ordered = [...diseases, ...healthy];
        drawBoundingBoxes(ctx, ordered);

        if (diseases.length === 0) {
            renderHealthyResult(healthy[0]);
            healthy.slice(1).forEach((det, i) => detectionsGrid.appendChild(createDetectionCard(det, i + 1)));
            return;
        }

        detectionsGrid.appendChild(createPrimaryDiagnosisCard(diseases[0]));

        const others = [...diseases.slice(1), ...healthy];
        if (others.length > 0) {
            const divider = document.createElement('div');
            divider.className = 'other-possibilities-header';
            divider.style.cssText = 'grid-column: 1 / -1;';
            divider.innerHTML = '<span class="other-label">Other detections in this photo</span>';
            detectionsGrid.appendChild(divider);
            others.forEach((det, index) => detectionsGrid.appendChild(createDetectionCard(det, index + 1)));
        }
    }

    function drawBoundingBoxes(ctx, detections) {
        detections.forEach((det, index) => {
            const { x1, y1, x2, y2, class_name, confidence } = det;
            const color = isHealthy(class_name) ? HEALTHY_COLOR : BOX_COLORS[index % BOX_COLORS.length];

            ctx.shadowColor = color;
            ctx.shadowBlur = 15;
            ctx.strokeStyle = color;
            ctx.lineWidth = Math.max(3, detectionCanvas.width / 250);
            ctx.strokeRect(x1, y1, x2 - x1, y2 - y1);
            ctx.shadowBlur = 0;

            const label = `${class_name} (${(confidence * 100).toFixed(1)}%)`;
            const fontSize = Math.max(14, detectionCanvas.width / 55);
            ctx.font = `600 ${fontSize}px 'Outfit', sans-serif`;
            const textW = ctx.measureText(label).width + 16;
            const textH = fontSize + 10;

            // Put the label above the box, or inside it when the box touches the top edge.
            const ly = y1 - textH >= 0 ? y1 - textH : y1;
            const lx = Math.min(x1, Math.max(0, detectionCanvas.width - textW));
            ctx.fillStyle = color;
            roundRect(ctx, lx, ly, textW, textH, 6);
            ctx.fill();
            ctx.fillStyle = '#ffffff';
            ctx.fillText(label, lx + 8, ly + textH - 7);
        });
    }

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

    function confidenceHtml(det, large) {
        const pct = (det.confidence * 100).toFixed(1);
        const level = confidenceLevel(det.confidence);
        return `
            <div class="primary-confidence-row">
                <span class="${large ? 'primary-confidence-pct' : 'detection-confidence-value'}">${pct}%</span>
                <span class="severity-badge conf-${level.cls}" title="How sure the model is about this label. It does not measure how severe the disease is.">${level.label}</span>
            </div>
            <div class="confidence-bar-track">
                <div class="confidence-bar-fill ${level.cls}" style="width:${pct}%"></div>
            </div>`;
    }

    function createPrimaryDiagnosisCard(det) {
        const info = DISEASES[keyOf(det.class_name)];
        const card = document.createElement('div');
        card.className = 'primary-diagnosis-card';
        card.style.cssText = 'grid-column: 1 / -1;';

        if (!info) {
            card.innerHTML = `
                <div class="primary-badge"><svg class="icon icon-sm" aria-hidden="true"><use href="#i-scan"/></svg> Primary diagnosis</div>
                <h3 class="primary-disease-name">${escapeHtml(det.class_name)}</h3>
                ${confidenceHtml(det, true)}
                <div class="detection-tip"><strong>Recommended action:</strong> Monitor the plant closely and consult a local agricultural extension service.</div>`;
            return card;
        }

        const rel = reliability(info.modelScore);
        const lowConfidence = det.confidence < 0.45;
        card.innerHTML = `
            <div class="primary-badge"><svg class="icon icon-sm" aria-hidden="true"><use href="#i-scan"/></svg> Primary diagnosis</div>
            <h3 class="primary-disease-name">${escapeHtml(det.class_name)}</h3>
            ${confidenceHtml(det, true)}
            ${factsHtml(info)}
            <p class="reliability-line reliability-${rel.cls}">Model reliability for this disease: <strong>${rel.label}</strong> · ${escapeHtml(rel.text)}</p>
            ${lowConfidence ? '<p class="caution-line"><svg class="icon icon-sm" aria-hidden="true"><use href="#i-alert"/></svg> The model is not very sure about this result. Compare the symptoms below with your plant, or try a clearer photo.</p>' : ''}
            ${diseaseInfoHtml(info)}`;
        return card;
    }

    function createDetectionCard(det, index) {
        const healthy = isHealthy(det.class_name);
        const color = healthy ? HEALTHY_COLOR : BOX_COLORS[index % BOX_COLORS.length];
        const info = DISEASES[keyOf(det.class_name)];

        const card = document.createElement('div');
        card.className = 'detection-card';
        card.innerHTML = `
            <div class="detection-card-header">
                <div class="detection-info">
                    <div class="detection-color-dot" style="background:${color}; color:${color}"></div>
                    <span class="detection-name">${escapeHtml(det.class_name)}</span>
                </div>
            </div>
            ${confidenceHtml(det, false)}
            ${healthy ? '<div class="severity-row"><span class="severity-badge low"><svg class="icon icon-sm" aria-hidden="true"><use href="#i-check"/></svg> Healthy</span></div>' : ''}
            ${info ? `
                <details class="card-details">
                    <summary>About this disease</summary>
                    ${factsHtml(info)}
                    ${diseaseInfoHtml(info)}
                </details>` : ''}`;
        return card;
    }

    function renderHealthyResult(det) {
        const entry = HEALTHY[keyOf(det.class_name)];
        const plant = entry ? PLANTS[entry.plant] : null;
        const rel = reliability(entry ? entry.modelScore : null);
        const block = document.createElement('div');
        block.className = 'healthy-result';
        block.style.cssText = 'grid-column: 1 / -1;';
        block.innerHTML = `
            <div class="healthy-icon">
                <svg fill="none" stroke="currentColor" viewBox="0 0 24 24">
                    <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M5 13l4 4L19 7"></path>
                </svg>
            </div>
            <h3 class="healthy-title">${plant ? `Healthy ${escapeHtml(plant.name.toLowerCase())} leaf` : 'Healthy leaf'}</h3>
            <p class="healthy-subtitle">No disease found, with ${(det.confidence * 100).toFixed(1)}% confidence. Keep up the good care.</p>
            <p class="healthy-note">Model reliability for this class: <strong>${rel.label}</strong>. Keep checking leaves regularly,
            especially the undersides and older lower leaves, where many diseases start.</p>`;
        detectionsGrid.appendChild(block);
    }

    function renderNothingFound() {
        detectionsGrid.innerHTML = `
            <div class="nothing-result" style="grid-column: 1 / -1;">
                <div class="nothing-icon"><svg class="icon" aria-hidden="true"><use href="#i-help"/></svg></div>
                <h3 class="nothing-title">No known leaf recognised</h3>
                <p class="nothing-subtitle">The model could not find a leaf from one of the 13 supported plants in this photo.
                This does <strong>not</strong> mean the plant is healthy.</p>
                <ul class="nothing-tips">
                    <li>Check that the plant is one of the supported plants listed above</li>
                    <li>Move closer so one leaf fills most of the photo</li>
                    <li>Use daylight, keep the leaf in focus, and avoid busy backgrounds</li>
                </ul>
            </div>`;
    }

    // --- Toast notification ---
    function showToast(message) {
        const toast = document.createElement('div');
        toast.className = 'toast';
        toast.setAttribute('role', 'alert');
        toast.textContent = message;
        document.body.appendChild(toast);
        setTimeout(() => {
            toast.style.opacity = '0';
            setTimeout(() => toast.remove(), 400);
        }, 5000);
    }
});
