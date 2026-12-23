/**
 * EduPredict - Dashboard Interactivity, Future Score Simulator & Modals
 */

document.addEventListener("DOMContentLoaded", function () {
    // 1. Future Score Simulator (Hypothetical Forecast — Debounced Live API)
    const sliderInt = document.getElementById("sim-slider-internal");
    const sliderAtt = document.getElementById("sim-slider-attendance");
    const sliderAsg = document.getElementById("sim-slider-assignment");
    const sliderPrac = document.getElementById("sim-slider-practical");
    const sliderHrs = document.getElementById("sim-slider-hours");

    const labelInt = document.getElementById("val-internal");
    const labelAtt = document.getElementById("val-attendance");
    const labelAsg = document.getElementById("val-assignment");
    const labelPrac = document.getElementById("val-practical");
    const labelHrs = document.getElementById("val-hours");

    const simScoreEl = document.getElementById("sim-result-score");
    const simRangeEl = document.getElementById("sim-result-range");
    const simDeltaEl = document.getElementById("sim-result-delta");
    const simCategoryEl = document.getElementById("sim-result-category");
    const simRiskEl = document.getElementById("sim-result-risk");
    const simErrorEl = document.getElementById("sim-error-msg");

    let simTimer = null;

    function updateSimLabels() {
        if (labelInt) labelInt.innerText = sliderInt.value + "%";
        if (labelAtt) labelAtt.innerText = sliderAtt.value + "%";
        if (labelAsg) labelAsg.innerText = sliderAsg.value + "%";
        if (labelPrac) labelPrac.innerText = sliderPrac.value + "%";
        if (labelHrs) labelHrs.innerText = sliderHrs.value + " hrs";
    }

    function runSimulation() {
        if (!sliderInt || !sliderAtt || !sliderAsg || !sliderPrac || !sliderHrs) return;
        updateSimLabels();
        if (simScoreEl) simScoreEl.style.opacity = "0.55";
        if (simErrorEl) simErrorEl.style.display = "none";

        fetch("/student/simulate", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({
                internal_marks: parseFloat(sliderInt.value),
                attendance: parseFloat(sliderAtt.value),
                assignment_pct: parseFloat(sliderAsg.value),
                practical_marks: parseFloat(sliderPrac.value),
                study_hours: parseFloat(sliderHrs.value)
            })
        })
        .then(response => response.json())
        .then(data => {
            if (simScoreEl) simScoreEl.style.opacity = "1";
            if (!data.success) {
                if (simErrorEl) {
                    simErrorEl.innerText = data.error || "Unable to compute simulation.";
                    simErrorEl.style.display = "block";
                }
                return;
            }
            const hypo = data.hypothetical;
            const delta = data.score_difference;

            if (simScoreEl) simScoreEl.innerText = hypo.predicted_percentage.toFixed(1) + "%";
            if (simRangeEl) simRangeEl.innerText = "Range: " + hypo.prediction_interval_low + "% – " + hypo.prediction_interval_high + "%";
            if (simCategoryEl) simCategoryEl.innerText = hypo.performance_category;
            if (simRiskEl) {
                simRiskEl.innerText = hypo.risk_level + " Risk";
                simRiskEl.className = "status-badge status-" + hypo.risk_level.toLowerCase();
            }
            if (simDeltaEl) {
                if (delta > 0) {
                    simDeltaEl.innerText = "▲ +" + delta.toFixed(1) + "% vs Saved ML Prediction";
                    simDeltaEl.className = "score-delta-badge delta-positive";
                } else if (delta < 0) {
                    simDeltaEl.innerText = "▼ " + delta.toFixed(1) + "% vs Saved ML Prediction";
                    simDeltaEl.className = "score-delta-badge delta-negative";
                } else {
                    simDeltaEl.innerText = "— Matches Current Baseline";
                    simDeltaEl.className = "score-delta-badge delta-neutral";
                }
            }
        })
        .catch(() => {
            if (simScoreEl) simScoreEl.style.opacity = "1";
            if (simErrorEl) {
                simErrorEl.innerText = "Network error while contacting prediction service.";
                simErrorEl.style.display = "block";
            }
        });
    }

    function scheduleSimulation() {
        updateSimLabels();
        clearTimeout(simTimer);
        simTimer = setTimeout(runSimulation, 140);
    }

    [sliderInt, sliderAtt, sliderAsg, sliderPrac, sliderHrs].forEach(el => {
        if (el) el.addEventListener("input", scheduleSimulation);
    });

    const resetBtn = document.getElementById("sim-reset-btn");
    if (resetBtn && sliderInt) {
        resetBtn.addEventListener("click", function () {
            [sliderInt, sliderAtt, sliderAsg, sliderPrac, sliderHrs].forEach(el => {
                if (el && el.dataset.baseline) el.value = el.dataset.baseline;
            });
            runSimulation();
        });
    }

    // 2. Client-side Search Filter (Faculty & Admin tables)
    const tableSearchInput = document.getElementById("table-search-input");
    if (tableSearchInput) {
        tableSearchInput.addEventListener("input", function () {
            const query = this.value.toLowerCase().trim();
            document.querySelectorAll(".searchable-table tbody tr").forEach(function (row) {
                row.style.display = row.innerText.toLowerCase().includes(query) ? "" : "none";
            });
        });
    }

    // 3. Sidebar active link highlighting on click
    const sidebarLinks = document.querySelectorAll(".dashboard-sidebar .sidebar-link[href^='#']");
    sidebarLinks.forEach(link => {
        link.addEventListener("click", function () {
            sidebarLinks.forEach(l => l.classList.remove("active"));
            this.classList.add("active");
        });
    });

    // 4. Sortable Table Headers (click column header to sort asc/desc)
    document.querySelectorAll(".sortable-table th[data-sort-col]").forEach(th => {
        th.style.cursor = "pointer";
        th.title = "Click to sort";
        th.addEventListener("click", function () {
            const table = th.closest("table");
            const tbody = table.querySelector("tbody");
            const colIdx = parseInt(th.getAttribute("data-sort-col"), 10);
            const sortType = th.getAttribute("data-sort-type") || "text";
            const currentDir = th.getAttribute("data-sort-dir") === "asc" ? "desc" : "asc";

            table.querySelectorAll("th[data-sort-col]").forEach(h => {
                h.removeAttribute("data-sort-dir");
                const ind = h.querySelector(".sort-indicator");
                if (ind) ind.textContent = "↕";
            });
            th.setAttribute("data-sort-dir", currentDir);
            const myInd = th.querySelector(".sort-indicator");
            if (myInd) myInd.textContent = currentDir === "asc" ? "↑" : "↓";

            const rows = Array.from(tbody.querySelectorAll("tr")).filter(r => r.querySelectorAll("td").length > 1);
            rows.sort((a, b) => {
                const aText = (a.children[colIdx].getAttribute("data-sort-val") || a.children[colIdx].innerText).trim();
                const bText = (b.children[colIdx].getAttribute("data-sort-val") || b.children[colIdx].innerText).trim();
                if (sortType === "num") {
                    const aNum = parseFloat(aText) || 0;
                    const bNum = parseFloat(bText) || 0;
                    return currentDir === "asc" ? aNum - bNum : bNum - aNum;
                }
                return currentDir === "asc" ? aText.localeCompare(bText) : bText.localeCompare(aText);
            });
            rows.forEach(r => tbody.appendChild(r));
        });
    });
});

