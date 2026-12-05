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

    function appendInlineMarkdown(parent, text) {
        var str = String(text || "");
        var pattern = /(\*\*[^*]+\*\*|\[[^\]]+\]\(\/[^)\s]+\))/g;
        var lastIdx = 0;
        var match;
        while ((match = pattern.exec(str)) !== null) {
            if (match.index > lastIdx) {
                parent.appendChild(document.createTextNode(str.slice(lastIdx, match.index)));
            }
            var token = match[0];
            if (token.indexOf("**") === 0) {
                var strong = document.createElement("strong");
                strong.className = "font-bold text-slate-900";
                strong.textContent = token.slice(2, -2);
                parent.appendChild(strong);
            } else {
                var linkMatch = /^\[([^\]]+)\]\((\/[^)\s]+)\)$/.exec(token);
                if (linkMatch) {
                    var a = document.createElement("a");
                    a.href = linkMatch[2];
                    a.className = "font-semibold text-[#2F5C3E] underline hover:text-[#172C1E]";
                    a.textContent = linkMatch[1];
                    parent.appendChild(a);
                } else {
                    parent.appendChild(document.createTextNode(token));
                }
            }
            lastIdx = pattern.lastIndex;
        }
        if (lastIdx < str.length) {
            parent.appendChild(document.createTextNode(str.slice(lastIdx)));
        }
    }

    function parseTableRow(line) {
        return line
            .trim()
            .replace(/^\|/, "")
            .replace(/\|$/, "")
            .split("|")
            .map(function (c) {
                return c.trim();
            });
    }

    function isTableDivider(line) {
        return /^\|?(\s*:?-+:?\s*\|)+\s*:?-+:?\s*\|?$/.test(line.trim());
    }

    function renderMarkdownInto(container, mdText) {
        var lines = String(mdText || "").replace(/\r\n/g, "\n").split("\n");
        var i = 0;
        while (i < lines.length) {
            var line = lines[i];
            var trimmed = line.trim();
            if (!trimmed) {
                i += 1;
                continue;
            }
            // Bảng Markdown
            if (trimmed.indexOf("|") !== -1 && i + 1 < lines.length && isTableDivider(lines[i + 1])) {
                var tableWrap = document.createElement("div");
                tableWrap.className = "overflow-x-auto my-2 border border-slate-200";
                var table = document.createElement("table");
                table.className = "w-full text-[11px] border-collapse";

                var thead = document.createElement("thead");
                var headTr = document.createElement("tr");
                headTr.className = "bg-[#EEF5F0] text-[#2F5C3E]";
                parseTableRow(trimmed).forEach(function (cell) {
                    var th = document.createElement("th");
                    th.className = "px-2 py-1.5 text-left font-bold border-b border-slate-200 whitespace-nowrap";
                    appendInlineMarkdown(th, cell);
                    headTr.appendChild(th);
                });
                thead.appendChild(headTr);
                table.appendChild(thead);

                var tbody = document.createElement("tbody");
                i += 2;
                while (i < lines.length && lines[i].trim().indexOf("|") !== -1) {
                    var rowTr = document.createElement("tr");
                    rowTr.className = "border-b border-slate-100 last:border-b-0 bg-white";
                    parseTableRow(lines[i]).forEach(function (cell) {
                        var td = document.createElement("td");
                        td.className = "px-2 py-1.5 text-slate-700 align-top";
                        appendInlineMarkdown(td, cell);
                        rowTr.appendChild(td);
                    });
                    tbody.appendChild(rowTr);
                    i += 1;
                }
                table.appendChild(tbody);
                tableWrap.appendChild(table);
                container.appendChild(tableWrap);
                continue;
            }
            // Danh sách gạch đầu dòng hoặc đánh số
            if (/^([-*+]|\d+\.)\s+/.test(trimmed)) {
                var isOrdered = /^\d+\.\s+/.test(trimmed);
                var listEl = document.createElement(isOrdered ? "ol" : "ul");
                listEl.className = (isOrdered ? "list-decimal " : "list-disc ") + "pl-4 my-1.5 space-y-1";
                while (i < lines.length && /^([-*+]|\d+\.)\s+/.test(lines[i].trim())) {
                    var li = document.createElement("li");
                    li.className = "text-slate-800";
                    appendInlineMarkdown(li, lines[i].trim().replace(/^([-*+]|\d+\.)\s+/, ""));
                    listEl.appendChild(li);
                    i += 1;
                }
                container.appendChild(listEl);
                continue;
            }
            // Tiêu đề Markdown ###
            if (/^#{1,4}\s+/.test(trimmed)) {
                var hEl = document.createElement("p");
                hEl.className = "font-extrabold text-slate-900 mt-2 mb-1";
                appendInlineMarkdown(hEl, trimmed.replace(/^#{1,4}\s+/, ""));
                container.appendChild(hEl);
                i += 1;
                continue;
            }
            // Đoạn văn thường
            var pEl = document.createElement("p");
            pEl.className = "my-1 leading-relaxed";
            appendInlineMarkdown(pEl, trimmed);
            container.appendChild(pEl);
            i += 1;
        }
    }

    function createBubble(item, csrfToken, isLatestAssistant, onFollowUpClick) {
        var wrapper = document.createElement("div");
        var isUser = item.role === "user";
        var isError = item.role === "error";

        wrapper.className = isUser ? "flex justify-end" : "flex flex-col items-start gap-2";

        var bubble = document.createElement("div");
        if (isUser) {
            bubble.className = "max-w-[85%] bg-[#3D6B4E] text-white px-3 py-2 rounded-2xl rounded-br-sm text-xs leading-relaxed whitespace-pre-line shadow-sm";
            bubble.textContent = item.content || "";
        } else if (isError) {
            bubble.className = "max-w-[92%] bg-rose-50 border border-rose-200 text-rose-800 px-3 py-2 rounded-xl text-xs leading-relaxed whitespace-pre-line";
            bubble.textContent = item.content || "";
        } else {
            bubble.className = "max-w-[95%] bg-white border border-slate-200 text-slate-800 px-3.5 py-2.5 rounded-2xl rounded-bl-sm text-xs leading-relaxed shadow-sm";
            renderMarkdownInto(bubble, item.content || "");
        }
        wrapper.appendChild(bubble);

        if (!isUser && !isError && Array.isArray(item.products) && item.products.length > 0) {
            var prodList = document.createElement("div");
            prodList.className = "w-full max-w-[95%] space-y-1.5";
            item.products.forEach(function (prod) {
                prodList.appendChild(createProductCard(prod, csrfToken));
            });
            wrapper.appendChild(prodList);
        }

        if (isLatestAssistant && Array.isArray(item.followUps) && item.followUps.length > 0 && onFollowUpClick) {
            var followWrap = document.createElement("div");
            followWrap.className = "w-full max-w-[95%] bg-[#F5F8F5] border border-[#DCECE0] rounded-xl p-2.5 space-y-2";

            var followHeader = document.createElement("div");
            followHeader.className = "text-[11px] font-extrabold text-[#2F5C3E] flex items-center gap-1.5";

            var headerIcon = document.createElement("i");
            headerIcon.className = "fa-regular fa-lightbulb text-[#3D6B4E]";
            headerIcon.setAttribute("aria-hidden", "true");
            followHeader.appendChild(headerIcon);

            var label = document.createElement("span");
            label.textContent = "Gợi ý yêu cầu / câu hỏi cho AI";
            followHeader.appendChild(label);
            followWrap.appendChild(followHeader);

            var chipGroup = document.createElement("div");
            chipGroup.className = "flex flex-wrap gap-1.5";

            item.followUps.slice(0, 3).forEach(function (qText) {
                var fBtn = document.createElement("button");
                fBtn.type = "button";
                fBtn.setAttribute("data-chatbot-followup", "1");
                fBtn.className = "inline-flex items-center gap-1.5 px-3 py-1.5 rounded-full bg-white hover:bg-[#3D6B4E] text-[#2F5C3E] hover:text-white border border-[#C5DEC9] hover:border-[#3D6B4E] text-[11px] font-semibold text-left transition cursor-pointer shadow-sm";

                var btnText = document.createElement("span");
                btnText.textContent = qText;
                fBtn.appendChild(btnText);

                var btnArrow = document.createElement("i");
                btnArrow.className = "fa-solid fa-arrow-right text-[9px] opacity-70";
                btnArrow.setAttribute("aria-hidden", "true");
                fBtn.appendChild(btnArrow);

                fBtn.addEventListener("click", function () {
                    onFollowUpClick(qText);
                });
                chipGroup.appendChild(fBtn);
            });
            followWrap.appendChild(chipGroup);
            wrapper.appendChild(followWrap);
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
            var lastAssistantIdx = -1;
            for (var idx = history.length - 1; idx >= 0; idx -= 1) {
                if (history[idx].role === "assistant") {
                    lastAssistantIdx = idx;
                    break;
                }
            }
            history.forEach(function (item, idx) {
                var node = createBubble(item, csrfToken, idx === lastAssistantIdx, sendMessage);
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
                            followUps: Array.isArray(res.data.follow_up_questions) ? res.data.follow_up_questions : [],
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
