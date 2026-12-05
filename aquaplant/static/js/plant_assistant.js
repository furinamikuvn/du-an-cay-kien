/**
 * AI Desk Scanner & Aquatic Tank Composite Renderer (plant_assistant.html)
 * CSP-compliant external script: no inline <script> or HTML style attributes required.
 */
(function () {
    'use strict';

    const tabAiBtn = document.getElementById('tab-btn-ai');
    const tabFilterBtn = document.getElementById('tab-btn-filter');
    const panelAi = document.getElementById('panel-ai');
    const panelFilter = document.getElementById('panel-filter');

    function switchTab(mode) {
        if (!panelAi || !panelFilter || !tabAiBtn || !tabFilterBtn) return;
        const isAi = mode === 'ai';
        panelAi.classList.toggle('hidden', !isAi);
        panelFilter.classList.toggle('hidden', isAi);

        tabAiBtn.setAttribute('aria-selected', isAi ? 'true' : 'false');
        tabFilterBtn.setAttribute('aria-selected', isAi ? 'false' : 'true');

        tabAiBtn.className = isAi
            ? 'px-3.5 py-2 text-xs font-bold transition flex items-center gap-1.5 bg-[#3D6B4E] text-white shadow-sm'
            : 'px-3.5 py-2 text-xs font-bold transition flex items-center gap-1.5 text-slate-700 hover:text-slate-900';

        tabFilterBtn.className = !isAi
            ? 'px-3.5 py-2 text-xs font-bold transition flex items-center gap-1.5 bg-[#3D6B4E] text-white shadow-sm'
            : 'px-3.5 py-2 text-xs font-bold transition flex items-center gap-1.5 text-slate-700 hover:text-slate-900';
    }

    if (tabAiBtn && tabFilterBtn) {
        tabAiBtn.addEventListener('click', function () { switchTab('ai'); });
        tabFilterBtn.addEventListener('click', function () { switchTab('filter'); });
    }

    const scanForm = document.getElementById('ai-scan-form');
    if (!scanForm) return;

    const scanUrl = scanForm.dataset.scanUrl || '/api/ai-desk-scan/';
    const renderUrl = scanForm.dataset.renderUrl || '/api/ai-desk-render/';
    const IS_USER_AUTHENTICATED = scanForm.dataset.authenticated === '1';

    const imageInput = document.getElementById('desk-image-input');
    const dropzone = document.getElementById('desk-dropzone');
    const placeholder = document.getElementById('dropzone-placeholder');
    const previewWrap = document.getElementById('dropzone-preview-wrap');
    const previewImg = document.getElementById('dropzone-preview-img');
    const fileLabel = document.getElementById('dropzone-file-label');

    const scanErrorBox = document.getElementById('ai-scan-error');
    const scanBtn = document.getElementById('ai-scan-submit-btn');
    const emptyState = document.getElementById('ai-empty-state');
    const loadingState = document.getElementById('ai-loading-state');
    const resultBox = document.getElementById('ai-result-container');

    const renderBtn = document.getElementById('ai-render-btn');
    const renderErrBox = document.getElementById('ai-render-error');
    const renderLoading = document.getElementById('ai-render-loading');
    const renderResultWrap = document.getElementById('ai-render-result-wrap');

    let selectedFile = null;
    let previewDataUrl = '';
    let activeRenderContextToken = '';
    let latestScanData = null;
    let activePresetId = null;
    let activePresetData = null;
    let activePlacementPos = 'auto';
    let activeTankScale = 'balanced';
    let activeRenderMode = 'custom_plants';
    let selectedPlantIds = new Set();
    let recommendedPlantList = [];
    let latestRenderedDataUrl = '';
    let aiDefaultBox = [350, 250, 750, 750];
    let currentPlacementBox = [350, 250, 750, 750];
    let activeTabletopBox = null;
    let activePreferredZone = 'center';
    let activeTankAspect = 0.66;
    const PENDING_SCAN_STORAGE_KEY = 'aquaplant_pending_ai_scan';

    const placementStage = document.getElementById('ai-annotated-stage');
    const placementOverlay = document.getElementById('ai-placement-overlay');
    const placementLabel = document.getElementById('ai-placement-label');
    const placementResizeHandle = document.getElementById('ai-placement-resize');
    const resetBoxBtn = document.getElementById('ai-reset-box-btn');

    function parseTankAspectRatio(sizeText) {
        const nums = String(sizeText || '').match(/\d{2,3}/g) || [];
        const valid = nums.map(Number).filter(function (n) { return n >= 10 && n <= 200; });
        if (valid.length >= 3 && valid[0] > 0) {
            return Math.max(0.55, Math.min(0.85, valid[2] / valid[0]));
        }
        return 0.66;
    }

    function computeBoxFromTabletop(tabletopBox, zone, scale) {
        if (!Array.isArray(tabletopBox) || tabletopBox.length !== 4) return null;
        const tYmin = Math.max(0, Math.min(980, Number(tabletopBox[0]) || 0));
        const tXmin = Math.max(0, Math.min(980, Number(tabletopBox[1]) || 0));
        const tYmax = Math.max(tYmin + 20, Math.min(1000, Number(tabletopBox[2]) || 0));
        const tXmax = Math.max(tXmin + 80, Math.min(1000, Number(tabletopBox[3]) || 0));
        const tableW = tXmax - tXmin;
        const tableD = tYmax - tYmin;
        if (tableW < 80) return null;

        const effDepth = Math.min(tableD, 160);
        let ymax = Math.min(980, tYmin + Math.max(18, Math.round(effDepth * 0.72)));

        const scaleMap = { compact: 0.34, balanced: 0.44, statement: 0.58 };
        const rawW = Math.round(tableW * (scaleMap[scale] || 0.44));
        let boxW;
        if (tableW >= 260) {
            const minW = Math.max(160, Math.round(tableW * 0.30));
            const maxW = Math.min(580, Math.round(tableW * 0.65));
            boxW = Math.max(minW, Math.min(maxW, rawW));
        } else {
            boxW = Math.max(80, Math.min(tableW, Math.round(tableW * 0.75)));
        }

        const boxH = Math.max(130, Math.min(320, Math.round(boxW * activeTankAspect)));
        const ymin = Math.max(25, ymax - boxH);
        if (ymin >= ymax - 50) ymax = Math.min(980, ymin + 130);

        const margin = Math.max(10, Math.round(tableW * 0.08));
        const effZone = zone === 'auto' ? (activePreferredZone || 'center') : zone;
        let xmin;
        if (effZone === 'left') {
            xmin = tXmin + margin;
        } else if (effZone === 'right') {
            xmin = tXmax - boxW - margin;
        } else {
            xmin = tXmin + Math.floor((tableW - boxW) / 2);
        }
        xmin = Math.max(tXmin, Math.min(tXmax - boxW, xmin));
        return [ymin, xmin, ymax, xmin + boxW];
    }

    function syncOverlayFromControls() {
        if (!activeTabletopBox) return;
        const nextBox = computeBoxFromTabletop(activeTabletopBox, activePlacementPos, activeTankScale);
        if (nextBox) {
            applyPlacementBox(nextBox);
            if (resetBoxBtn) {
                resetBoxBtn.classList.toggle('hidden', !isBoxModified(currentPlacementBox, aiDefaultBox));
            }
        }
    }

    function applyPlacementBox(box) {
        if (!placementOverlay || !Array.isArray(box) || box.length !== 4) return;
        const ymin = Math.max(0, Math.min(920, Math.round(Number(box[0]) || 0)));
        const xmin = Math.max(0, Math.min(920, Math.round(Number(box[1]) || 0)));
        const ymax = Math.max(ymin + 80, Math.min(1000, Math.round(Number(box[2]) || 0)));
        const xmax = Math.max(xmin + 80, Math.min(1000, Math.round(Number(box[3]) || 0)));
        currentPlacementBox = [ymin, xmin, ymax, xmax];
        placementOverlay.style.top = (ymin / 10) + '%';
        placementOverlay.style.left = (xmin / 10) + '%';
        placementOverlay.style.height = ((ymax - ymin) / 10) + '%';
        placementOverlay.style.width = ((xmax - xmin) / 10) + '%';
        if (placementLabel) {
            placementLabel.className = ymin < 70
                ? 'absolute top-0 left-0 bg-[#2F5C3E] text-white text-[10px] font-bold px-2 py-0.5 shadow-sm whitespace-nowrap pointer-events-none'
                : 'absolute bottom-full mb-1 left-0 bg-[#2F5C3E] text-white text-[10px] font-bold px-2 py-0.5 shadow-sm whitespace-nowrap pointer-events-none';
        }
    }

    function isBoxModified(a, b) {
        if (!Array.isArray(a) || !Array.isArray(b) || a.length !== 4 || b.length !== 4) return false;
        return a[0] !== b[0] || a[1] !== b[1] || a[2] !== b[2] || a[3] !== b[3];
    }

    if (resetBoxBtn) {
        resetBoxBtn.addEventListener('click', function () {
            applyPlacementBox(aiDefaultBox);
            resetBoxBtn.classList.add('hidden');
        });
    }

    if (placementStage && placementOverlay) {
        let dragState = null;

        function startDrag(mode, e) {
            e.preventDefault();
            e.stopPropagation();
            const rect = placementStage.getBoundingClientRect();
            if (!rect.width || !rect.height) return;
            dragState = {
                mode: mode,
                startX: e.clientX,
                startY: e.clientY,
                stageW: rect.width,
                stageH: rect.height,
                startBox: currentPlacementBox.slice(),
            };
        }

        placementOverlay.addEventListener('pointerdown', function (e) {
            if (placementResizeHandle && e.target === placementResizeHandle) return;
            startDrag('move', e);
        });

        if (placementResizeHandle) {
            placementResizeHandle.addEventListener('pointerdown', function (e) {
                startDrag('resize', e);
            });
        }

        window.addEventListener('pointermove', function (e) {
            if (!dragState) return;
            const dx = Math.round(((e.clientX - dragState.startX) / dragState.stageW) * 1000);
            const dy = Math.round(((e.clientY - dragState.startY) / dragState.stageH) * 1000);
            const b = dragState.startBox;
            if (dragState.mode === 'move') {
                const bh = b[2] - b[0];
                const bw = b[3] - b[1];
                const ny = Math.max(0, Math.min(1000 - bh, b[0] + dy));
                const nx = Math.max(0, Math.min(1000 - bw, b[1] + dx));
                applyPlacementBox([ny, nx, ny + bh, nx + bw]);
            } else {
                const nyMax = Math.max(b[0] + 80, Math.min(1000, b[2] + dy));
                const nxMax = Math.max(b[1] + 80, Math.min(1000, b[3] + dx));
                applyPlacementBox([b[0], b[1], nyMax, nxMax]);
            }
            if (resetBoxBtn) {
                resetBoxBtn.classList.toggle('hidden', !isBoxModified(currentPlacementBox, aiDefaultBox));
            }
        });

        window.addEventListener('pointerup', function () {
            dragState = null;
        });
    }

    function savePendingScan() {
        if (!latestScanData || !activeRenderContextToken) return;
        try {
            sessionStorage.setItem(PENDING_SCAN_STORAGE_KEY, JSON.stringify({
                savedAt: Date.now(),
                scanData: latestScanData,
                previewDataUrl: previewDataUrl || '',
            }));
        } catch (_) {}
    }

    function clearPendingScan() {
        try { sessionStorage.removeItem(PENDING_SCAN_STORAGE_KEY); } catch (_) {}
    }

    function bindPillGroup(selector, dataKey, onChange) {
        const btns = Array.from(document.querySelectorAll(selector));
        btns.forEach(function (btn) {
            btn.addEventListener('click', function () {
                const val = btn.dataset[dataKey];
                if (!val) return;
                onChange(val);
                btns.forEach(function (b) {
                    const isActive = b.dataset[dataKey] === val;
                    b.className = isActive
                        ? 'px-2.5 py-1 border border-[#3D6B4E] bg-[#3D6B4E] text-white font-bold transition'
                        : 'px-2.5 py-1 border border-slate-300 bg-white text-slate-700 hover:border-[#3D6B4E] font-semibold transition';
                });
            });
        });
    }

    bindPillGroup('.ai-pos-btn', 'pos', function (v) {
        activePlacementPos = v;
        syncOverlayFromControls();
    });
    bindPillGroup('.ai-scale-btn', 'scale', function (v) {
        activeTankScale = v;
        syncOverlayFromControls();
    });

    const sliderRange = document.getElementById('ai-slider-range');
    const sliderBeforeLayer = document.getElementById('ai-slider-before-layer');
    const sliderDivider = document.getElementById('ai-slider-divider');
    const sliderStage = document.getElementById('ai-slider-stage');
    const sideBySideStage = document.getElementById('ai-sidebyside-stage');
    const btnModeSlider = document.getElementById('btn-mode-slider');
    const btnModeSide = document.getElementById('btn-mode-sidebyside');
    const lightboxModal = document.getElementById('ai-lightbox-modal');
    const lightboxImg = document.getElementById('ai-lightbox-img');
    const lightboxOpenBtn = document.getElementById('ai-lightbox-open');
    const lightboxCloseBtn = document.getElementById('ai-lightbox-close');

    function updateSplitSlider(pct) {
        const safePct = Math.max(0, Math.min(100, Number(pct) || 50));
        if (sliderBeforeLayer) sliderBeforeLayer.style.clipPath = 'inset(0 ' + (100 - safePct) + '% 0 0)';
        if (sliderDivider) sliderDivider.style.left = safePct + '%';
    }
    if (sliderRange) {
        sliderRange.addEventListener('input', function (e) { updateSplitSlider(e.target.value); });
    }

    function setCompareMode(mode) {
        const isSlider = mode === 'slider';
        if (sliderStage) sliderStage.classList.toggle('hidden', !isSlider);
        if (sideBySideStage) sideBySideStage.classList.toggle('hidden', isSlider);
        if (btnModeSlider) {
            btnModeSlider.className = isSlider
                ? 'px-3 py-1 bg-white text-[#2F5C3E] font-bold shadow-sm transition'
                : 'px-3 py-1 text-slate-600 hover:text-slate-900 font-semibold transition';
        }
        if (btnModeSide) {
            btnModeSide.className = !isSlider
                ? 'px-3 py-1 bg-white text-[#2F5C3E] font-bold shadow-sm transition'
                : 'px-3 py-1 text-slate-600 hover:text-slate-900 font-semibold transition';
        }
    }
    if (btnModeSlider) btnModeSlider.addEventListener('click', function () { setCompareMode('slider'); });
    if (btnModeSide) btnModeSide.addEventListener('click', function () { setCompareMode('sidebyside'); });

    function openLightbox() {
        if (!lightboxModal || !lightboxImg || !latestRenderedDataUrl) return;
        lightboxImg.src = latestRenderedDataUrl;
        lightboxModal.classList.remove('hidden');
    }
    function closeLightbox() {
        if (lightboxModal) lightboxModal.classList.add('hidden');
    }
    if (lightboxOpenBtn) lightboxOpenBtn.addEventListener('click', openLightbox);
    if (lightboxCloseBtn) lightboxCloseBtn.addEventListener('click', closeLightbox);
    const compareAfterImg = document.getElementById('ai-compare-after');
    if (compareAfterImg) compareAfterImg.addEventListener('click', openLightbox);
    if (lightboxModal) {
        lightboxModal.addEventListener('click', function (e) {
            if (e.target === lightboxModal) closeLightbox();
        });
        document.addEventListener('keydown', function (e) {
            if (e.key === 'Escape') closeLightbox();
        });
    }

    function getCsrfToken() {
        const inp = scanForm.querySelector('input[name="csrfmiddlewaretoken"]');
        return inp ? inp.value : '';
    }

    async function parseJsonResponse(resp) {
        const rawText = await resp.text();
        try {
            return JSON.parse(rawText);
        } catch (_) {
            if (resp.status === 403) {
                return {
                    success: false,
                    message: 'Phiên làm việc đã hết hạn hoặc thiếu xác thực bảo mật. Vui lòng tải lại trang rồi thử lại.',
                };
            }
            if (resp.status === 413) {
                return {
                    success: false,
                    message: 'Tệp ảnh quá lớn so với giới hạn máy chủ. Vui lòng chọn ảnh gọn hơn.',
                };
            }
            if (resp.status === 502 || resp.status === 503 || resp.status === 504) {
                return {
                    success: false,
                    message: 'Máy chủ AI đang quá tải hoặc phản hồi chậm (HTTP ' + resp.status + '). Vui lòng đợi vài giây rồi thử lại.',
                };
            }
            if (resp.status >= 500) {
                return {
                    success: false,
                    message: 'Máy chủ gặp sự cố nội bộ khi xử lý yêu cầu (HTTP ' + resp.status + '). Vui lòng thử lại sau ít phút.',
                };
            }
            return {
                success: false,
                message: 'Phản hồi từ máy chủ không đúng định dạng (HTTP ' + resp.status + '). Vui lòng thử lại.',
            };
        }
    }

    function showScanError(msg) {
        scanErrorBox.textContent = msg;
        scanErrorBox.classList.remove('hidden');
    }

    function clearScanError() {
        scanErrorBox.textContent = '';
        scanErrorBox.classList.add('hidden');
    }

    function updateQuotaBadges(quota) {
        if (!quota) return;
        const mBadge = document.getElementById('quota-monthly-badge');
        const uBadge = document.getElementById('quota-user-badge');
        if (mBadge) {
            mBadge.textContent = 'còn ' + quota.monthly_remaining + '/' + quota.monthly_cap + ' ảnh';
        }
        if (uBadge) {
            uBadge.textContent = 'còn ' + quota.user_remaining_today + '/' + quota.user_daily_cap + ' lượt';
        }
    }

    function handleChosenFile(file) {
        if (!file) return;
        selectedFile = file;
        clearScanError();

        const reader = new FileReader();
        reader.onload = function (ev) {
            previewDataUrl = ev.target.result || '';
            previewImg.src = previewDataUrl;
            fileLabel.textContent = file.name + ' (' + Math.max(1, Math.round(file.size / 1024)) + ' KB)';
            placeholder.classList.add('hidden');
            previewWrap.classList.remove('hidden');
        };
        reader.readAsDataURL(file);
    }

    imageInput.addEventListener('change', function (e) {
        if (e.target.files && e.target.files[0]) {
            handleChosenFile(e.target.files[0]);
        }
    });

    dropzone.addEventListener('dragover', function (e) {
        e.preventDefault();
        dropzone.classList.add('border-[#3D6B4E]', 'bg-[#EEF5F0]/50');
    });
    dropzone.addEventListener('dragleave', function () {
        dropzone.classList.remove('border-[#3D6B4E]', 'bg-[#EEF5F0]/50');
    });
    dropzone.addEventListener('drop', function (e) {
        e.preventDefault();
        dropzone.classList.remove('border-[#3D6B4E]', 'bg-[#EEF5F0]/50');
        if (e.dataTransfer && e.dataTransfer.files && e.dataTransfer.files[0]) {
            handleChosenFile(e.dataTransfer.files[0]);
        }
    });

    function downscaleImageFile(file) {
        return new Promise(function (resolve) {
            const img = new Image();
            const objUrl = URL.createObjectURL(file);
            img.onload = function () {
                try {
                    const maxDim = 1024;
                    let w = img.naturalWidth || img.width;
                    let h = img.naturalHeight || img.height;
                    if (!w || !h || (w <= maxDim && h <= maxDim && file.size <= 350000)) {
                        URL.revokeObjectURL(objUrl);
                        resolve(file);
                        return;
                    }
                    if (w > h && w > maxDim) {
                        h = Math.round((h * maxDim) / w);
                        w = maxDim;
                    } else if (h >= w && h > maxDim) {
                        w = Math.round((w * maxDim) / h);
                        h = maxDim;
                    }
                    const canvas = document.createElement('canvas');
                    canvas.width = w;
                    canvas.height = h;
                    const ctx = canvas.getContext('2d');
                    ctx.drawImage(img, 0, 0, w, h);
                    canvas.toBlob(function (blob) {
                        URL.revokeObjectURL(objUrl);
                        if (blob) {
                            resolve(new File([blob], 'desk_scan.jpg', { type: 'image/jpeg' }));
                        } else {
                            resolve(file);
                        }
                    }, 'image/jpeg', 0.80);
                } catch (_) {
                    URL.revokeObjectURL(objUrl);
                    resolve(file);
                }
            };
            img.onerror = function () {
                URL.revokeObjectURL(objUrl);
                resolve(file);
            };
            img.src = objUrl;
        });
    }

    function updateCustomPlantsSummary() {
        const countBadge = document.getElementById('ai-selected-plants-count');
        const summaryBox = document.getElementById('ai-custom-plants-summary');
        const chosen = recommendedPlantList.filter(function (p) { return selectedPlantIds.has(p.id); });
        if (countBadge) {
            countBadge.textContent = 'Đã chọn ' + chosen.length + ' cây để phối vào bể';
        }
        if (summaryBox) {
            summaryBox.textContent = '';
            if (chosen.length === 0) {
                const warn = document.createElement('span');
                warn.className = 'text-rose-700 font-semibold';
                warn.textContent = 'Bạn chưa tích chọn cây nào. Hãy tích ít nhất 1 loài cây ở mục trên hoặc chuyển sang chế độ ghép Combo có sẵn.';
                summaryBox.appendChild(warn);
            } else {
                const label = document.createElement('strong');
                label.textContent = 'Các cây sẽ dựng vào bể: ';
                summaryBox.appendChild(label);
                summaryBox.appendChild(document.createTextNode(
                    chosen.map(function (p) {
                        return p.name + (p.layer_role ? ' (' + p.layer_role + ')' : '');
                    }).join(' · ')
                ));
            }
        }
    }

    function setRenderMode(mode) {
        activeRenderMode = mode === 'preset' ? 'preset' : 'custom_plants';
        const btnPlants = document.getElementById('btn-render-mode-plants');
        const btnPreset = document.getElementById('btn-render-mode-preset');
        const customSummary = document.getElementById('ai-custom-plants-summary');
        const presetWrap = document.getElementById('ai-preset-picker-wrap');
        const btnLabel = document.getElementById('ai-render-btn-label');

        const isPlants = activeRenderMode === 'custom_plants';
        if (btnPlants) {
            btnPlants.className = isPlants
                ? 'px-3 py-1.5 border border-[#3D6B4E] bg-[#3D6B4E] text-white font-bold transition cursor-pointer'
                : 'px-3 py-1.5 border border-slate-300 bg-white text-slate-700 hover:border-[#3D6B4E] font-semibold transition cursor-pointer';
        }
        if (btnPreset) {
            btnPreset.className = !isPlants
                ? 'px-3 py-1.5 border border-[#3D6B4E] bg-[#3D6B4E] text-white font-bold transition cursor-pointer'
                : 'px-3 py-1.5 border border-slate-300 bg-white text-slate-700 hover:border-[#3D6B4E] font-semibold transition cursor-pointer';
        }
        if (customSummary) customSummary.classList.toggle('hidden', !isPlants);
        if (presetWrap) {
            const hasPresets = Boolean(presetWrap.dataset.hasPresets === '1');
            presetWrap.classList.toggle('hidden', isPlants || !hasPresets);
        }
        if (btnLabel) {
            btnLabel.textContent = isPlants ? 'Dựng Bể Theo Các Cây Đã Chọn' : 'Ghép Mẫu Combo Này Lên Bàn';
        }
        updateCustomPlantsSummary();
    }

    const modePlantsBtn = document.getElementById('btn-render-mode-plants');
    const modePresetBtn = document.getElementById('btn-render-mode-preset');
    if (modePlantsBtn) modePlantsBtn.addEventListener('click', function () { setRenderMode('custom_plants'); });
    if (modePresetBtn) modePresetBtn.addEventListener('click', function () { setRenderMode('preset'); });

    function buildProductCard(prod, csrfToken, isSelected, onToggle) {
        const card = document.createElement('div');
        card.className = isSelected
            ? 'bg-white border-2 border-[#3D6B4E] p-3.5 flex flex-col justify-between gap-3 transition'
            : 'bg-white border border-slate-200 p-3.5 flex flex-col justify-between gap-3 hover:border-[#3D6B4E] transition opacity-80';

        const topRow = document.createElement('div');
        topRow.className = 'flex items-start gap-3';

        const checkLabel = document.createElement('label');
        checkLabel.className = 'pt-1 flex-shrink-0 cursor-pointer';
        const checkbox = document.createElement('input');
        checkbox.type = 'checkbox';
        checkbox.checked = Boolean(isSelected);
        checkbox.className = 'w-4 h-4 accent-[#3D6B4E] cursor-pointer';
        checkbox.setAttribute('aria-label', 'Chọn ' + prod.name + ' đưa vào bể ghép');
        checkbox.addEventListener('change', function () {
            const checked = Boolean(checkbox.checked);
            card.className = checked
                ? 'bg-white border-2 border-[#3D6B4E] p-3.5 flex flex-col justify-between gap-3 transition'
                : 'bg-white border border-slate-200 p-3.5 flex flex-col justify-between gap-3 hover:border-[#3D6B4E] transition opacity-80';
            if (onToggle) onToggle(prod.id, checked);
        });
        checkLabel.appendChild(checkbox);

        const imgLink = document.createElement('a');
        imgLink.href = prod.detail_url;
        imgLink.className = 'w-16 h-16 border border-slate-200 overflow-hidden flex-shrink-0';
        const img = document.createElement('img');
        img.src = prod.image_url;
        img.alt = prod.name;
        img.width = 64;
        img.height = 64;
        img.loading = 'lazy';
        img.className = 'w-full h-full object-cover';
        imgLink.appendChild(img);

        const meta = document.createElement('div');
        meta.className = 'text-xs space-y-1 min-w-0 flex-1';

        const badge = document.createElement('span');
        badge.className = 'inline-block px-2 py-0.5 bg-[#EEF5F0] text-[#2F5C3E] border border-[#C5DEC9] text-[10px] font-bold';
        badge.textContent = prod.layer_role || prod.position_display;

        const titleH3 = document.createElement('h3');
        titleH3.className = 'font-bold text-sm text-slate-900 leading-snug';
        const titleA = document.createElement('a');
        titleA.href = prod.detail_url;
        titleA.className = 'hover:text-[#2F5C3E]';
        titleA.textContent = prod.name;
        titleH3.appendChild(titleA);

        const specsP = document.createElement('p');
        specsP.className = 'text-slate-600 text-[11px]';
        specsP.textContent = (prod.co2_display || '') + ' · ' + (prod.light_display || '');

        const reasonP = document.createElement('p');
        reasonP.className = 'text-[#2F5C3E] font-semibold text-[11px] leading-snug';
        reasonP.textContent = '✓ ' + (prod.reason || '');

        meta.appendChild(badge);
        meta.appendChild(titleH3);
        meta.appendChild(specsP);
        meta.appendChild(reasonP);

        topRow.appendChild(checkLabel);
        topRow.appendChild(imgLink);
        topRow.appendChild(meta);

        const bottomRow = document.createElement('div');
        bottomRow.className = 'flex items-center justify-between gap-2 pt-2.5 border-t border-slate-100';

        const priceSpan = document.createElement('span');
        priceSpan.className = 'font-mono font-black text-sm text-rose-700';
        priceSpan.textContent = prod.price_display;

        const cartForm = document.createElement('form');
        cartForm.method = 'POST';
        cartForm.action = prod.add_to_cart_url;

        const csrfInput = document.createElement('input');
        csrfInput.type = 'hidden';
        csrfInput.name = 'csrfmiddlewaretoken';
        csrfInput.value = csrfToken;

        const qtyInput = document.createElement('input');
        qtyInput.type = 'hidden';
        qtyInput.name = 'quantity';
        qtyInput.value = '1';

        const addBtn = document.createElement('button');
        addBtn.type = 'submit';
        addBtn.className = 'bg-[#3D6B4E] hover:bg-[#2F5C3E] text-white text-xs font-bold px-3.5 py-1.5 transition cursor-pointer';
        const icon = document.createElement('i');
        icon.className = 'fa-solid fa-cart-plus mr-1';
        icon.setAttribute('aria-hidden', 'true');
        addBtn.appendChild(icon);
        addBtn.appendChild(document.createTextNode('Thêm Giỏ'));

        cartForm.appendChild(csrfInput);
        cartForm.appendChild(qtyInput);
        cartForm.appendChild(addBtn);

        bottomRow.appendChild(priceSpan);
        bottomRow.appendChild(cartForm);

        card.appendChild(topRow);
        card.appendChild(bottomRow);
        return card;
    }

    function renderPresetPicker(presets) {
        const wrap = document.getElementById('ai-preset-picker-wrap');
        const grid = document.getElementById('ai-preset-picker-grid');
        const selectedLabel = document.getElementById('ai-preset-selected-label');
        if (!wrap || !grid) return;

        grid.textContent = '';
        activePresetId = null;
        activePresetData = null;

        if (!Array.isArray(presets) || presets.length === 0) {
            wrap.dataset.hasPresets = '0';
            wrap.classList.add('hidden');
            if (selectedLabel) selectedLabel.textContent = '';
            return;
        }

        wrap.dataset.hasPresets = '1';
        const cardButtons = [];

        function selectPreset(pr) {
            activePresetId = pr.id;
            activePresetData = pr;
            if (selectedLabel) {
                selectedLabel.textContent = 'Đang chọn: ' + pr.name + ' (' + (pr.tank_size || '') + ')';
            }
            cardButtons.forEach(function (entry) {
                if (entry.id === pr.id) {
                    entry.btn.className = 'border-2 border-[#3D6B4E] ring-2 ring-[#3D6B4E]/30 bg-[#EEF5F0] overflow-hidden text-left transition flex flex-col';
                } else {
                    entry.btn.className = 'border border-slate-200 bg-white hover:border-[#3D6B4E] overflow-hidden text-left transition flex flex-col';
                }
            });
        }

        presets.forEach(function (pr) {
            const btn = document.createElement('button');
            btn.type = 'button';
            btn.className = 'border border-slate-200 bg-white hover:border-[#3D6B4E] overflow-hidden text-left transition flex flex-col';

            const thumbBox = document.createElement('div');
            thumbBox.className = 'relative w-full h-20 bg-slate-100 overflow-hidden';

            const img = document.createElement('img');
            img.src = pr.image_url || '';
            img.alt = pr.name || 'Mẫu bể thủy sinh';
            img.width = 160;
            img.height = 80;
            img.loading = 'lazy';
            img.className = 'w-full h-full object-cover';
            thumbBox.appendChild(img);

            if (pr.is_recommended) {
                const recBadge = document.createElement('span');
                recBadge.className = 'absolute top-1 left-1 bg-[#3D6B4E] text-white text-[9px] font-bold px-1.5 py-0.5 uppercase';
                recBadge.textContent = 'AI gợi ý';
                thumbBox.appendChild(recBadge);
            }

            const body = document.createElement('div');
            body.className = 'p-1.5 space-y-0.5 flex-1';

            const title = document.createElement('div');
            title.className = 'font-bold text-[10px] text-slate-900 leading-tight line-clamp-2';
            title.textContent = pr.name || '';

            const sub = document.createElement('div');
            sub.className = 'text-[9px] text-slate-600 leading-tight';
            sub.textContent = (pr.tank_size || '') + ' · ' + (pr.license_name || 'Open');

            body.appendChild(title);
            body.appendChild(sub);

            btn.appendChild(thumbBox);
            btn.appendChild(body);
            btn.addEventListener('click', function () {
                selectPreset(pr);
            });

            grid.appendChild(btn);
            cardButtons.push({ id: pr.id, btn: btn });
        });

        selectPreset(presets[0]);
    }

    function renderScanResult(data) {
        const a = data.analysis || {};
        const tank = a.recommended_tank || {};
        latestScanData = data;
        activeRenderContextToken = data.render_context_token || '';
        savePendingScan();

        document.getElementById('ai-style-badge').textContent = a.detected_style || 'Không gian bàn';
        document.getElementById('ai-width-est-badge').textContent = a.estimated_free_width_cm || '';

        const annotatedImg = document.getElementById('ai-annotated-img');
        annotatedImg.src = previewDataUrl;

        activeTabletopBox = Array.isArray(a.tabletop_surface_box) && a.tabletop_surface_box.length === 4 ? a.tabletop_surface_box.slice() : null;
        activePreferredZone = a.preferred_horizontal_zone || 'center';
        activeTankAspect = parseTankAspectRatio(tank.size_cm || '');

        const box = Array.isArray(a.placement_box) && a.placement_box.length === 4 ? a.placement_box : [350, 250, 750, 750];
        aiDefaultBox = box.slice();
        applyPlacementBox(aiDefaultBox);
        if (resetBoxBtn) resetBoxBtn.classList.add('hidden');
        document.getElementById('ai-placement-label').textContent = 'Vị trí đặt bể · ' + (tank.size_cm || '30x20x25 cm');

        document.getElementById('ai-tank-title').textContent = (tank.size_cm || '') + ' · ' + (tank.style_name || '');
        document.getElementById('ai-tank-meta').textContent = (tank.shape || '') + (tank.volume_liters ? ' · ' + tank.volume_liters : '');
        document.getElementById('ai-tank-reason').textContent = tank.placement_reason || '';
        document.getElementById('ai-space-summary').textContent = a.space_summary || '';
        document.getElementById('ai-lighting-summary').textContent = a.lighting_assessment || '';

        const tipsUl = document.getElementById('ai-tips-list');
        tipsUl.textContent = '';
        (a.placement_tips || []).forEach(function (tip) {
            const li = document.createElement('li');
            li.textContent = tip;
            tipsUl.appendChild(li);
        });

        const productsWrap = document.getElementById('ai-products-list');
        productsWrap.textContent = '';
        const csrfToken = getCsrfToken();
        recommendedPlantList = Array.isArray(data.recommended_products) ? data.recommended_products.slice() : [];
        selectedPlantIds = new Set(recommendedPlantList.map(function (p) { return p.id; }));
        recommendedPlantList.forEach(function (prod) {
            productsWrap.appendChild(buildProductCard(prod, csrfToken, true, function (pid, checked) {
                if (checked) selectedPlantIds.add(pid);
                else selectedPlantIds.delete(pid);
                updateCustomPlantsSummary();
            }));
        });

        const presetBox = document.getElementById('ai-preset-box');
        if (data.recommended_preset) {
            document.getElementById('ai-preset-title').textContent = data.recommended_preset.name;
            document.getElementById('ai-preset-meta').textContent =
                data.recommended_preset.tank_size + ' · ' + data.recommended_preset.style + ' · Giá set tham khảo: ' + data.recommended_preset.total_price_display;
            document.getElementById('ai-preset-link').href = data.recommended_preset.url;
            presetBox.classList.remove('hidden');
        } else {
            presetBox.classList.add('hidden');
        }

        if (renderResultWrap) renderResultWrap.classList.add('hidden');
        if (renderErrBox) {
            renderErrBox.textContent = '';
            renderErrBox.classList.add('hidden');
        }
        renderPresetPicker(data.candidate_presets || (data.recommended_preset ? [data.recommended_preset] : []));
        setRenderMode('custom_plants');

        updateQuotaBadges(data.quota);
        emptyState.classList.add('hidden');
        loadingState.classList.add('hidden');
        resultBox.classList.remove('hidden');
    }

    scanForm.addEventListener('submit', async function (e) {
        e.preventDefault();
        clearScanError();

        if (!selectedFile) {
            showScanError('Vui lòng chụp hoặc chọn ảnh góc bàn trước khi bấm quét nhé!');
            return;
        }

        const loadingTitle = document.getElementById('ai-loading-title');
        let sec = 0;
        if (loadingTitle) loadingTitle.textContent = 'Đang phân tích góc bàn của bạn... (0s)';
        const scanTimer = setInterval(function () {
            sec += 1;
            if (loadingTitle) {
                loadingTitle.textContent = sec >= 20
                    ? 'Hệ thống phản hồi chậm hơn bình thường, đang chờ hoàn tất... (' + sec + 's)'
                    : 'Đang phân tích góc bàn của bạn... (' + sec + 's)';
            }
        }, 1000);

        const controller = new AbortController();
        const timeoutId = setTimeout(function () { controller.abort(); }, 65000);

        scanBtn.disabled = true;
        emptyState.classList.add('hidden');
        resultBox.classList.add('hidden');
        loadingState.classList.remove('hidden');

        try {
            const preparedFile = await downscaleImageFile(selectedFile);
            const formData = new FormData();
            formData.append('desk_image', preparedFile);
            formData.append('desk_width_cm', document.getElementById('desk-width-input').value.trim());
            formData.append('user_note', document.getElementById('desk-note-input').value.trim());

            const resp = await fetch(scanUrl, {
                method: 'POST',
                headers: { 'X-CSRFToken': getCsrfToken() },
                body: formData,
                signal: controller.signal,
            });
            const data = await parseJsonResponse(resp);
            if (!resp.ok || !data.success) {
                loadingState.classList.add('hidden');
                emptyState.classList.remove('hidden');
                showScanError(data.message || 'Không thể phân tích ảnh lúc này.');
                updateQuotaBadges(data.quota);
                return;
            }
            renderScanResult(data);
        } catch (err) {
            loadingState.classList.add('hidden');
            emptyState.classList.remove('hidden');
            showScanError(
                err && err.name === 'AbortError'
                    ? 'Quá thời gian chờ phản hồi AI (65 giây). Vui lòng bấm Quét lại hoặc thử ảnh gọn hơn.'
                    : 'Mất kết nối tới máy chủ khi phân tích ảnh. Vui lòng thử lại.'
            );
        } finally {
            clearInterval(scanTimer);
            clearTimeout(timeoutId);
            scanBtn.disabled = false;
        }
    });

    if (renderBtn) {
        renderBtn.addEventListener('click', async function () {
            if (!activeRenderContextToken) return;

            if (activeRenderMode === 'custom_plants' && recommendedPlantList.length > 0 && selectedPlantIds.size === 0) {
                renderErrBox.textContent = 'Vui lòng tích chọn ít nhất 1 loài cây ở mục trên trước khi dựng phối cảnh bể.';
                renderErrBox.classList.remove('hidden');
                return;
            }

            const renderLoadingText = document.getElementById('ai-render-loading-text');
            let rSec = 0;
            if (renderLoadingText) renderLoadingText.textContent = 'Đang dựng ảnh phối cảnh... (0s)';
            const renderTimer = setInterval(function () {
                rSec += 1;
                if (renderLoadingText) {
                    renderLoadingText.textContent = 'Đang dựng ảnh phối cảnh... (' + rSec + 's)';
                }
            }, 1000);

            const rController = new AbortController();
            const rTimeoutId = setTimeout(function () { rController.abort(); }, 80000);

            renderErrBox.textContent = '';
            renderErrBox.classList.add('hidden');
            renderBtn.disabled = true;
            renderLoading.classList.remove('hidden');

            try {
                const formData = new FormData();
                formData.append('render_context_token', activeRenderContextToken);
                formData.append('render_mode', activeRenderMode || 'custom_plants');
                if (activeRenderMode === 'preset') {
                    if (activePresetId) {
                        formData.append('preset_id', String(activePresetId));
                    }
                } else {
                    formData.append('selected_plant_ids', JSON.stringify(Array.from(selectedPlantIds)));
                }
                formData.append('placement_position', activePlacementPos || 'auto');
                formData.append('tank_scale', activeTankScale || 'balanced');
                if (Array.isArray(currentPlacementBox) && currentPlacementBox.length === 4) {
                    formData.append('custom_placement_box', JSON.stringify(currentPlacementBox));
                }

                const resp = await fetch(renderUrl, {
                    method: 'POST',
                    headers: { 'X-CSRFToken': getCsrfToken() },
                    body: formData,
                    signal: rController.signal,
                });
                const data = await parseJsonResponse(resp);
                if (!resp.ok || !data.success) {
                    renderErrBox.textContent = '';
                    const msgSpan = document.createElement('span');
                    msgSpan.textContent = data.message || 'Không thể vẽ phối cảnh lúc này.';
                    renderErrBox.appendChild(msgSpan);
                    if (resp.status === 401 && data.login_required && data.login_url) {
                        savePendingScan();
                        const loginLink = document.createElement('a');
                        loginLink.href = data.login_url;
                        loginLink.className = 'inline-block ml-2 underline font-bold text-[#2F5C3E] hover:text-slate-900';
                        loginLink.textContent = 'Đăng nhập ngay →';
                        renderErrBox.appendChild(loginLink);
                    }
                    renderErrBox.classList.remove('hidden');
                    updateQuotaBadges(data.quota);
                    return;
                }

                latestRenderedDataUrl = data.image_data_url || '';
                document.getElementById('ai-compare-before').src = previewDataUrl;
                document.getElementById('ai-compare-after').src = latestRenderedDataUrl;
                const sBefore = document.getElementById('ai-slider-before');
                const sAfter = document.getElementById('ai-slider-after');
                if (sBefore) sBefore.src = previewDataUrl;
                if (sAfter) sAfter.src = latestRenderedDataUrl;
                if (sliderRange) {
                    sliderRange.value = '50';
                    updateSplitSlider(50);
                }
                setCompareMode('slider');
                document.getElementById('ai-render-download').href = latestRenderedDataUrl;

                const tplCol = document.getElementById('ai-compare-template-col');
                if (tplCol) {
                    const tpl = data.render_mode === 'custom_plants' ? null : (data.used_preset || activePresetData);
                    if (tpl && tpl.image_url) {
                        tplCol.classList.remove('hidden');
                        document.getElementById('ai-compare-template-img').src = tpl.image_url;
                        document.getElementById('ai-compare-template-meta').textContent =
                            (tpl.name || '') + (tpl.tank_size ? ' · ' + tpl.tank_size : '');
                        const licEl = document.getElementById('ai-compare-template-license');
                        licEl.textContent = '';
                        const prefix = document.createTextNode(
                            'Bản quyền: ' + (tpl.license_name || 'Open License') + (tpl.source_attribution ? ' · Nguồn: ' : '')
                        );
                        licEl.appendChild(prefix);
                        if (tpl.source_attribution) {
                            const safeUrl = (tpl.source_url || '').trim();
                            if (/^https?:\/\//i.test(safeUrl)) {
                                const srcLink = document.createElement('a');
                                srcLink.href = safeUrl;
                                srcLink.target = '_blank';
                                srcLink.rel = 'noopener noreferrer';
                                srcLink.className = 'text-[#2F5C3E] hover:underline font-medium';
                                srcLink.textContent = tpl.source_attribution;
                                licEl.appendChild(srcLink);
                            } else {
                                licEl.appendChild(document.createTextNode(tpl.source_attribution));
                            }
                        }
                    } else {
                        tplCol.classList.add('hidden');
                    }
                }

                renderResultWrap.classList.remove('hidden');
                updateQuotaBadges(data.quota);
            } catch (err) {
                renderErrBox.textContent =
                    err && err.name === 'AbortError'
                        ? 'Quá thời gian chờ dựng ảnh (80 giây). Vui lòng thử bấm lại lần nữa nhé.'
                        : 'Lỗi kết nối khi tạo phối cảnh AI. Vui lòng thử lại.';
                renderErrBox.classList.remove('hidden');
            } finally {
                clearInterval(renderTimer);
                clearTimeout(rTimeoutId);
                renderLoading.classList.add('hidden');
                renderBtn.disabled = false;
            }
        });
    }

    if (IS_USER_AUTHENTICATED) {
        try {
            const rawSaved = sessionStorage.getItem(PENDING_SCAN_STORAGE_KEY);
            if (rawSaved) {
                const parsedSaved = JSON.parse(rawSaved);
                if (
                    parsedSaved
                    && parsedSaved.scanData
                    && parsedSaved.scanData.render_context_token
                    && parsedSaved.savedAt
                    && (Date.now() - parsedSaved.savedAt) < 15 * 60 * 1000
                ) {
                    previewDataUrl = parsedSaved.previewDataUrl || '';
                    renderScanResult(parsedSaved.scanData);
                }
                clearPendingScan();
            }
        } catch (_) {}
    }
})();
