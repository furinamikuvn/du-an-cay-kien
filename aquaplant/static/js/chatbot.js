/**
 * AquaPlant Chatbot Client (Popup nổi & Trang /chatbot/)
 * - Thuần DOM API (textContent + createElement), không dùng innerHTML cho dữ liệu động (chống XSS).
 * - Lưu lịch sử phiên trong sessionStorage để chuyển qua lại giữa popup và trang đầy đủ không bị mất.
 */
(function () {
    "use strict";

    var STORAGE_KEY = "aq_chatbot_history_v1";
    var MAX_HISTORY = 16;

    function loadHistory() {
        try {
            var raw = window.sessionStorage.getItem(STORAGE_KEY);
            if (!raw) return [];
            var parsed = JSON.parse(raw);
            return Array.isArray(parsed) ? parsed.slice(-MAX_HISTORY) : [];
        } catch (err) {
            return [];
        }
    }

    function saveHistory(items) {
        try {
            window.sessionStorage.setItem(STORAGE_KEY, JSON.stringify(items.slice(-MAX_HISTORY)));
        } catch (err) {
            // Bỏ qua nếu trình duyệt chặn sessionStorage
        }
    }

    function clearHistoryStorage() {
        try {
            window.sessionStorage.removeItem(STORAGE_KEY);
        } catch (err) {
            // Bỏ qua
        }
    }

    function createProductCard(prod, csrfToken) {
        var card = document.createElement("div");
        card.className = "border border-slate-200 bg-slate-50 rounded-lg p-2 flex items-center gap-2.5";

        if (prod.image_url) {
            var img = document.createElement("img");
            img.src = prod.image_url;
            img.alt = prod.name || "Sản phẩm AquaPlant";
            img.className = "w-12 h-12 object-cover rounded border border-slate-200 flex-shrink-0";
            card.appendChild(img);
        }

        var info = document.createElement("div");
        info.className = "min-w-0 flex-1";

        var titleLink = document.createElement("a");
        titleLink.href = prod.detail_url || "#";
        titleLink.textContent = prod.name || "";
        titleLink.className = "block text-[11px] font-bold text-slate-900 hover:text-[#2F5C3E] hover:underline truncate";
        info.appendChild(titleLink);

        var meta = document.createElement("div");
        meta.className = "flex items-center gap-2 mt-0.5 text-[11px]";

        var priceSpan = document.createElement("span");
        priceSpan.className = "font-extrabold text-[#2F5C3E]";
        priceSpan.textContent = prod.price_display || "";
        meta.appendChild(priceSpan);

        if (prod.co2_display) {
            var co2Span = document.createElement("span");
            co2Span.className = "text-[10px] text-slate-600 bg-white border border-slate-200 px-1.5 py-0.5 rounded";
            co2Span.textContent = prod.co2_display;
            meta.appendChild(co2Span);
        }
        info.appendChild(meta);
        card.appendChild(info);

        if (prod.add_to_cart_url && prod.in_stock) {
            var cartForm = document.createElement("form");
            cartForm.method = "POST";
            cartForm.action = prod.add_to_cart_url;
            cartForm.className = "flex-shrink-0";

            var csrfInput = document.createElement("input");
            csrfInput.type = "hidden";
            csrfInput.name = "csrfmiddlewaretoken";
            csrfInput.value = csrfToken || "";
            cartForm.appendChild(csrfInput);

            var qtyInput = document.createElement("input");
            qtyInput.type = "hidden";
            qtyInput.name = "quantity";
            qtyInput.value = "1";
            cartForm.appendChild(qtyInput);

            var addBtn = document.createElement("button");
            addBtn.type = "submit";
            addBtn.title = "Thêm vào giỏ";
            addBtn.setAttribute("aria-label", "Thêm " + (prod.name || "sản phẩm") + " vào giỏ");
            addBtn.className = "px-2 py-1.5 bg-[#3D6B4E] hover:bg-[#2F5C3E] text-white text-[10px] font-bold rounded transition cursor-pointer";
            addBtn.textContent = "+ Giỏ";
            cartForm.appendChild(addBtn);

            card.appendChild(cartForm);
        }
        return card;
    }

    function createBubble(item, csrfToken) {
        var wrapper = document.createElement("div");
        var isUser = item.role === "user";
        var isError = item.role === "error";

        wrapper.className = isUser ? "flex justify-end" : "flex flex-col items-start gap-2";

        var bubble = document.createElement("div");
        if (isUser) {
            bubble.className = "max-w-[85%] bg-[#3D6B4E] text-white px-3 py-2 rounded-2xl rounded-br-sm text-xs leading-relaxed whitespace-pre-line shadow-sm";
        } else if (isError) {
            bubble.className = "max-w-[92%] bg-rose-50 border border-rose-200 text-rose-800 px-3 py-2 rounded-xl text-xs leading-relaxed whitespace-pre-line";
        } else {
            bubble.className = "max-w-[92%] bg-white border border-slate-200 text-slate-800 px-3 py-2.5 rounded-2xl rounded-bl-sm text-xs leading-relaxed whitespace-pre-line shadow-sm";
        }
        bubble.textContent = item.content || "";
        wrapper.appendChild(bubble);

        if (!isUser && !isError && Array.isArray(item.products) && item.products.length > 0) {
            var prodList = document.createElement("div");
            prodList.className = "w-full max-w-[95%] space-y-1.5";
            item.products.forEach(function (prod) {
                prodList.appendChild(createProductCard(prod, csrfToken));
            });
            wrapper.appendChild(prodList);
        }
        return wrapper;
    }

    function initChatbotRoot(root, sharedApi) {
        var messagesBox = root.querySelector("[data-chatbot-messages]");
        var form = root.querySelector("[data-chatbot-form]");
        var input = root.querySelector("[data-chatbot-input]");
        var submitBtn = root.querySelector("[data-chatbot-submit]");
        var clearBtns = root.querySelectorAll("[data-chatbot-clear]");

        if (!messagesBox || !form || !input || !submitBtn) {
            return null;
        }

        var apiUrl = form.getAttribute("data-api-url");
        var csrfInput = form.querySelector("input[name='csrfmiddlewaretoken']");
        var csrfToken = csrfInput ? csrfInput.value : "";
        var busy = false;

        function renderAll() {
            var existingBubbles = messagesBox.querySelectorAll("[data-chatbot-msg-item]");
            existingBubbles.forEach(function (el) {
                el.remove();
            });
            var history = loadHistory();
            history.forEach(function (item) {
                var node = createBubble(item, csrfToken);
                node.setAttribute("data-chatbot-msg-item", "1");
                messagesBox.appendChild(node);
            });
            messagesBox.scrollTop = messagesBox.scrollHeight;
        }

        function setLoading(isLoading) {
            busy = isLoading;
            input.disabled = isLoading;
            submitBtn.disabled = isLoading;
            var oldLoader = messagesBox.querySelector("[data-chatbot-loader]");
            if (oldLoader) {
                oldLoader.remove();
            }
            if (isLoading) {
                var loader = document.createElement("div");
                loader.setAttribute("data-chatbot-loader", "1");
                loader.className = "flex items-center gap-2 text-[11px] text-slate-600 bg-white border border-slate-200 px-3 py-2 rounded-xl w-fit";
                var spinner = document.createElement("i");
                spinner.className = "fa-solid fa-circle-notch fa-spin text-[#3D6B4E]";
                spinner.setAttribute("aria-hidden", "true");
                var txt = document.createElement("span");
                txt.textContent = "Đang tra cứu kho cây và soạn câu trả lời...";
                loader.appendChild(spinner);
                loader.appendChild(txt);
                messagesBox.appendChild(loader);
                messagesBox.scrollTop = messagesBox.scrollHeight;
            }
        }

        function sendMessage(rawText) {
            var text = (rawText || "").trim();
            if (!text || busy || !apiUrl) return;

            var historySnapshot = loadHistory().filter(function (item) {
                return item.role === "user" || item.role === "assistant";
            });

            var nextHistory = loadHistory();
            nextHistory.push({ role: "user", content: text });
            saveHistory(nextHistory);
            sharedApi.syncAll();

            input.value = "";
            setLoading(true);

            window.fetch(apiUrl, {
                method: "POST",
                headers: {
                    "Content-Type": "application/json",
                    "X-CSRFToken": csrfToken,
                    "X-Requested-With": "XMLHttpRequest",
                },
                body: JSON.stringify({
                    message: text,
                    history: historySnapshot.slice(-8).map(function (h) {
                        return { role: h.role, content: h.content };
                    }),
                }),
            })
                .then(function (resp) {
                    return resp.json().then(function (data) {
                        return { ok: resp.ok, data: data };
                    });
                })
                .then(function (res) {
                    setLoading(false);
                    var updated = loadHistory();
                    if (res.ok && res.data && res.data.success) {
                        updated.push({
                            role: "assistant",
                            content: res.data.reply || "",
                            products: Array.isArray(res.data.products) ? res.data.products : [],
                        });
                    } else {
                        var errText = (res.data && res.data.error) || "Không thể kết nối tới Chatbot AI lúc này.";
                        updated.push({ role: "error", content: errText });
                    }
                    saveHistory(updated);
                    sharedApi.syncAll();
                })
                .catch(function () {
                    setLoading(false);
                    var updated = loadHistory();
                    updated.push({
                        role: "error",
                        content: "Lỗi kết nối mạng tới máy chủ AquaPlant. Vui lòng thử lại sau ít phút.",
                    });
                    saveHistory(updated);
                    sharedApi.syncAll();
                });
        }

        form.addEventListener("submit", function (e) {
            e.preventDefault();
            sendMessage(input.value);
        });

        root.querySelectorAll("[data-chatbot-chip]").forEach(function (btn) {
            btn.addEventListener("click", function () {
                sendMessage(btn.getAttribute("data-chatbot-chip") || btn.textContent);
            });
        });

        clearBtns.forEach(function (btn) {
            btn.addEventListener("click", function () {
                clearHistoryStorage();
                sharedApi.syncAll();
            });
        });

        renderAll();
        return {
            renderAll: renderAll,
            sendMessage: sendMessage,
            focusInput: function () {
                input.focus();
            },
        };
    }

    document.addEventListener("DOMContentLoaded", function () {
        var instances = [];
        var sharedApi = {
            syncAll: function () {
                instances.forEach(function (inst) {
                    inst.renderAll();
                });
            },
        };

        document.querySelectorAll("[data-chatbot-root]").forEach(function (root) {
            var inst = initChatbotRoot(root, sharedApi);
            if (inst) {
                instances.push(inst);
            }
        });

        // Chip gợi ý nằm ở cột trái trang /chatbot/
        document.querySelectorAll("[data-chatbot-chip-external]").forEach(function (btn) {
            btn.addEventListener("click", function () {
                if (instances.length > 0) {
                    instances[0].sendMessage(btn.getAttribute("data-chatbot-chip-external") || btn.textContent);
                }
            });
        });

        // Điều khiển Nút "Hỗ trợ" thu gọn -> xổ 3 nút tròn & Popup Chatbot
        var supportWrapper = document.getElementById("aq-support-wrapper");
        var supportToggle = document.getElementById("aq-support-toggle");
        var supportMenu = document.getElementById("aq-support-menu");
        var supportChevron = document.getElementById("aq-support-chevron");
        var fab = document.getElementById("aq-chatbot-fab");
        var popup = document.getElementById("aq-chatbot-popup");
        var closeBtn = document.getElementById("aq-chatbot-close");

        function openSupportMenu() {
            if (!supportMenu || !supportToggle) return;
            supportMenu.classList.remove("hidden");
            supportToggle.setAttribute("aria-expanded", "true");
            if (supportChevron) {
                supportChevron.classList.add("rotate-180");
            }
        }

        function closeSupportMenu() {
            if (!supportMenu || !supportToggle) return;
            supportMenu.classList.add("hidden");
            supportToggle.setAttribute("aria-expanded", "false");
            if (supportChevron) {
                supportChevron.classList.remove("rotate-180");
            }
        }

        function openPopup() {
            if (!popup || !fab) return;
            closeSupportMenu();
            popup.classList.remove("hidden");
            fab.setAttribute("aria-expanded", "true");
            var popupInst = instances[0];
            if (popupInst) {
                popupInst.renderAll();
                popupInst.focusInput();
            }
        }

        function closePopup() {
            if (!popup || !fab) return;
            popup.classList.add("hidden");
            fab.setAttribute("aria-expanded", "false");
        }

        if (supportToggle && supportMenu) {
            supportToggle.addEventListener("click", function () {
                if (supportMenu.classList.contains("hidden")) {
                    openSupportMenu();
                } else {
                    closeSupportMenu();
                    closePopup();
                }
            });
        }

        if (fab && popup) {
            fab.addEventListener("click", function () {
                if (popup.classList.contains("hidden")) {
                    openPopup();
                } else {
                    closePopup();
                }
            });

            if (closeBtn) {
                closeBtn.addEventListener("click", closePopup);
            }
        }

        document.addEventListener("click", function (e) {
            if (
                supportMenu &&
                !supportMenu.classList.contains("hidden") &&
                supportWrapper &&
                !supportWrapper.contains(e.target) &&
                (!popup || popup.classList.contains("hidden"))
            ) {
                closeSupportMenu();
            }
        });

        document.addEventListener("keydown", function (e) {
            if (e.key === "Escape") {
                if (popup && !popup.classList.contains("hidden")) {
                    closePopup();
                }
                if (supportMenu && !supportMenu.classList.contains("hidden")) {
                    closeSupportMenu();
                }
            }
        });
    });
})();
