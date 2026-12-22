/**
 * EduPredict - Chart.js Data Visualizations
 * Uses real database metrics only (zero hardcoded chart arrays).
 */

window.EduCharts = {
    _commonTooltip: {
        backgroundColor: '#1E1B4B',
        titleFont: { family: 'Plus Jakarta Sans', weight: 'bold' },
        bodyFont: { family: 'Inter' },
        padding: 10,
        cornerRadius: 8
    },

    // 1. Subject-Wise Performance Bar Chart
    renderSubjectBarChart: function (canvasId, subjects, scores) {
        const ctx = document.getElementById(canvasId);
        if (!ctx || !subjects || subjects.length === 0) return null;

        return new Chart(ctx, {
            type: 'bar',
            data: {
                labels: subjects,
                datasets: [{
                    label: 'Average Score (%)',
                    data: scores,
                    backgroundColor: scores.map(s => s >= 75 ? 'rgba(124, 58, 237, 0.88)' : (s >= 60 ? 'rgba(245, 158, 11, 0.85)' : 'rgba(220, 38, 38, 0.85)')),
                    borderRadius: 8,
                    maxBarThickness: 54
                }]
            },
            options: {
                responsive: true,
                maintainAspectRatio: false,
                plugins: {
                    legend: { display: false },
                    tooltip: this._commonTooltip
                },
                scales: {
                    y: { beginAtZero: true, max: 100, grid: { color: 'rgba(226, 232, 240, 0.6)' } },
                    x: { grid: { display: false }, ticks: { font: { family: 'Inter', weight: '600' } } }
                }
            }
        });
    },

    // 2. Real Monthly Attendance Line Chart
    renderAttendanceLineChart: function (canvasId, months, attendancePcts) {
        const ctx = document.getElementById(canvasId);
        if (!ctx || !months || months.length === 0) return null;

        return new Chart(ctx, {
            type: 'line',
            data: {
                labels: months,
                datasets: [{
                    label: 'Attendance %',
                    data: attendancePcts,
                    borderColor: '#7C3AED',
                    backgroundColor: 'rgba(124, 58, 237, 0.12)',
                    fill: true,
                    tension: 0.32,
                    borderWidth: 2.5,
                    pointBackgroundColor: '#7C3AED',
                    pointBorderColor: '#FFFFFF',
                    pointBorderWidth: 2,
                    pointRadius: 4.5
                }, {
                    label: '75% Requirement',
                    data: Array(months.length).fill(75),
                    borderColor: '#DC2626',
                    borderWidth: 1.5,
                    borderDash: [5, 5],
                    fill: false,
                    pointRadius: 0
                }]
            },
            options: {
                responsive: true,
                maintainAspectRatio: false,
                plugins: {
                    legend: { position: 'top', labels: { font: { family: 'Inter', size: 11 } } },
                    tooltip: this._commonTooltip
                },
                scales: {
                    y: { min: 0, max: 100, grid: { color: 'rgba(226, 232, 240, 0.6)' } },
                    x: { grid: { display: false } }
                }
            }
        });
    },

    // 3. Examination Score Trend Line Chart
    renderExamTrendChart: function (canvasId, labels, scores) {
        const ctx = document.getElementById(canvasId);
        if (!ctx || !labels || labels.length === 0) return null;

        return new Chart(ctx, {
            type: 'line',
            data: {
                labels: labels,
                datasets: [{
                    label: 'Exam Score (%)',
                    data: scores,
                    borderColor: '#4C1D95',
                    backgroundColor: 'rgba(167, 139, 250, 0.2)',
                    fill: true,
                    tension: 0.28,
                    borderWidth: 2.5,
                    pointBackgroundColor: '#7C3AED',
                    pointRadius: 4
                }]
            },
            options: {
                responsive: true,
                maintainAspectRatio: false,
                plugins: {
                    legend: { display: false },
                    tooltip: this._commonTooltip
                },
                scales: {
                    y: { beginAtZero: true, max: 100, grid: { color: 'rgba(226, 232, 240, 0.6)' } },
                    x: { grid: { display: false }, ticks: { maxRotation: 35, font: { size: 10 } } }
                }
            }
        });
    },

    // 4. Prediction History vs Actual Score Chart
    renderPredictionHistoryChart: function (canvasId, labels, predicted, actual) {
        const ctx = document.getElementById(canvasId);
        if (!ctx || !labels || labels.length === 0) return null;

        return new Chart(ctx, {
            type: 'line',
            data: {
                labels: labels,
                datasets: [
                    {
                        label: 'ML Predicted (%)',
                        data: predicted,
                        borderColor: '#7C3AED',
                        backgroundColor: 'rgba(124, 58, 237, 0.1)',
                        borderWidth: 2.5,
                        tension: 0.25,
                        pointRadius: 5,
                        pointBackgroundColor: '#7C3AED'
                    },
                    {
                        label: 'Current Actual Avg (%)',
                        data: actual,
                        borderColor: '#16A34A',
                        borderWidth: 2,
                        borderDash: [5, 5],
                        fill: false,
                        pointRadius: 3
                    }
                ]
            },
            options: {
                responsive: true,
                maintainAspectRatio: false,
                plugins: {
                    legend: { position: 'top', labels: { font: { family: 'Inter', size: 11 } } },
                    tooltip: this._commonTooltip
                },
                scales: {
                    y: { min: 30, max: 100, grid: { color: 'rgba(226, 232, 240, 0.6)' } },
                    x: { grid: { display: false } }
                }
            }
        });
    },

    // 5. Class Performance Comparison (Faculty Dashboard)
    renderClassPerformanceChart: function (canvasId, names, internalMarks, predictedMarks) {
        const ctx = document.getElementById(canvasId);
        if (!ctx || !names || names.length === 0) return null;

        return new Chart(ctx, {
            type: 'bar',
            data: {
                labels: names,
                datasets: [
                    {
                        label: 'Internal Avg (%)',
                        data: internalMarks,
                        backgroundColor: 'rgba(167, 139, 250, 0.85)',
                        borderRadius: 6
                    },
                    {
                        label: 'Predicted Final (%)',
                        data: predictedMarks,
                        backgroundColor: '#7C3AED',
                        borderRadius: 6
                    }
                ]
            },
            options: {
                responsive: true,
                maintainAspectRatio: false,
                plugins: {
                    legend: { position: 'top', labels: { font: { family: 'Inter', weight: '600', size: 11 } } },
                    tooltip: this._commonTooltip
                },
                scales: {
                    y: { beginAtZero: true, max: 100, grid: { color: 'rgba(226, 232, 240, 0.6)' } },
                    x: { grid: { display: false } }
                }
            }
        });
    },

    // 6. Risk Distribution Doughnut Chart (Admin Dashboard)
    renderRiskDoughnutChart: function (canvasId, low, medium, high) {
        const ctx = document.getElementById(canvasId);
        if (!ctx) return null;

        return new Chart(ctx, {
            type: 'doughnut',
            data: {
                labels: ['Low Risk', 'Medium Risk', 'High Risk'],
                datasets: [{
                    data: [low, medium, high],
                    backgroundColor: ['#16A34A', '#F59E0B', '#DC2626'],
                    borderWidth: 2,
                    borderColor: '#FFFFFF'
                }]
            },
            options: {
                responsive: true,
                maintainAspectRatio: false,
                cutout: '68%',
                plugins: {
                    legend: { position: 'bottom', labels: { font: { family: 'Inter', weight: '600' } } },
                    tooltip: this._commonTooltip
                }
            }
        });
    }
};
