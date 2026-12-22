/**
 * EduPredict - Centralized Notification Bell Controller
 * Works in both the unified hub shell and standalone dashboard navbars.
 * Polls /api/notifications periodically for live unread counts and alert items.
 */

(function () {
    const BELL_POLL_MS = 20000;

    function escapeHtml(str) {
        return String(str || "")
            .replace(/&/g, "&amp;")
            .replace(/</g, "&lt;")
            .replace(/>/g, "&gt;")
            .replace(/"/g, "&quot;")
            .replace(/'/g, "&#39;");
    }

    function riskBadgeHtml(level) {
        if (!level) return "";
        const norm = String(level).toLowerCase();
        const cls = norm === "high" ? "status-high" : (norm === "medium" ? "status-medium" : "status-low");
        return `<span class="notif-risk-pill ${cls}">${escapeHtml(level)} Risk</span>`;
    }

    function openNotificationsCenter(event) {
        if (event) event.preventDefault();
        const dropdown = document.getElementById("notif-dropdown");
        if (dropdown) dropdown.classList.remove("open");

        const hubFrame = document.getElementById("hub-frame");
        if (hubFrame) {
            if (typeof startProgress === "function") startProgress();
            hubFrame.src = "/notifications";
        } else {
            window.location.href = "/notifications";
        }
    }

    function renderNotifications(data) {
        const badge = document.getElementById("notif-badge");
        const list = document.getElementById("notif-list");
        const wrapper = document.getElementById("notif-bell-wrapper");
        if (!badge || !list) return;

        if (!data.authenticated) {
            if (wrapper) wrapper.style.display = "none";
            return;
        }
        if (wrapper) wrapper.style.display = "flex";

        const unread = Number(data.unread_count || 0);
        badge.textContent = unread > 99 ? "99+" : String(unread);
        badge.style.display = unread > 0 ? "inline-flex" : "none";

        const items = data.notifications || [];
        if (!items.length) {
            list.innerHTML = `<div class="notif-empty">No notifications yet. You're all caught up.</div>`;
            return;
        }

        list.innerHTML = items.map(item => {
            const unreadClass = item.is_read ? "" : "notif-item-unread";
            const stuTag = item.student_name
                ? `<span class="notif-meta-student">${escapeHtml(item.student_name)}</span>`
                : "";
            const riskTag = item.risk_level ? riskBadgeHtml(item.risk_level) : "";
            const readBtn = item.is_read
                ? ""
                : `<button type="button" class="notif-mark-btn" data-notif-id="${item.id}" title="Mark as read">Mark read</button>`;
            const shortMsg = item.message && item.message.length > 135
                ? item.message.slice(0, 132) + "..."
                : (item.message || "");

            return `
                <div class="notif-item ${unreadClass}" data-id="${item.id}">
                    <div class="notif-item-top">
                        <div class="notif-item-title">
                            ${item.is_read ? "" : `<span class="notif-unread-dot"></span>`}
                            ${escapeHtml(item.title)}
                        </div>
                        <span class="notif-item-time">${escapeHtml(item.short_time || "")}</span>
                    </div>
                    <p class="notif-item-msg">${escapeHtml(shortMsg)}</p>
                    <div class="notif-item-footer">
                        <div class="notif-item-tags">
                            ${stuTag}
                            ${riskTag}
                        </div>
                        ${readBtn}
                    </div>
                </div>
            `;
        }).join("");

        list.querySelectorAll(".notif-mark-btn").forEach(btn => {
            btn.addEventListener("click", function (e) {
                e.stopPropagation();
                const id = this.getAttribute("data-notif-id");
                markOneRead(id);
            });
        });
    }

    function fetchNotifications() {
        fetch("/api/notifications?limit=10", { credentials: "same-origin" })
            .then(res => res.ok ? res.json() : null)
            .then(data => {
                if (data) renderNotifications(data);
            })
            .catch(() => {});
    }

    function markOneRead(notifId) {
        fetch(`/api/notifications/${notifId}/read`, {
            method: "POST",
            credentials: "same-origin",
            headers: { "Content-Type": "application/json" }
        })
        .then(res => res.ok ? res.json() : null)
        .then(data => {
            if (data && data.success) fetchNotifications();
        })
        .catch(() => {});
    }

    function markAllRead() {
        fetch("/api/notifications/read-all", {
            method: "POST",
            credentials: "same-origin",
            headers: { "Content-Type": "application/json" }
        })
        .then(res => res.ok ? res.json() : null)
        .then(data => {
            if (data && data.success) fetchNotifications();
        })
        .catch(() => {});
    }

    window.EduNotifications = {
        refresh: fetchNotifications,
        openCenter: openNotificationsCenter,
        markAllRead: markAllRead
    };

    document.addEventListener("DOMContentLoaded", function () {
        const bellBtn = document.getElementById("notif-bell-btn");
        const dropdown = document.getElementById("notif-dropdown");
        const markAllBtn = document.getElementById("notif-mark-all-btn");
        const viewAllLink = document.getElementById("notif-view-all-link");

        if (!bellBtn || !dropdown) return;

        bellBtn.addEventListener("click", function (e) {
            e.stopPropagation();
            const isOpen = dropdown.classList.toggle("open");
            if (isOpen) fetchNotifications();
        });

        if (markAllBtn) {
            markAllBtn.addEventListener("click", function (e) {
                e.stopPropagation();
                markAllRead();
            });
        }

        if (viewAllLink) {
            viewAllLink.addEventListener("click", openNotificationsCenter);
        }

        document.addEventListener("click", function (e) {
            if (!dropdown.contains(e.target) && !bellBtn.contains(e.target)) {
                dropdown.classList.remove("open");
            }
        });

        fetchNotifications();
        setInterval(fetchNotifications, BELL_POLL_MS);
    });
})();