// Faculty / Admin helper to load real Student Profile Modal via backend route
window.openStudentProfile = function (studentId, basePrefix) {
    const body = document.getElementById("studentProfileBody");
    if (!body) return;
    const prefix = basePrefix || "/faculty";
    const url = prefix === "/admin"
        ? "/admin/students/" + studentId + "/profile?modal=1"
        : "/faculty/student-profile/" + studentId + "?modal=1";
    body.innerHTML = "<div style='padding:2rem;text-align:center;color:var(--muted-text);'>Loading academic profile...</div>";
    openModal("studentProfileModal");
    fetch(url)
        .then(res => res.text())
        .then(html => { body.innerHTML = html; })
        .catch(() => { body.innerHTML = "<div style='padding:1.5rem;color:var(--danger-red);'>Failed to load student profile.</div>"; });
};

// Faculty helper to load student details into Edit Student modal
window.openEditStudentModal = function (studentId) {
    fetch("/faculty/students/" + studentId + "/json")
        .then(res => res.json())
        .then(data => {
            if (!data.success) {
                alert(data.error || "Unable to load student details.");
                return;
            }
            const s = data.student;
            const form = document.getElementById("editStudentForm");
            if (!form) return;
            form.action = "/faculty/students/" + s.id + "/edit";
            const setVal = (id, val) => { const el = document.getElementById(id); if (el) el.value = val || ""; };
            setVal("edit-full-name", s.full_name);
            setVal("edit-student-id", s.student_id);
            setVal("edit-email", s.email);
            setVal("edit-phone", s.phone);
            setVal("edit-department-id", s.department_id);
            setVal("edit-semester-id", s.semester_id);
            setVal("edit-academic-year", s.academic_year || "2026-2027");
            setVal("edit-class-grade", s.class_grade);
            setVal("edit-roll-number", s.roll_number);
            setVal("edit-parent-name", s.parent_name);
            setVal("edit-parent-email", s.parent_email);
            setVal("edit-parent-phone", s.parent_phone);
            openModal("editStudentModal");
        })
        .catch(() => alert("Network error while loading student information."));
};

