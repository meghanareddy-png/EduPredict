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
});

// Faculty helper to load real Student Profile Modal via backend route
window.openStudentProfile = function (studentId) {
    const body = document.getElementById("studentProfileBody");
    if (!body) return;
    body.innerHTML = "<div style='padding:2rem;text-align:center;color:var(--muted-text);'>Loading academic profile...</div>";
    openModal("studentProfileModal");
    fetch("/faculty/student-profile/" + studentId)
        .then(res => res.text())
        .then(html => { body.innerHTML = html; })
        .catch(() => { body.innerHTML = "<div style='padding:1.5rem;color:var(--danger-red);'>Failed to load student profile.</div>"; });
};
