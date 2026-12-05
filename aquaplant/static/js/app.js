/**
 * Global interactive behaviors for AquaPlant Shop (CSP-compliant, zero inline scripts/handlers).
 */
(function () {
    'use strict';

    // 1. Account dropdown menu (base.html)
    function initAccountDropdown() {
        const btn = document.getElementById('account-dropdown-btn');
        const menu = document.getElementById('account-dropdown-menu');
        const chevron = document.getElementById('account-dropdown-chevron');
        const wrapper = document.getElementById('account-dropdown-wrapper');
        if (!btn || !menu || !wrapper) return;

        function setOpen(open) {
            menu.classList.toggle('hidden', !open);
            btn.setAttribute('aria-expanded', open ? 'true' : 'false');
            if (chevron) {
                chevron.classList.toggle('rotate-180', open);
            }
        }

        btn.addEventListener('click', function (e) {
            e.stopPropagation();
            setOpen(menu.classList.contains('hidden'));
        });

        document.addEventListener('click', function (e) {
            if (!wrapper.contains(e.target)) {
                setOpen(false);
            }
        });

        document.addEventListener('keydown', function (e) {
            if (e.key === 'Escape') {
                setOpen(false);
            }
        });
    }

    // 2. Subnav horizontal scroll hint (base.html)
    function initSubnavScrollHint() {
        const scroller = document.getElementById('subnav-scroller');
        const hintBtn = document.getElementById('subnav-scroll-hint');
        if (!scroller || !hintBtn) return;

        function syncScrollHint() {
            const canScrollRight = (scroller.scrollWidth - scroller.scrollLeft - scroller.clientWidth) > 8;
            if (canScrollRight) {
                hintBtn.classList.remove('hidden');
                hintBtn.classList.add('flex');
            } else {
                hintBtn.classList.add('hidden');
                hintBtn.classList.remove('flex');
            }
        }

        hintBtn.addEventListener('click', function () {
            scroller.scrollBy({ left: 160, behavior: 'smooth' });
        });
        scroller.addEventListener('scroll', syncScrollHint, { passive: true });
        window.addEventListener('resize', syncScrollHint);
        syncScrollHint();
    }

    // 3. Dismissible alert banners (base.html)
    function initAlertDismiss() {
        document.querySelectorAll('[data-dismiss-alert]').forEach(function (btn) {
            btn.addEventListener('click', function () {
                const container = btn.closest('[data-alert-item]') || btn.parentElement;
                if (container) container.remove();
            });
        });
    }

    // 4. Mobile filter toggle & auto-submit sort select (home.html)
    function initHomeControls() {
        const toggleBtn = document.getElementById('mobile-filter-toggle');
        const sidebar = document.getElementById('home-sidebar-filters');
        const chevron = document.getElementById('mobile-filter-chevron');
        if (toggleBtn && sidebar) {
            toggleBtn.addEventListener('click', function () {
                const isHidden = sidebar.classList.contains('hidden');
                sidebar.classList.toggle('hidden', !isHidden);
                toggleBtn.setAttribute('aria-expanded', isHidden ? 'true' : 'false');
                if (chevron) chevron.classList.toggle('rotate-180', isHidden);
            });
        }

        document.querySelectorAll('select[data-auto-submit="true"]').forEach(function (sel) {
            sel.addEventListener('change', function () {
                if (sel.form) sel.form.submit();
            });
        });
    }

    // 5. Confirmation forms & quick coupon fill buttons (cart.html)
    function initCartControls() {
        document.querySelectorAll('form[data-confirm-message]').forEach(function (form) {
            form.addEventListener('submit', function (e) {
                const msg = form.dataset.confirmMessage;
                if (msg && !window.confirm(msg)) {
                    e.preventDefault();
                }
            });
        });

        document.querySelectorAll('[data-fill-target][data-fill-value]').forEach(function (btn) {
            btn.addEventListener('click', function () {
                const target = document.getElementById(btn.dataset.fillTarget);
                if (target) {
                    target.value = btn.dataset.fillValue;
                    target.focus();
                }
            });
        });
    }

    // 6. Combo preset dynamic calculator (layout_presets.html)
    function initComboCalculator() {
        const checkboxes = document.querySelectorAll('.combo-checkbox');
        if (checkboxes.length === 0) return;

        function recalculateComboTotal(presetId) {
            const group = document.querySelectorAll('.combo-checkbox[data-preset="' + presetId + '"]');
            let total = 0;
            let checkedCount = 0;
            group.forEach(function (cb) {
                if (cb.checked) {
                    const price = parseFloat(cb.getAttribute('data-price')) || 0;
                    const qty = parseInt(cb.getAttribute('data-qty'), 10) || 1;
                    total += price * qty;
                    checkedCount++;
                }
            });
            const totalEl = document.getElementById('combo-total-' + presetId);
            if (totalEl) {
                totalEl.textContent = new Intl.NumberFormat('vi-VN').format(total) + '₫';
            }
            const submitBtn = document.getElementById('combo-submit-' + presetId);
            if (submitBtn) {
                submitBtn.disabled = checkedCount === 0;
                submitBtn.classList.toggle('opacity-50', checkedCount === 0);
                submitBtn.classList.toggle('cursor-not-allowed', checkedCount === 0);
            }
        }

        const seenPresets = new Set();
        checkboxes.forEach(function (cb) {
            const presetId = cb.getAttribute('data-preset');
            cb.addEventListener('change', function () {
                recalculateComboTotal(presetId);
            });
            if (presetId && !seenPresets.has(presetId)) {
                seenPresets.add(presetId);
                recalculateComboTotal(presetId);
            }
        });
    }

    // 8. Product detail gallery, variants, qty stepper, tabs, rating bars (product_detail.html)
    function initProductDetail() {
        const mainImg = document.getElementById('main-product-image');
        const thumbs = document.querySelectorAll('.gallery-thumb[data-gallery-url]');
        thumbs.forEach(function (thumb) {
            thumb.addEventListener('click', function () {
                const url = thumb.dataset.galleryUrl;
                if (mainImg && url) {
                    mainImg.src = url;
                }
                thumbs.forEach(function (t) {
                    t.classList.remove('border-[#3D6B4E]', 'border-2');
                    t.classList.add('border-slate-200', 'border');
                });
                thumb.classList.remove('border-slate-200', 'border');
                thumb.classList.add('border-[#3D6B4E]', 'border-2');
            });
        });

        const variantCards = document.querySelectorAll('.variant-card[data-variant-id]');
        variantCards.forEach(function (card) {
            card.addEventListener('click', function () {
                variantCards.forEach(function (c) {
                    c.classList.remove('border-[#3D6B4E]', 'bg-[#EEF5F0]', 'ring-1', 'ring-[#3D6B4E]');
                    c.classList.add('border-slate-200', 'bg-white');
                    c.setAttribute('aria-pressed', 'false');
                });
                card.classList.add('border-[#3D6B4E]', 'bg-[#EEF5F0]', 'ring-1', 'ring-[#3D6B4E]');
                card.classList.remove('border-slate-200', 'bg-white');
                card.setAttribute('aria-pressed', 'true');

                const hiddenInput = document.getElementById('selected-variant-id');
                if (hiddenInput) hiddenInput.value = card.dataset.variantId || '';

                const priceDisplay = document.getElementById('main-product-price');
                if (priceDisplay && card.dataset.variantPrice) {
                    priceDisplay.textContent = card.dataset.variantPrice + '₫';
                }
                const stockDisplay = document.getElementById('stock-display');
                if (stockDisplay && card.dataset.variantStock) {
                    stockDisplay.textContent = 'Còn ' + card.dataset.variantStock + ' phần';
                }
            });
        });

        const qtyInput = document.getElementById('qty');
        const decBtn = document.getElementById('qty-dec-btn');
        const incBtn = document.getElementById('qty-inc-btn');
        if (qtyInput && decBtn && incBtn) {
            decBtn.addEventListener('click', function () {
                const cur = parseInt(qtyInput.value, 10) || 1;
                if (cur > 1) qtyInput.value = String(cur - 1);
            });
            incBtn.addEventListener('click', function () {
                const cur = parseInt(qtyInput.value, 10) || 1;
                const maxVal = parseInt(qtyInput.getAttribute('max'), 10) || 9999;
                if (cur < maxVal) qtyInput.value = String(cur + 1);
            });
        }

        const tabBtns = document.querySelectorAll('.product-tab-btn[data-tab-target]');
        if (tabBtns.length > 0) {
            tabBtns.forEach(function (btn) {
                btn.addEventListener('click', function () {
                    const targetId = btn.dataset.tabTarget;
                    tabBtns.forEach(function (other) {
                        const panel = document.getElementById(other.dataset.tabTarget);
                        if (panel) panel.classList.add('hidden');
                        other.classList.remove('border-[#3D6B4E]', 'text-[#2F5C3E]', 'bg-[#EEF5F0]');
                        other.classList.add('border-transparent', 'text-slate-600');
                        other.setAttribute('aria-selected', 'false');
                    });
                    const activePanel = document.getElementById(targetId);
                    if (activePanel) activePanel.classList.remove('hidden');
                    btn.classList.remove('border-transparent', 'text-slate-600');
                    btn.classList.add('border-[#3D6B4E]', 'text-[#2F5C3E]', 'bg-[#EEF5F0]');
                    btn.setAttribute('aria-selected', 'true');
                });
            });
        }

        document.querySelectorAll('[data-progress-width]').forEach(function (el) {
            const pct = parseFloat(el.dataset.progressWidth);
            if (!Number.isNaN(pct)) {
                el.style.width = Math.max(0, Math.min(100, pct)) + '%';
            }
        });
    }

    // 9. Print & close window actions (print_packing_slip.html)
    function initPrintActions() {
        document.querySelectorAll('[data-window-action]').forEach(function (btn) {
            btn.addEventListener('click', function () {
                const action = btn.dataset.windowAction;
                if (action === 'print') {
                    window.print();
                } else if (action === 'close') {
                    window.close();
                }
            });
        });
    }

    // 10. Copy-to-clipboard buttons (order_success.html / order_tracking.html)
    function initCopyButtons() {
        document.querySelectorAll('[data-copy-text]').forEach(function (btn) {
            btn.addEventListener('click', function () {
                const text = btn.dataset.copyText || '';
                if (!text || !navigator.clipboard) return;
                const origHtml = btn.textContent;
                navigator.clipboard.writeText(text).then(function () {
                    btn.textContent = 'Đã sao chép!';
                    setTimeout(function () {
                        btn.textContent = origHtml;
                    }, 1500);
                });
            });
        });
    }

    // 11. Payment method card highlight (checkout.html)
    function initPaymentMethodSelector() {
        const radios = document.querySelectorAll('input[name="payment_method"]');
        if (radios.length === 0) return;

        function syncCards() {
            radios.forEach(function (radio) {
                const card = radio.closest('[data-payment-card]');
                if (!card) return;
                const title = card.querySelector('[data-payment-title]');
                if (radio.checked) {
                    card.classList.remove('bg-white', 'border-slate-200', 'hover:border-[#3D6B4E]');
                    card.classList.add('bg-[#EEF5F0]', 'border-[#3D6B4E]');
                    if (title) {
                        title.classList.remove('text-slate-800');
                        title.classList.add('text-[#2F5C3E]');
                    }
                } else {
                    card.classList.remove('bg-[#EEF5F0]', 'border-[#3D6B4E]');
                    card.classList.add('bg-white', 'border-slate-200', 'hover:border-[#3D6B4E]');
                    if (title) {
                        title.classList.remove('text-[#2F5C3E]');
                        title.classList.add('text-slate-800');
                    }
                }
            });
        }

        radios.forEach(function (radio) {
            radio.addEventListener('change', syncCards);
        });
        syncCards();
    }

    function getCsrfToken() {
        const match = document.cookie.match(/(?:^|;\s*)csrftoken=([^;]+)/);
        if (match) return decodeURIComponent(match[1]);
        const input = document.querySelector('input[name="csrfmiddlewaretoken"]');
        return input ? input.value : '';
    }

    // 12. Checkout GHN dynamic shipping selector & fee calculator (checkout.html)
    function initCheckoutShipping() {
        const fs = document.getElementById('checkout-shipping-fieldset');
        if (!fs) return;

        const radios = fs.querySelectorAll('input[name="shipping_provider"]');
        const locBox = document.getElementById('ghn-location-box');
        const provSel = document.getElementById('ghn-province-select');
        const distSel = document.getElementById('ghn-district-select');
        const wardSel = document.getElementById('ghn-ward-select');
        const feeStatus = document.getElementById('ghn-fee-status');
        const shipLabel = document.getElementById('checkout-shipping-label');
        const shipFeeEl = document.getElementById('checkout-shipping-fee');
        const grandTotalEl = document.getElementById('checkout-grand-total');

        const subtotal = parseInt(fs.dataset.subtotal || '0', 10) || 0;
        const discount = parseInt(fs.dataset.discount || '0', 10) || 0;
        let currentFee = 0;

        function updateTotals(fee, isGhn) {
            currentFee = fee || 0;
            const total = Math.max(0, subtotal - discount + currentFee);
            if (shipLabel) {
                shipLabel.textContent = isGhn ? 'Phí Giao Hàng Hỏa Tốc:' : 'Phí vận chuyển tiêu chuẩn:';
            }
            if (shipFeeEl) {
                shipFeeEl.textContent = currentFee > 0 ? currentFee + '₫' : '0₫ (Miễn phí)';
            }
            if (grandTotalEl) {
                grandTotalEl.textContent = total + '₫';
            }
        }

        function syncShippingUI() {
            let selected = 'internal';
            radios.forEach(function (radio) {
                if (radio.checked) selected = radio.value;
                const card = radio.closest('[data-shipping-card]');
                if (!card) return;
                const title = card.querySelector('[data-shipping-title]');
                if (radio.checked) {
                    card.classList.remove('bg-white', 'border-slate-200', 'hover:border-[#3D6B4E]');
                    card.classList.add('bg-[#EEF5F0]', 'border-[#3D6B4E]');
                    if (title) {
                        title.classList.remove('text-slate-800');
                        title.classList.add('text-[#2F5C3E]');
                    }
                } else {
                    card.classList.remove('bg-[#EEF5F0]', 'border-[#3D6B4E]');
                    card.classList.add('bg-white', 'border-slate-200', 'hover:border-[#3D6B4E]');
                    if (title) {
                        title.classList.remove('text-[#2F5C3E]');
                        title.classList.add('text-slate-800');
                    }
                }
            });

            if (selected === 'ghn') {
                if (locBox) locBox.classList.remove('hidden');
                if (distSel && distSel.value) {
                    refreshFee();
                } else {
                    updateTotals(0, true);
                }
            } else {
                if (locBox) locBox.classList.add('hidden');
                updateTotals(0, false);
            }
        }

        function refreshFee() {
            if (!distSel || !distSel.value) return;
            const url = new URL(fs.dataset.feeUrl, window.location.origin);
            url.searchParams.set('district_id', distSel.value);
            if (wardSel && wardSel.value) url.searchParams.set('ward_code', wardSel.value);
            if (feeStatus) feeStatus.textContent = 'Đang tính cước Giao Hàng Hỏa Tốc...';
            fetch(url.toString())
                .then(function (r) { return r.json(); })
                .then(function (res) {
                    if (res && res.success) {
                        const fee = parseInt(res.fee || 0, 10) || 0;
                        updateTotals(fee, true);
                        if (feeStatus) {
                            feeStatus.textContent = res.is_live
                                ? 'Cước Giao Hàng Hỏa Tốc: ' + fee + '₫'
                                : 'Cước Giao Hàng Hỏa Tốc (ước tính): ' + fee + '₫';
                        }
                    }
                })
                .catch(function () {
                    if (feeStatus) feeStatus.textContent = 'Không lấy được cước Giao Hàng Hỏa Tốc lúc này.';
                });
        }

        if (provSel && distSel) {
            provSel.addEventListener('change', function () {
                distSel.innerHTML = '<option value="">-- Đang tải Quận/Huyện --</option>';
                if (wardSel) wardSel.innerHTML = '<option value="">-- Chọn Phường/Xã --</option>';
                updateTotals(0, true);
                if (!provSel.value) return;
                const url = new URL(fs.dataset.districtsUrl, window.location.origin);
                url.searchParams.set('province_id', provSel.value);
                fetch(url.toString())
                    .then(function (r) { return r.json(); })
                    .then(function (res) {
                        distSel.innerHTML = '<option value="">-- Chọn Quận/Huyện --</option>';
                        ((res && res.data) || []).forEach(function (d) {
                            const opt = document.createElement('option');
                            opt.value = d.DistrictID;
                            opt.textContent = d.DistrictName;
                            distSel.appendChild(opt);
                        });
                    });
            });

            distSel.addEventListener('change', function () {
                if (wardSel) wardSel.innerHTML = '<option value="">-- Đang tải Phường/Xã --</option>';
                if (!distSel.value) return;
                const url = new URL(fs.dataset.wardsUrl, window.location.origin);
                url.searchParams.set('district_id', distSel.value);
                fetch(url.toString())
                    .then(function (r) { return r.json(); })
                    .then(function (res) {
                        if (!wardSel) return;
                        wardSel.innerHTML = '<option value="">-- Chọn Phường/Xã --</option>';
                        ((res && res.data) || []).forEach(function (w) {
                            const opt = document.createElement('option');
                            opt.value = w.WardCode;
                            opt.textContent = w.WardName;
                            wardSel.appendChild(opt);
                        });
                        if (wardSel.options.length > 1) {
                            wardSel.selectedIndex = 1;
                        }
                        refreshFee();
                    });
            });

            if (wardSel) {
                wardSel.addEventListener('change', refreshFee);
            }
        }

        radios.forEach(function (radio) {
            radio.addEventListener('change', syncShippingUI);
        });
        syncShippingUI();
    }

    // 13. VietQR live payment polling & auto-redirect (vietqr_payment.html)
    function initVietQRPaymentPoller() {
        const root = document.getElementById('vietqr-payment-root');
        if (!root) return;

        const statusUrl = root.dataset.statusUrl;
        const successUrl = root.dataset.successUrl;
        const simulateUrl = root.dataset.simulateUrl;
        const banner = document.getElementById('vietqr-status-banner');
        const dot = document.getElementById('vietqr-status-dot');
        const title = document.getElementById('vietqr-status-title');
        const desc = document.getElementById('vietqr-status-desc');
        const checkBtn = document.getElementById('vietqr-check-now-btn');
        const simBtn = document.getElementById('vietqr-simulate-btn');

        let timerId = null;
        let redirected = false;

        function handlePaid(targetUrl) {
            if (redirected) return;
            redirected = true;
            if (timerId) clearInterval(timerId);
            if (banner) {
                banner.classList.remove('bg-amber-50', 'border-amber-300', 'text-amber-950');
                banner.classList.add('bg-[#EEF5F0]', 'border-[#3D6B4E]', 'text-[#2F5C3E]');
            }
            if (dot) {
                dot.classList.remove('bg-amber-500', 'animate-pulse');
                dot.classList.add('bg-[#3D6B4E]');
            }
            if (title) title.textContent = 'Thanh toán VietQR thành công!';
            if (desc) desc.textContent = 'Hệ thống đã xác nhận nhận đủ tiền. Đang chuyển sang trang xác nhận đơn hàng...';
            setTimeout(function () {
                window.location.href = targetUrl || successUrl;
            }, 1300);
        }

        function pollStatus() {
            if (!statusUrl || redirected) return;
            fetch(statusUrl, { credentials: 'same-origin' })
                .then(function (r) { return r.json(); })
                .then(function (data) {
                    if (data && data.payment_status === 'paid') {
                        handlePaid(data.success_url || successUrl);
                    }
                })
                .catch(function () {});
        }

        if (checkBtn) {
            checkBtn.addEventListener('click', pollStatus);
        }

        if (simBtn && simulateUrl) {
            simBtn.addEventListener('click', function () {
                simBtn.disabled = true;
                simBtn.textContent = 'Đang đối soát Webhook...';
                fetch(simulateUrl, {
                    method: 'POST',
                    credentials: 'same-origin',
                    headers: {
                        'X-CSRFToken': getCsrfToken(),
                        'Content-Type': 'application/json',
                    },
                    body: '{}',
                })
                    .then(function (r) { return r.json(); })
                    .then(function (data) {
                        if (data && data.success) {
                            handlePaid(data.success_url || successUrl);
                        } else {
                            simBtn.disabled = false;
                            simBtn.textContent = 'Mô Phỏng Đã Chuyển Khoản';
                        }
                    })
                    .catch(function () {
                        simBtn.disabled = false;
                        simBtn.textContent = 'Mô Phỏng Đã Chuyển Khoản';
                    });
            });
        }

        timerId = setInterval(pollStatus, 3000);
    }

    document.addEventListener('DOMContentLoaded', function () {
        initAccountDropdown();
        initSubnavScrollHint();
        initAlertDismiss();
        initHomeControls();
        initCartControls();
        initComboCalculator();
        initProductDetail();
        initPrintActions();
        initCopyButtons();
        initPaymentMethodSelector();
        initCheckoutShipping();
        initVietQRPaymentPoller();
    });
})();