// Faculty 11-section panel switcher (persists via URL hash so redirects reopen the right tab)
window.switchFacultyTab = function (sectionId, pushHash) {
    const sections = document.querySelectorAll(".faculty-section");
    if (!sections.length) return;
    const validTarget = document.getElementById("sec-" + sectionId) ? sectionId : "overview";
    sections.forEach(sec => sec.classList.toggle("active", sec.id === "sec-" + validTarget));
    document.querySelectorAll(".dashboard-sidebar .sidebar-link[data-tab]").forEach(link => {
        link.classList.toggle("active", link.getAttribute("data-tab") === validTarget);
    });
    if (pushHash !== false && history.replaceState) {
        history.replaceState(null, "", "#" + validTarget);
    }
    // Trigger Chart.js resize so charts render crisply when tab becomes visible
    if (window.Chart && Chart.instances) {
        Object.values(Chart.instances).forEach(ch => {
            if (ch && typeof ch.resize === "function") ch.resize();
        });
    }
    const main = document.querySelector(".dashboard-main");
    if (main) main.scrollTop = 0;
};

document.addEventListener("DOMContentLoaded", function () {
    const sections = document.querySelectorAll(".faculty-section");
    if (!sections.length) return;
    const rawHash = (window.location.hash || "#overview").replace("#", "");
    // Map legacy anchors cleanly
    const map = { "analytics": "overview", "students-roster": "students-roster" };
    const initial = map[rawHash] || rawHash || "overview";
    window.switchFacultyTab(initial, false);

    window.addEventListener("hashchange", function () {
        const h = (window.location.hash || "#overview").replace("#", "");
        window.switchFacultyTab(map[h] || h || "overview", false);
    });

    // Attendance status pill highlighting
    document.querySelectorAll(".att-pill input[type='radio']").forEach(radio => {
        radio.addEventListener("change", function () {
            const grp = radio.closest(".att-status-group");
            if (!grp) return;
            grp.querySelectorAll(".att-pill").forEach(p => {
                p.classList.remove("active-present", "active-absent", "active-late", "active-excused");
            });
            const lbl = radio.closest(".att-pill");
            if (lbl) lbl.classList.add("active-" + radio.value.toLowerCase());
        });
    });

    // Bulk Import drag-and-drop & file input binding
    const dropzone = document.getElementById("bulkDropzone");
    const fileInput = document.getElementById("bulkFileInput");
    if (dropzone && fileInput) {
        dropzone.addEventListener("click", () => fileInput.click());
        dropzone.addEventListener("dragover", e => { e.preventDefault(); dropzone.classList.add("dragover"); });
        dropzone.addEventListener("dragleave", () => dropzone.classList.remove("dragover"));
        dropzone.addEventListener("drop", e => {
            e.preventDefault();
            dropzone.classList.remove("dragover");
            if (e.dataTransfer.files && e.dataTransfer.files.length) {
                fileInput.files = e.dataTransfer.files;
                window.previewBulkImport();
            }
        });
        fileInput.addEventListener("change", () => {
            if (fileInput.files && fileInput.files.length) window.previewBulkImport();
        });
    }
});

// Mark all students in daily attendance checklist
window.markAllAttendance = function (status) {
    document.querySelectorAll(".att-status-group input[type='radio'][value='" + status + "']").forEach(r => {
        r.checked = true;
        r.dispatchEvent(new Event("change"));
    });
};

