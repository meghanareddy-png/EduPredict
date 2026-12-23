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