// Open Edit Mark modal
window.openEditMarkModal = function (id, studentName, subjectLabel, examType, obtained, maxMarks, remarks) {
    const form = document.getElementById("editMarkForm");
    if (!form) return;
    form.action = "/faculty/marks/" + id + "/edit";
    const setText = (elId, txt) => { const el = document.getElementById(elId); if (el) el.textContent = txt || ""; };
    const setVal = (elId, v) => { const el = document.getElementById(elId); if (el) el.value = v !== undefined && v !== null ? v : ""; };
    setText("edit-mark-student-label", studentName + " • " + subjectLabel);
    setVal("edit-mark-exam-type", examType);
    setVal("edit-mark-obtained", obtained);
    setVal("edit-mark-max", maxMarks);
    setVal("edit-mark-remarks", remarks);
    openModal("editMarkModal");
};

// Open Grade Assignment modal
window.openGradeModal = function (asgId, title, maxMarks) {
    const form = document.getElementById("gradeAssignmentForm");
    if (!form) return;
    form.action = "/faculty/assignments/" + asgId + "/grade";
    const t = document.getElementById("grade-asg-title");
    if (t) t.textContent = title + " (Max: " + maxMarks + ")";
    const m = document.getElementById("grade-max-marks");
    if (m) m.max = maxMarks;
    openModal("gradeAssignmentModal");
};

// Open Intervention Modal prefilled for a specific student
window.openInterventionModal = function (studentId, studentName) {
    const sel = document.getElementById("intervention-student-select");
    if (sel) sel.value = studentId;
    const lbl = document.getElementById("intervention-student-label");
    if (lbl) lbl.textContent = studentName ? ("Student: " + studentName) : "";
    openModal("interventionModal");
};

// Bulk Import State & Handlers
window._bulkPreviewRows = [];

window._escHtml = function (str) {
    return String(str === undefined || str === null ? "" : str)
        .replace(/&/g, "&amp;")
        .replace(/</g, "&lt;")
        .replace(/>/g, "&gt;")
        .replace(/"/g, "&quot;");
};

window.previewBulkImport = function () {
    const fileInput = document.getElementById("bulkFileInput");
    const statusEl = document.getElementById("bulkImportStatus");
    if (!fileInput || !fileInput.files || !fileInput.files.length) {
        if (statusEl) statusEl.innerHTML = "<div class='alert alert-warning'>Please choose an Excel (.xlsx) or CSV (.csv) file first.</div>";
        return;
    }
    const fd = new FormData();
    fd.append("file", fileInput.files[0]);
    if (statusEl) statusEl.innerHTML = "<div class='alert alert-info'>Validating uploaded file...</div>";

    fetch("/faculty/students/import/preview", { method: "POST", body: fd })
        .then(r => r.json())
        .then(data => {
            if (!data.success) {
                if (statusEl) statusEl.innerHTML = "<div class='alert alert-danger'>" + window._escHtml(data.error || "Upload failed.") + "</div>";
                return;
            }
            window._bulkPreviewRows = data.rows || [];
            window.renderBulkPreview(data.total, data.valid_count, data.invalid_count);
            if (statusEl) statusEl.innerHTML = "";
        })
        .catch(() => {
            if (statusEl) statusEl.innerHTML = "<div class='alert alert-danger'>Network error while validating file.</div>";
        });
};

window.renderBulkPreview = function (total, validCount, invalidCount) {
    const panel = document.getElementById("bulkPreviewPanel");
    const summary = document.getElementById("bulkPreviewSummary");
    const tbody = document.getElementById("bulkPreviewBody");
    if (!panel || !tbody) return;

    panel.style.display = "block";
    if (summary) {
        summary.innerHTML =
            "<span class='status-badge status-ontrack'>" + total + " Total</span> " +
            "<span class='status-badge status-low'>" + validCount + " Valid</span> " +
            "<span class='status-badge status-" + (invalidCount > 0 ? "high" : "low") + "'>" + invalidCount + " Invalid / Duplicate</span>";
    }

    const esc = window._escHtml;
    tbody.innerHTML = window._bulkPreviewRows.map((row, idx) => {
        const cls = row.valid ? "bulk-row-valid" : "bulk-row-invalid";
        const errHtml = row.valid
            ? "<span class='status-badge status-low' style='font-size:0.7rem;'>Ready</span>"
            : "<div style='color:var(--danger-red);font-size:0.75rem;'>" + (row.errors || []).map(esc).join("<br>") + "</div>";
        return "<tr class='" + cls + "' data-bulk-idx='" + idx + "'>" +
            "<td>" + row.row_number + "</td>" +
            "<td><input class='bulk-inline-input' data-field='full_name' value='" + esc(row.full_name) + "'></td>" +
            "<td><input class='bulk-inline-input' style='min-width:90px;' data-field='student_id' value='" + esc(row.student_id) + "'></td>" +
            "<td><input class='bulk-inline-input' style='min-width:150px;' data-field='email' value='" + esc(row.email) + "'></td>" +
            "<td><input class='bulk-inline-input' style='min-width:75px;' data-field='department' value='" + esc(row.department) + "'></td>" +
            "<td><input class='bulk-inline-input' style='min-width:95px;' data-field='semester' value='" + esc(row.semester) + "'></td>" +
            "<td><input class='bulk-inline-input' style='min-width:105px;' data-field='class_grade' value='" + esc(row.class_grade) + "'></td>" +
            "<td><input class='bulk-inline-input' style='min-width:140px;' data-field='parent_email' value='" + esc(row.parent_email) + "'></td>" +
            "<td>" + errHtml + "</td>" +
            "<td><button type='button' class='btn btn-secondary btn-sm' style='padding:2px 7px;color:var(--danger-red)!important;' onclick='removeBulkRow(" + idx + ")'>&times;</button></td>" +
            "</tr>";
    }).join("");
};

window.removeBulkRow = function (idx) {
    window._bulkPreviewRows.splice(idx, 1);
    const valid = window._bulkPreviewRows.filter(r => r.valid).length;
    window.renderBulkPreview(window._bulkPreviewRows.length, valid, window._bulkPreviewRows.length - valid);
};

window.collectBulkEditedRows = function () {
    const tbody = document.getElementById("bulkPreviewBody");
    if (!tbody) return [];
    const updated = [];
    tbody.querySelectorAll("tr[data-bulk-idx]").forEach(tr => {
        const idx = parseInt(tr.getAttribute("data-bulk-idx"), 10);
        const base = Object.assign({}, window._bulkPreviewRows[idx] || {});
        tr.querySelectorAll("input[data-field]").forEach(inp => {
            const field = inp.getAttribute("data-field");
            base[field] = inp.value.trim();
            if (field === "department") delete base.department_id;
            if (field === "semester") delete base.semester_id;
        });
        updated.push(base);
    });
    return updated;
};

window.commitBulkImport = function () {
    const rows = window.collectBulkEditedRows();
    const statusEl = document.getElementById("bulkImportStatus");
    const btn = document.getElementById("bulkCommitBtn");
    if (!rows.length) {
        if (statusEl) statusEl.innerHTML = "<div class='alert alert-warning'>No rows left to import.</div>";
        return;
    }
    if (btn) { btn.disabled = true; btn.textContent = "Importing..."; }
    fetch("/faculty/students/import/commit", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ rows: rows })
    })
        .then(r => r.json())
        .then(data => {
            if (btn) { btn.disabled = false; btn.textContent = "Import Students"; }
            if (!data.success) {
                if (statusEl) statusEl.innerHTML = "<div class='alert alert-danger'>" + window._escHtml(data.error || "Import failed.") + "</div>";
                return;
            }
            const esc = window._escHtml;
            let html = "<div class='alert alert-" + (data.imported_count > 0 ? "success" : "warning") + "'>" +
                "<b>Import Complete:</b> " + data.imported_count + " student(s) imported, " + data.failed_count + " failed.";
            if (data.failed && data.failed.length) {
                html += "<ul style='margin:6px 0 0 18px;font-size:0.82rem;'>" +
                    data.failed.map(f => "<li>Row " + f.row_number + " (" + esc(f.student_id || f.full_name) + "): " + esc(f.error) + "</li>").join("") +
                    "</ul>";
            }
            if (data.imported_count > 0) {
                html += "<div style='margin-top:8px;'><a href='/faculty/dashboard#students-roster' onclick='window.location.reload();' class='btn btn-primary btn-sm'>View Updated Roster</a></div>";
            }
            html += "</div>";
            if (statusEl) statusEl.innerHTML = html;
        })
        .catch(() => {
            if (btn) { btn.disabled = false; btn.textContent = "Import Students"; }
            if (statusEl) statusEl.innerHTML = "<div class='alert alert-danger'>Network error while importing students.</div>";
        });
};
