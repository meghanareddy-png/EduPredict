/**
 * EduPredict - GitHub Pages Full-Parity Client Controller
 * Renders the exact same Unified Hub UI (Home, Login, Student, Faculty, Parent,
 * Admin, Notification Center) backed by static/data/demo_snapshot.json and
 * reusing static/css/style.css, static/css/dashboard.css, and static/js/charts.js.
 */

(function () {
    let SNAP = null;
    let activeTab = "home";
    let activeRole = null; // null on home/login, else 'student'|'faculty'|'parent'|'admin'
    let chartInstances = [];
    let studyTasks = [];
    let interventions = [];
    let notifsState = { student: [], parent: [], faculty: [], admin: [] };

    const DEMO_META = {
        admin:   { name: "Srinivas Reddy", initials: "SR", role: "admin",   subtitle: "ADMIN • ROOT ACCESS" },
        student: { name: "Sai Teja",       initials: "ST", role: "student", subtitle: "STU1001 • Class CSE-3A" },
        faculty: { name: "Vidya Devi",     initials: "VD", role: "faculty", subtitle: "FAC101 • CSE" },
        parent:  { name: "Venkatesh",      initials: "VE", role: "parent",  subtitle: "Parent / Guardian Portal" }
    };

    const $ = id => document.getElementById(id);
    const esc = s => String(s ?? "").replace(/&/g,"&amp;").replace(/</g,"&lt;").replace(/>/g,"&gt;").replace(/"/g,"&quot;").replace(/'/g,"&#39;");

    function destroyCharts() {
        chartInstances.forEach(c => { try { if (c) c.destroy(); } catch (e) {} });
        chartInstances = [];
    }

    function flash(msg, type = "info") {
        const box = $("gh-flash");
        if (!box) return;
        const el = document.createElement("div");
        el.className = `alert alert-${type}`;
        el.style.margin = "0.75rem 1.25rem 0";
        el.innerHTML = `<span>${esc(msg)}</span><button type="button" style="background:none;border:none;cursor:pointer;font-weight:bold;color:inherit;" onclick="this.parentElement.remove();">&times;</button>`;
        box.appendChild(el);
        setTimeout(() => { el.style.opacity = "0"; setTimeout(() => el.remove(), 400); }, 4200);
    }

    function updateBell() {
        const wrap = $("notif-bell-wrapper");
        const badge = $("notif-badge");
        const list = $("notif-list");
        if (!wrap || !badge || !list) return;

        if (!activeRole) {
            wrap.style.display = "none";
            return;
        }
        wrap.style.display = "flex";
        const items = notifsState[activeRole] || [];
        const unread = items.filter(n => !n.is_read).length;
        badge.textContent = unread > 99 ? "99+" : String(unread);
        badge.style.display = unread > 0 ? "inline-flex" : "none";

        if (!items.length) {
            list.innerHTML = `<div class="notif-empty">No notifications yet. You're all caught up.</div>`;
            return;
        }
        list.innerHTML = items.slice(0, 10).map(n => `
            <div class="notif-item ${n.is_read ? "" : "notif-item-unread"}">
                <div class="notif-item-top">
                    <div class="notif-item-title">${n.is_read ? "" : `<span class="notif-unread-dot"></span>`}${esc(n.title)}</div>
                    <span class="notif-item-time">${esc(n.short_time || "")}</span>
                </div>
                <p class="notif-item-msg">${esc((n.message || "").slice(0, 130))}${(n.message || "").length > 130 ? "..." : ""}</p>
                <div class="notif-item-footer">
                    <div class="notif-item-tags">
                        ${n.student_name ? `<span class="notif-meta-student">${esc(n.student_name)}</span>` : ""}
                        ${n.risk_level ? `<span class="notif-risk-pill status-${n.risk_level.toLowerCase()}">${esc(n.risk_level)} Risk</span>` : ""}
                    </div>
                    ${n.is_read ? "" : `<button type="button" class="notif-mark-btn" onclick="GHApp.markRead(${n.id}, event)">Mark read</button>`}
                </div>
            </div>
        `).join("");
    }

    function setActiveHeaderTab(key) {
        document.querySelectorAll(".hub-tab").forEach(btn => {
            btn.classList.toggle("active", btn.dataset.tab === key);
        });
    }

    function switchTab(tab) {
        activeTab = tab;
        const progress = $("hub-progress");
        if (progress) { progress.classList.remove("done"); progress.classList.add("loading"); }
        if (["student", "faculty", "parent", "admin"].includes(tab)) {
            activeRole = tab;
        } else if (tab === "home" || tab === "login" || tab === "register") {
            if (tab === "login") activeRole = null;
        }
        setActiveHeaderTab(tab === "register" ? "login" : (tab === "notifications" ? activeRole || "home" : tab));
        updateBell();
        render();
        const scroller = $("gh-viewport");
        if (scroller) scroller.scrollTop = 0;
        if (progress) setTimeout(() => { progress.classList.remove("loading"); progress.classList.add("done"); setTimeout(() => progress.classList.remove("done"), 250); }, 150);
    }

    // ---------- HOME (exact match to templates/index.html) ----------
    function renderHome() {
        const s0 = SNAP ? SNAP.students[0] : { pred: 93.2, att_pct: 88.0, asg_pct: 100.0, risk: "LOW" };
        return `
        <section class="hero-section">
            <div class="container">
                <div class="hero-pill">✨ AI-POWERED STUDENT ACADEMIC MONITORING &amp; PREDICTION SYSTEM</div>
                <h1 class="hero-title">Predict Better. Perform Better.<br><span>Build a Brighter Future.</span></h1>
                <p class="hero-desc">An intelligent academic monitoring platform that connects students, parents, and faculty through AI-powered academic predictions, early risk detection, and personalized pedagogical insights.</p>
                <div class="hero-buttons">
                    <button type="button" class="btn btn-primary btn-lg" onclick="GHApp.switchTab('register')">Get Started</button>
                    <a href="#gh-features" class="btn btn-secondary btn-lg">Explore Features</a>
                </div>
                <div class="hero-preview">
                    <div style="display:flex;justify-content:space-between;align-items:center;border-bottom:1px solid var(--border-color);padding-bottom:0.8rem;margin-bottom:1.2rem;flex-wrap:wrap;gap:8px;">
                        <div style="display:flex;align-items:center;gap:8px;">
                            <span style="width:12px;height:12px;border-radius:50%;background:#EF4444;display:inline-block;"></span>
                            <span style="width:12px;height:12px;border-radius:50%;background:#F59E0B;display:inline-block;"></span>
                            <span style="width:12px;height:12px;border-radius:50%;background:#10B981;display:inline-block;"></span>
                            <span style="font-size:0.82rem;font-weight:700;color:var(--muted-text);margin-left:8px;">EduPredict AI Analytics Console Preview</span>
                        </div>
                        <span class="status-badge status-ontrack">🟢 Random Forest Model Active (R²: ${SNAP ? SNAP.admin.ml.r2 : "0.910"})</span>
                    </div>
                    <div style="display:grid;grid-template-columns:repeat(auto-fit,minmax(180px,1fr));gap:1rem;text-align:left;">
                        <div style="background:var(--bg-page);border:1px solid var(--border-purple);border-radius:12px;padding:1rem;">
                            <div style="font-size:0.76rem;color:var(--muted-text);font-weight:700;">PREDICTED EXAM SCORE</div>
                            <div style="font-size:1.8rem;font-weight:800;color:var(--primary-purple);margin:4px 0;">${s0.pred.toFixed(1)}%</div>
                            <div style="font-size:0.74rem;color:var(--success-green);font-weight:600;">★ Distinction Tier</div>
                        </div>
                        <div style="background:var(--bg-page);border:1px solid var(--border-purple);border-radius:12px;padding:1rem;">
                            <div style="font-size:0.76rem;color:var(--muted-text);font-weight:700;">ATTENDANCE METRIC</div>
                            <div style="font-size:1.8rem;font-weight:800;color:var(--main-text);margin:4px 0;">${s0.att_pct.toFixed(1)}%</div>
                            <div style="font-size:0.74rem;color:var(--success-green);font-weight:600;">Benchmark: ≥ 75% Met</div>
                        </div>
                        <div style="background:var(--bg-page);border:1px solid var(--border-purple);border-radius:12px;padding:1rem;">
                            <div style="font-size:0.76rem;color:var(--muted-text);font-weight:700;">ASSIGNMENT DISCIPLINE</div>
                            <div style="font-size:1.8rem;font-weight:800;color:var(--main-text);margin:4px 0;">${s0.asg_pct.toFixed(1)}%</div>
                            <div style="font-size:0.74rem;color:var(--primary-purple);font-weight:600;">Coursework Submissions</div>
                        </div>
                        <div style="background:var(--bg-page);border:1px solid var(--border-purple);border-radius:12px;padding:1rem;">
                            <div style="font-size:0.76rem;color:var(--muted-text);font-weight:700;">EARLY RISK STATUS</div>
                            <div style="font-size:1.8rem;font-weight:800;color:var(--success-green);margin:4px 0;">LOW</div>
                            <div style="font-size:0.74rem;color:var(--muted-text);">Multi-factor AI Evaluation</div>
                        </div>
                    </div>
                </div>
            </div>
        </section>

        <section id="gh-features" class="container" style="padding:4rem 1.5rem;">
            <div class="section-header">
                <span class="role-badge badge-student">CORE CAPABILITIES</span>
                <h2>Comprehensive Academic Intelligence</h2>
                <p>Built with enterprise machine learning and multi-tenant security to elevate student success.</p>
            </div>
            <div class="features-grid">
                <div class="feature-card"><div class="feature-icon-wrapper">🔮</div><h3>1. AI Academic Prediction</h3><p>Trained Scikit-learn regression and classification models evaluate attendance, continuous assessments, and study discipline to project terminal examination trajectories weeks in advance.</p></div>
                <div class="feature-card"><div class="feature-icon-wrapper">📈</div><h3>2. Student Performance Monitoring</h3><p>Comprehensive tracking of internal tests, practicals, and assignments with interactive Chart.js visualizations that reveal growth trajectories and milestone achievements.</p></div>
                <div class="feature-card"><div class="feature-icon-wrapper">📅</div><h3>3. Attendance Tracking</h3><p>Automated daily attendance logs with instant threshold warnings. Directly correlates lecture attendance with predicted final grade outcomes.</p></div>
                <div class="feature-card"><div class="feature-icon-wrapper">👨‍👩‍👧</div><h3>4. Parent Monitoring</h3><p>Verified parent-student relationships offer families transparent, real-time observation of attendance, scores, teacher feedback, and downloadable PDF progress reports.</p></div>
                <div class="feature-card"><div class="feature-icon-wrapper">📊</div><h3>5. Faculty Analytics</h3><p>Empowers teachers with class-wide risk heatmaps, low-attendance filters, quick marks logging, assignment management, and personalized student feedback tools.</p></div>
                <div class="feature-card"><div class="feature-icon-wrapper">💡</div><h3>6. Personalized Study Recommendations</h3><p>Automated pedagogical weakness detection generates tailored, constructive study habit adjustments and faculty consultation recommendations for every learner.</p></div>
            </div>
        </section>

        <section class="container" style="padding:3rem 1.5rem 5rem;">
            <div class="section-header">
                <span class="role-badge badge-faculty">STEP-BY-STEP PROCESS</span>
                <h2>How EduPredict Works</h2>
                <p>A closed-loop, data-driven cycle from initial data ingestion to measurable academic improvement.</p>
            </div>
            <div class="steps-grid-5">
                <div class="step-item"><div class="step-circle">1</div><h4>Collect Data</h4><p>Ingests attendance records, continuous test scores, practicals, and assignment completions.</p></div>
                <div class="step-item"><div class="step-circle">2</div><h4>Analyze Performance</h4><p>Aggregates multi-dimensional metrics across subjects and detects early signs of academic difficulty.</p></div>
                <div class="step-item"><div class="step-circle">3</div><h4>Predict Outcomes</h4><p>Random Forest Regressor forecasts final examination percentages and classifies academic risk levels.</p></div>
                <div class="step-item"><div class="step-circle">4</div><h4>Generate Advice</h4><p>Formulates specific, constructive action items for students, teachers, and verified parents.</p></div>
                <div class="step-item"><div class="step-circle">5</div><h4>Monitor Growth</h4><p>Continuously re-evaluates trajectories as new marks are logged, celebrating authentic progress.</p></div>
            </div>
        </section>

        <section class="container" style="padding:2rem 1.5rem 4rem;">
            <div style="background:var(--card-bg);border:1px solid var(--border-color);border-radius:16px;padding:2.5rem;">
                <div style="display:grid;grid-template-columns:repeat(auto-fit,minmax(260px,1fr));gap:2.5rem;align-items:center;">
                    <div>
                        <span class="role-badge badge-student">ABOUT EDUPREDICT</span>
                        <h2 style="font-size:2rem;margin:0.5rem 0 1rem;">Empowering Every Learner Before It's Too Late</h2>
                        <p style="color:var(--muted-text);font-size:1rem;line-height:1.7;margin-bottom:1.2rem;">In conventional university portals, student underperformance is typically identified only after final semester examinations—leaving zero time for remediation.</p>
                        <p style="color:var(--muted-text);font-size:1rem;line-height:1.7;margin-bottom:1.5rem;"><b>EduPredict</b> replaces retroactive grade-posting with proactive predictive guidance. By unifying students, faculty, and parents on a shared platform, we ensure vulnerable students receive targeted tutoring and encouragement weeks before examination halls open.</p>
                        <div style="display:flex;gap:1rem;flex-wrap:wrap;">
                            <button type="button" class="btn btn-primary" onclick="GHApp.switchTab('register')">Join EduPredict Today</button>
                            <button type="button" class="btn btn-secondary" onclick="GHApp.switchTab('login')">Sign In</button>
                        </div>
                    </div>
                    <div style="background:var(--bg-page);border:1px solid var(--border-purple);border-radius:14px;padding:2rem;text-align:center;">
                        <img src="static/images/edupredict-logo.png" alt="EduPredict Emblem" style="max-width:180px;height:auto;object-fit:contain;margin-bottom:1rem;">
                        <h3 style="font-size:1.25rem;color:var(--dark-purple);">Predict. Perform. Progress.</h3>
                        <p style="color:var(--muted-text);font-size:0.86rem;margin-top:0.5rem;">Full-stack architecture built with Python Flask, SQLite / MySQL, Scikit-learn, and Chart.js.</p>
                    </div>
                </div>
            </div>
        </section>

        <section class="container" style="padding:2rem 1.5rem 4rem;">
            <div class="section-header">
                <span class="role-badge badge-faculty">GET IN TOUCH</span>
                <h2>Contact EduPredict Institutional Support</h2>
                <p>Have questions about integrating EduPredict at your institution? Reach out to our technical team.</p>
            </div>
            <div style="max-width:600px;margin:0 auto;background:var(--card-bg);border:1px solid var(--border-color);border-radius:16px;padding:2rem;">
                <form onsubmit="event.preventDefault(); GHApp.flash('Thank you for contacting EduPredict! A representative will reach out shortly.', 'success'); this.reset();">
                    <div class="form-group"><label class="form-label">Your Name</label><input type="text" class="form-control" placeholder="e.g. Vidya Devi" required></div>
                    <div class="form-group"><label class="form-label">Institutional Email</label><input type="email" class="form-control" placeholder="name@university.edu" required></div>
                    <div class="form-group"><label class="form-label">Inquiry Message</label><textarea class="form-control" rows="4" placeholder="How can we assist your faculty or student department?" required></textarea></div>
                    <button type="submit" class="btn btn-primary" style="width:100%;">Send Inquiry</button>
                </form>
            </div>
        </section>
        `;
    }

    // ---------- LOGIN & REGISTER (exact match to templates/login.html) ----------
    function renderLogin() {
        return `
        <div class="auth-wrapper" style="min-height:calc(100vh - 66px);">
            <div class="auth-card">
                <div class="auth-header">
                    <img src="static/images/edupredict-logo.png" alt="EduPredict Logo">
                    <h2>Welcome to <span>EduPredict</span></h2>
                    <p>Predict. Perform. Progress. &bull; Sign in to your portal</p>
                </div>
                <div class="auth-demo-bar">
                    <span style="font-size:0.78rem;font-weight:700;color:var(--primary-purple);text-transform:uppercase;letter-spacing:0.5px;">⚡ Fast Test Drive (1-Click Instant Login):</span>
                    <div class="demo-pills-row" style="display:grid;grid-template-columns:1fr 1fr;gap:8px;margin-top:8px;">
                        <button type="button" class="btn btn-sm btn-secondary" style="font-size:0.78rem;flex-direction:column;gap:1px;padding:0.5rem;" onclick="GHApp.switchTab('admin')"><span>⚙️ Admin</span><small style="color:var(--muted-text);font-weight:600;">Srinivas Reddy</small></button>
                        <button type="button" class="btn btn-sm btn-secondary" style="font-size:0.78rem;flex-direction:column;gap:1px;padding:0.5rem;" onclick="GHApp.switchTab('student')"><span>📚 Student</span><small style="color:var(--muted-text);font-weight:600;">Sai Teja</small></button>
                        <button type="button" class="btn btn-sm btn-primary" style="font-size:0.78rem;flex-direction:column;gap:1px;padding:0.5rem;" onclick="GHApp.switchTab('faculty')"><span>🎓 Faculty</span><small style="color:rgba(255,255,255,0.88);font-weight:600;">Vidya Devi</small></button>
                        <button type="button" class="btn btn-sm btn-secondary" style="font-size:0.78rem;flex-direction:column;gap:1px;padding:0.5rem;" onclick="GHApp.switchTab('parent')"><span>👨‍👩‍👧 Parent</span><small style="color:var(--muted-text);font-weight:600;">Venkatesh</small></button>
                    </div>
                </div>
                <form onsubmit="GHApp.handleLogin(event)">
                    <div class="form-group">
                        <label class="form-label" for="gh-login-id">Username or Email *</label>
                        <input type="text" id="gh-login-id" class="form-control" placeholder="Enter username or email address" required>
                    </div>
                    <div class="form-group">
                        <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:0.4rem;">
                            <label class="form-label" for="gh-login-pw" style="margin-bottom:0;">Password *</label>
                            <a href="javascript:void(0)" onclick="GHApp.flash('Password reset link sent in live Flask mode.', 'info')" style="font-size:0.8rem;color:var(--primary-purple);">Forgot password?</a>
                        </div>
                        <input type="password" id="gh-login-pw" class="form-control" placeholder="Enter your password" required>
                    </div>
                    <div style="display:flex;align-items:center;justify-content:space-between;margin-bottom:1.5rem;">
                        <label style="display:flex;align-items:center;gap:8px;font-size:0.86rem;color:var(--muted-text);cursor:pointer;"><input type="checkbox"> Remember me</label>
                    </div>
                    <button type="submit" class="btn btn-primary" style="width:100%;padding:0.8rem;font-size:1rem;">Sign In to EduPredict</button>
                </form>
                <div style="text-align:center;margin-top:1.5rem;font-size:0.88rem;color:var(--muted-text);border-top:1px solid var(--border-color);padding-top:1rem;">
                    Don't have an account yet? <a href="javascript:void(0)" onclick="GHApp.switchTab('register')" style="font-weight:700;color:var(--primary-purple);">Register here</a>
                </div>
            </div>
        </div>`;
    }

    function renderRegister() {
        return `
        <div class="auth-wrapper" style="min-height:calc(100vh - 66px);">
            <div class="auth-card" style="max-width:540px;">
                <div class="auth-header">
                    <img src="static/images/edupredict-logo.png" alt="EduPredict Logo">
                    <h2>Create Your <span>Account</span></h2>
                    <p>Join EduPredict as a Student, Parent, or Faculty member</p>
                </div>
                <form onsubmit="event.preventDefault(); GHApp.flash('Account registration saves directly in the live Flask backend (run python app.py). Explore any demo role in 1 click!', 'info'); GHApp.switchTab('login');">
                    <div class="form-group"><label class="form-label">Role *</label><select class="form-control"><option>Student</option><option>Parent</option><option>Faculty</option></select></div>
                    <div class="form-group"><label class="form-label">Full Name *</label><input type="text" class="form-control" placeholder="e.g. Sai Teja" required></div>
                    <div class="form-group"><label class="form-label">Institutional Email *</label><input type="email" class="form-control" placeholder="name@domain.edu" required></div>
                    <div style="display:grid;grid-template-columns:1fr 1fr;gap:1rem;">
                        <div class="form-group"><label class="form-label">Password *</label><input type="password" class="form-control" placeholder="Min. 6 chars" required></div>
                        <div class="form-group"><label class="form-label">Confirm Password *</label><input type="password" class="form-control" placeholder="Re-enter" required></div>
                    </div>
                    <button type="submit" class="btn btn-primary" style="width:100%;padding:0.8rem;">Create Account</button>
                </form>
                <div style="text-align:center;margin-top:1.2rem;font-size:0.88rem;color:var(--muted-text);">
                    Already registered? <a href="javascript:void(0)" onclick="GHApp.switchTab('login')" style="font-weight:700;color:var(--primary-purple);">Sign in</a>
                </div>
            </div>
        </div>`;
    }

    // ---------- STUDENT DASHBOARD ----------
    function renderStudent() {
        const s = SNAP.students[0]; // Sai Teja
        const unread = (notifsState.student || []).filter(n => !n.is_read).length;
        const doneCount = studyTasks.filter(t => t.done).length;
        const hrsDone = studyTasks.filter(t => t.done).reduce((a, b) => a + b.hours, 0).toFixed(1);

        return `
        <div class="dashboard-layout" style="min-height:calc(100vh - 66px);">
            <aside class="dashboard-sidebar">
                <div class="sidebar-user-block">
                    <div class="user-avatar-circle">ST</div>
                    <div style="overflow:hidden;">
                        <div style="font-weight:700;font-size:0.92rem;color:var(--main-text);">${esc(s.name)}</div>
                        <div style="font-size:0.74rem;color:var(--primary-purple);font-weight:600;">${esc(s.code)} &bull; ${esc(s.class)}</div>
                    </div>
                </div>
                <ul class="sidebar-nav">
                    <li><a href="#gh-stu-overview" class="sidebar-link active">📊 Academic Overview</a></li>
                    <li><a href="#gh-stu-perf" class="sidebar-link">📈 Performance Analytics</a></li>
                    <li><a href="#gh-stu-insights" class="sidebar-link">✨ EduPredict AI Insights</a></li>
                    <li><a href="#gh-stu-sim" class="sidebar-link">🔮 Future Score Simulator</a></li>
                    <li><a href="#gh-stu-planner" class="sidebar-link">🗓️ Study Planner</a></li>
                    <li><a href="#gh-stu-hist" class="sidebar-link">🕒 Prediction History</a></li>
                    <li><a href="#gh-stu-asg" class="sidebar-link">📋 Assignments</a></li>
                    <li><a href="#gh-stu-act" class="sidebar-link">🏆 Activities</a></li>
                    <li><a href="javascript:void(0)" onclick="GHApp.switchTab('notifications')" class="sidebar-link">🔔 Risk Alerts &amp; Notifications (${unread})</a></li>
                </ul>
                <div class="sidebar-footer">
                    <button type="button" class="btn btn-primary btn-sm" style="width:100%;margin-bottom:8px;" onclick="window.print()">📥 Export / Print Report</button>
                    <button type="button" class="btn btn-secondary btn-sm" style="width:100%;" onclick="GHApp.switchTab('login')">Sign Out</button>
                </div>
            </aside>
            <div class="dashboard-main">
                <div class="dash-topbar" id="gh-stu-overview">
                    <div class="dash-greeting">
                        <h1>Welcome back, <span style="color:var(--primary-purple);">${esc(s.name)}</span>! 👋</h1>
                        <p>Overall Status: <b>${esc(s.indicator)}</b> &bull; ${esc(s.dept)} &bull; ${esc(s.sem)}</p>
                    </div>
                    <button type="button" class="btn btn-primary btn-sm" onclick="window.print()">📥 Export PDF</button>
                </div>
                <div class="demo-notice-banner"><span>ℹ️</span><span><b>Development/Demo Model Notice:</b> ${esc(s.demo_notice)}</span></div>
                <div class="kpi-grid">
                    <div class="kpi-card"><div class="kpi-label">TOTAL SUBJECTS</div><div class="kpi-value">5</div><div class="kpi-subtext">Active Curriculum</div></div>
                    <div class="kpi-card"><div class="kpi-label">ATTENDANCE</div><div class="kpi-value" style="color:var(--success-green);">${s.att_pct}%</div><div class="kpi-subtext">${s.att_sessions} / ${s.tot_sessions} sessions</div></div>
                    <div class="kpi-card"><div class="kpi-label">INTERNAL MARKS AVG</div><div class="kpi-value">${s.avg_internal}%</div><div class="kpi-subtext">Continuous assessments</div></div>
                    <div class="kpi-card"><div class="kpi-label">ASSIGNMENTS</div><div class="kpi-value">${s.asg_pct}%</div><div class="kpi-subtext">${s.asg_done} / ${s.asg_tot} submitted</div></div>
                    <div class="kpi-card"><div class="kpi-label">ML PREDICTED SCORE</div><div class="kpi-value" style="color:var(--primary-purple);">${s.pred}%</div><div class="kpi-subtext">Range: ${s.pred_low}–${s.pred_high}%</div></div>
                    <div class="kpi-card"><div class="kpi-label">ACADEMIC RISK</div><div class="kpi-value"><span class="status-badge status-${s.risk.toLowerCase()}">${s.risk.toUpperCase()}</span></div><div class="kpi-subtext">${esc(s.cat)}</div></div>
                </div>
                <div class="two-col-wide" id="gh-stu-perf">
                    <div class="dash-card" style="margin-bottom:0;"><h3 class="card-heading">📊 Subject-Wise Examination Performance</h3><div style="height:250px;"><canvas id="ghSubChart"></canvas></div></div>
                    <div class="dash-card" style="margin-bottom:0;"><h3 class="card-heading">📅 Monthly Attendance Trend</h3><div style="height:250px;"><canvas id="ghAttChart"></canvas></div></div>
                </div>
                <div class="dash-card"><h3 class="card-heading">📈 Chronological Examination Score Trend</h3><div style="height:220px;"><canvas id="ghTrendChart"></canvas></div></div>

                <div class="dash-card" id="gh-stu-insights" style="border-left:4px solid var(--primary-purple);">
                    <div style="display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:10px;margin-bottom:1rem;">
                        <div><span class="role-badge badge-faculty">✨ EDUPREDICT AI INSIGHTS</span><h3 style="font-size:1.25rem;margin-top:2px;">Evidence-Based Academic Intelligence</h3></div>
                        <span style="font-size:0.76rem;background:var(--bg-page);border:1px solid var(--border-purple);padding:4px 10px;border-radius:9999px;font-weight:600;">Model: ${esc(s.model_version)}</span>
                    </div>
                    <div class="insights-grid" style="margin-bottom:1.2rem;">
                        ${s.insights.map(ins => `
                            <div class="insight-card severity-${ins.severity}">
                                <div style="display:flex;justify-content:space-between;font-size:0.74rem;margin-bottom:4px;">
                                    <span style="font-weight:700;color:var(--primary-purple);text-transform:uppercase;">${esc(ins.category)}</span>
                                    <span style="color:var(--muted-text);font-weight:600;">${esc(ins.evidence)}</span>
                                </div>
                                <b style="font-size:0.92rem;display:block;margin-bottom:4px;">${esc(ins.title)}</b>
                                <p style="font-size:0.83rem;color:var(--muted-text);margin:0;">${esc(ins.message)}</p>
                            </div>`).join("")}
                    </div>
                    <div class="two-col-grid" style="margin-bottom:0;">
                        <div style="background:var(--bg-page);border:1px solid var(--border-purple);border-radius:12px;padding:1.1rem;">
                            <b style="font-size:0.9rem;color:var(--dark-purple);display:block;margin-bottom:0.75rem;">Key Factors Influencing Your Prediction</b>
                            ${s.factors.map(f => `
                                <div class="factor-row">
                                    <div class="factor-meta"><span><b>${esc(f.label)}</b> (${f.value}${esc(f.unit)} vs ${f.benchmark}${esc(f.unit)})</span><span style="font-weight:700;color:var(--success-green);">${f.importance_pct}% wt</span></div>
                                    <div class="factor-track"><div class="factor-bar ${f.direction}" style="width:${Math.min(100, Math.max(8, f.importance_pct * 2.5))}%;"></div></div>
                                </div>`).join("")}
                        </div>
                        <div style="background:var(--bg-page);border:1px solid var(--border-purple);border-radius:12px;padding:1.1rem;display:flex;flex-direction:column;gap:0.9rem;">
                            <div><b style="font-size:0.9rem;color:var(--dark-purple);display:block;margin-bottom:0.4rem;">Academic Risk Class Probabilities</b>
                                <div style="display:flex;gap:8px;flex-wrap:wrap;">${Object.entries(s.risk_probs).map(([k, v]) => `<span class="status-badge status-${k.toLowerCase()}" style="font-size:0.78rem;">${esc(k)}: ${v}%</span>`).join("")}</div>
                            </div>
                            <div><b style="font-size:0.85rem;color:var(--success-green);">Strengths:</b><p style="font-size:0.83rem;margin:3px 0 8px;">${esc(s.strengths.join(", ") || "Recording assessments...")}</p>
                                <b style="font-size:0.85rem;color:var(--danger-red);">Focus Subjects:</b><p style="font-size:0.83rem;margin:3px 0 0;">${esc(s.weak_subjects.join(", ") || "No subjects below 65% or declining.")}</p></div>
                            <div><b style="font-size:0.85rem;color:var(--primary-purple);">Actionable Recommendations:</b>
                                <ul style="margin:4px 0 0 1.2rem;font-size:0.82rem;line-height:1.5;">${s.recs.map(r => `<li>${esc(r)}</li>`).join("")}</ul></div>
                        </div>
                    </div>
                </div>

                <div class="simulator-card" id="gh-stu-sim">
                    <div style="display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:10px;margin-bottom:1rem;">
                        <div><span class="sim-tag-hypothetical">🧪 HYPOTHETICAL SIMULATION — DOES NOT ALTER SAVED ML PREDICTION</span><h2 style="font-size:1.5rem;color:var(--dark-purple);margin:6px 0 2px;">Future Score Simulator</h2></div>
                        <button type="button" class="btn btn-secondary btn-sm" onclick="GHApp.resetSim()">↺ Reset to Current</button>
                    </div>
                    <div style="display:grid;grid-template-columns:repeat(auto-fit,minmax(260px,1fr));gap:2rem;align-items:center;">
                        <div>
                            <div class="sim-slider-row"><div class="sim-slider-label"><span>Expected Internal Exam Marks</span><span class="sim-slider-val" id="sim-v-int">${Math.round(s.avg_internal)}%</span></div><input type="range" class="sim-range" id="sim-s-int" min="30" max="100" value="${Math.round(s.avg_internal)}" oninput="GHApp.updateSim()"></div>
                            <div class="sim-slider-row"><div class="sim-slider-label"><span>Expected Attendance Rate</span><span class="sim-slider-val" id="sim-v-att">${Math.round(s.att_pct)}%</span></div><input type="range" class="sim-range" id="sim-s-att" min="40" max="100" value="${Math.round(s.att_pct)}" oninput="GHApp.updateSim()"></div>
                            <div class="sim-slider-row"><div class="sim-slider-label"><span>Assignment Completion Rate</span><span class="sim-slider-val" id="sim-v-asg">${Math.round(s.asg_pct)}%</span></div><input type="range" class="sim-range" id="sim-s-asg" min="30" max="100" value="${Math.round(s.asg_pct)}" oninput="GHApp.updateSim()"></div>
                            <div class="sim-slider-row"><div class="sim-slider-label"><span>Practical Lab Marks</span><span class="sim-slider-val" id="sim-v-prac">${Math.round(s.practical)}%</span></div><input type="range" class="sim-range" id="sim-s-prac" min="30" max="100" value="${Math.round(s.practical)}" oninput="GHApp.updateSim()"></div>
                            <div class="sim-slider-row"><div class="sim-slider-label"><span>Daily Dedicated Study Hours</span><span class="sim-slider-val" id="sim-v-hrs">2.5 hrs</span></div><input type="range" class="sim-range" id="sim-s-hrs" min="0.5" max="8" step="0.5" value="2.5" oninput="GHApp.updateSim()"></div>
                        </div>
                        <div class="sim-comparison-card">
                            <div style="font-size:0.78rem;font-weight:700;color:var(--muted-text);text-transform:uppercase;">Simulated Projected Score</div>
                            <div class="sim-score-display" id="sim-out-score">${s.pred.toFixed(1)}%</div>
                            <div id="sim-out-delta" class="score-delta-badge delta-neutral" style="margin-bottom:0.8rem;">— Matches Current Baseline</div>
                            <div><span id="sim-out-cat" style="font-weight:700;font-size:0.95rem;">${esc(s.cat)}</span><div style="margin-top:6px;"><span id="sim-out-risk" class="status-badge status-${s.risk.toLowerCase()}">${esc(s.risk)} Risk</span></div></div>
                            <p style="font-size:0.73rem;color:var(--muted-text);margin-top:0.9rem;border-top:1px solid var(--border-color);padding-top:0.6rem;">Current Saved ML Prediction: <b>${s.pred}%</b></p>
                        </div>
                    </div>
                </div>

                <div class="dash-card" id="gh-stu-planner">
                    <div style="display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:10px;margin-bottom:1rem;">
                        <div><h3 class="card-heading" style="margin:0;">🗓️ Personalized Study Planner</h3><p style="font-size:0.84rem;color:var(--muted-text);">${doneCount} / ${studyTasks.length} completed &bull; <b>${hrsDone} hrs</b> logged</p></div>
                        <button type="button" class="btn btn-primary btn-sm" onclick="GHApp.autoPlan()">✨ Auto-Generate From Weak Areas</button>
                    </div>
                    <form onsubmit="GHApp.addTask(event)" style="display:flex;gap:8px;flex-wrap:wrap;margin-bottom:1rem;">
                        <input id="gh-task-title" class="form-control" style="flex:1;min-width:200px;padding:0.5rem 0.8rem;" placeholder="Add study target..." required>
                        <input id="gh-task-hrs" type="number" step="0.5" min="0.5" value="1.5" class="form-control" style="width:90px;padding:0.5rem;">
                        <select id="gh-task-prio" class="form-control" style="width:120px;padding:0.5rem;"><option>High</option><option selected>Medium</option><option>Low</option></select>
                        <button type="submit" class="btn btn-primary btn-sm">Add</button>
                    </form>
                    ${studyTasks.length ? studyTasks.map((t, i) => `
                        <div class="planner-task ${t.done ? "completed" : ""}">
                            <div style="display:flex;align-items:center;gap:10px;">
                                <button type="button" class="btn btn-sm ${t.done ? "btn-success" : "btn-secondary"}" style="padding:0.25rem 0.55rem;" onclick="GHApp.toggleTask(${i})">${t.done ? "✓" : "○"}</button>
                                <div><div class="task-title" style="font-weight:600;font-size:0.9rem;">${esc(t.title)}</div><div style="font-size:0.75rem;color:var(--muted-text);">${t.hours} hrs</div></div>
                            </div>
                            <div style="display:flex;align-items:center;gap:6px;">
                                <span class="status-badge status-${t.prio === "High" ? "high" : (t.prio === "Medium" ? "medium" : "low")}" style="font-size:0.72rem;">${esc(t.prio)}</span>
                                <button type="button" class="btn btn-secondary btn-sm" style="padding:0.25rem 0.55rem;color:var(--danger-red)!important;" onclick="GHApp.delTask(${i})">×</button>
                            </div>
                        </div>`).join("") : `<div class="empty-state">No study tasks yet. Add a target or click Auto-Generate above.</div>`}
                </div>

                <div class="dash-card" id="gh-stu-hist">
                    <h3 class="card-heading">🕒 Prediction History (Predicted vs Actual Average)</h3>
                    <div style="height:210px;margin-bottom:1rem;"><canvas id="ghHistChart"></canvas></div>
                    <div class="table-responsive"><table class="edu-table"><thead><tr><th>Timestamp</th><th>Predicted %</th><th>Actual Avg</th><th>Category</th><th>Risk</th><th>Model</th></tr></thead><tbody>
                        ${s.hist.slice().reverse().map(h => `<tr><td>${esc(h.full_date)}</td><td><b style="color:var(--primary-purple);">${h.pred}%</b></td><td>${h.actual}%</td><td>${esc(h.cat)}</td><td><span class="status-badge status-${h.risk.toLowerCase()}">${esc(h.risk)}</span></td><td><code>${esc(h.model)}</code></td></tr>`).join("")}
                    </tbody></table></div>
                </div>

                <div class="dash-card" id="gh-stu-asg">
                    <h3 class="card-heading">📋 Coursework Assignments &amp; Deadlines</h3>
                    <div class="table-responsive"><table class="edu-table"><thead><tr><th>Subject</th><th>Title</th><th>Due Date</th><th>Max</th><th>Status</th><th>Marks</th></tr></thead><tbody>
                        ${s.assignments.map(a => `<tr><td><b>${esc(a.code)}</b> - ${esc(a.subj)}</td><td><b>${esc(a.title)}</b></td><td>${esc(a.due)}</td><td>${a.max}</td><td><span class="status-badge ${a.sub && a.sub.done ? "status-low" : "status-high"}">${a.sub && a.sub.done ? "✓ Submitted" : "⏳ Pending"}</span></td><td>${a.sub && a.sub.marks !== null ? `<b>${a.sub.marks}</b> / ${a.max}` : "Awaiting"}</td></tr>`).join("")}
                    </tbody></table></div>
                </div>

                <div class="dash-card" id="gh-stu-act">
                    <h3 class="card-heading">🏆 Co-Curricular Activities &amp; Achievements</h3>
                    <div style="display:grid;grid-template-columns:repeat(auto-fit,minmax(250px,1fr));gap:1rem;">
                        ${s.activities.map(act => `<div style="background:var(--bg-page);border:1px solid var(--border-color);border-radius:12px;padding:1rem;"><span class="role-badge badge-faculty">${esc(act.type)}</span><h4 style="margin:4px 0 2px;">${esc(act.title)}</h4><div style="font-size:0.78rem;color:var(--primary-purple);font-weight:700;">${esc(act.level)} &bull; ${esc(act.date)}</div><p style="font-size:0.84rem;color:var(--muted-text);margin-top:6px;">${esc(act.desc)}</p></div>`).join("")}
                    </div>
                </div>
            </div>
        </div>`;
    }

    // ---------- FACULTY DASHBOARD ----------
    function renderFaculty() {
        const stus = SNAP.students;
        const avgPred = (stus.reduce((a, b) => a + b.pred, 0) / stus.length).toFixed(1);
        const avgAtt = (stus.reduce((a, b) => a + b.att_pct, 0) / stus.length).toFixed(1);
        const lowAtt = stus.filter(s => s.att_pct < 75).length;
        const atRisk = stus.filter(s => s.risk !== "Low").length;
        const unread = (notifsState.faculty || []).filter(n => !n.is_read).length;

        return `
        <div class="dashboard-layout" style="min-height:calc(100vh - 66px);">
            <aside class="dashboard-sidebar">
                <div class="sidebar-user-block"><div class="user-avatar-circle">VD</div><div><div style="font-weight:700;font-size:0.92rem;">Vidya Devi</div><div style="font-size:0.74rem;color:var(--primary-purple);font-weight:600;">FAC101 &bull; CSE</div></div></div>
                <ul class="sidebar-nav">
                    <li><a href="#gh-fac-ov" class="sidebar-link active">📊 Class Overview</a></li>
                    <li><a href="#gh-fac-charts" class="sidebar-link">📈 Performance Analytics</a></li>
                    <li><a href="#gh-fac-roster" class="sidebar-link">👥 Student Roster &amp; Risk</a></li>
                    <li><a href="#gh-fac-asg" class="sidebar-link">📋 Course Assignments</a></li>
                    <li><a href="javascript:void(0)" onclick="GHApp.switchTab('notifications')" class="sidebar-link">🔔 Risk Alerts &amp; Interventions (${unread})</a></li>
                </ul>
                <div class="sidebar-footer"><button type="button" class="btn btn-secondary btn-sm" style="width:100%;" onclick="GHApp.switchTab('login')">Sign Out</button></div>
            </aside>
            <div class="dashboard-main">
                <div class="dash-topbar" id="gh-fac-ov">
                    <div class="dash-greeting"><h1>Faculty Console &bull; <span style="color:var(--primary-purple);">Class CSE-3A</span> 🎓</h1><p>Welcome back, Vidya Devi! Monitor cohort trends, compare subjects, and intervene early.</p></div>
                </div>
                <div class="kpi-grid">
                    <div class="kpi-card"><div class="kpi-label">STUDENTS IN VIEW</div><div class="kpi-value">${stus.length}</div><div class="kpi-subtext">Class CSE-3A</div></div>
                    <div class="kpi-card"><div class="kpi-label">ASSIGNED SUBJECTS</div><div class="kpi-value">3</div><div class="kpi-subtext">CS501, CS502, CS503</div></div>
                    <div class="kpi-card"><div class="kpi-label">CLASS AVG PREDICTION</div><div class="kpi-value" style="color:var(--primary-purple);">${avgPred}%</div><div class="kpi-subtext">ML projected avg</div></div>
                    <div class="kpi-card"><div class="kpi-label">AVG ATTENDANCE</div><div class="kpi-value">${avgAtt}%</div><div class="kpi-subtext">Cohort average</div></div>
                    <div class="kpi-card"><div class="kpi-label">LOW ATTENDANCE</div><div class="kpi-value" style="color:var(--danger-red);">${lowAtt}</div><div class="kpi-subtext">Below 75%</div></div>
                    <div class="kpi-card"><div class="kpi-label">STUDENTS AT RISK</div><div class="kpi-value" style="color:var(--warning-orange);">${atRisk}</div><div class="kpi-subtext">Medium / High risk</div></div>
                </div>
                <div class="two-col-wide" id="gh-fac-charts">
                    <div class="dash-card" style="margin-bottom:0;"><h3 class="card-heading">📊 Student Comparison: Internal Avg vs ML Predicted</h3><div style="height:255px;"><canvas id="ghFacComp"></canvas></div></div>
                    <div class="dash-card" style="margin-bottom:0;"><h3 class="card-heading">📚 Subject-Wise Class Average</h3><div style="height:255px;"><canvas id="ghFacSub"></canvas></div></div>
                </div>
                <div class="dash-card" id="gh-fac-roster">
                    <div style="display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:10px;margin-bottom:1rem;">
                        <div>
                            <h3 class="card-heading" style="margin:0;">👥 Student List &amp; AI Risk Management</h3>
                            <p style="color:var(--muted-text);font-size:0.83rem;">Add, view, edit, delete, search, and manage assigned students.</p>
                        </div>
                        <div style="display:flex;align-items:center;gap:8px;flex-wrap:wrap;">
                            <input id="gh-roster-search" class="form-control" style="width:210px;padding:0.42rem 0.8rem;" placeholder="Search ID, name, dept..." oninput="GHApp.filterTable('gh-roster-search','gh-roster-tbl')">
                            <button type="button" class="btn btn-primary btn-sm" onclick="GHApp.openAddStudentModal()">+ Add Student</button>
                        </div>
                    </div>
                    <div class="table-responsive"><table class="edu-table" id="gh-roster-tbl"><thead><tr><th>Student ID</th><th>Student Name</th><th>Department</th><th>Semester</th><th>Section</th><th>Attendance</th><th>Performance</th><th>AI Risk</th><th>Actions</th></tr></thead><tbody>
                        ${stus.map(s => `<tr>
                            <td><b>${esc(s.code)}</b>${s.roll_number ? `<div style="font-size:0.72rem;color:var(--muted-text);">Roll: ${esc(s.roll_number)}</div>` : ""}</td>
                            <td><b>${esc(s.name)}</b><div style="font-size:0.74rem;color:var(--muted-text);">${esc(s.email)}</div></td>
                            <td>${esc(s.dept_code || "CSE")}</td>
                            <td>${esc(s.sem || "Semester 5")}</td>
                            <td><span class="role-badge badge-faculty" style="margin:0;">${esc(s.class)}</span></td>
                            <td><b style="color:${s.att_pct >= 75 ? "var(--success-green)" : "var(--danger-red)"};">${s.att_pct}%</b></td>
                            <td><b>${s.avg_internal}%</b><div style="font-size:0.72rem;color:var(--primary-purple);font-weight:700;">Pred: ${s.pred}%</div></td>
                            <td><span class="status-badge status-${s.risk.toLowerCase()}">${s.risk.toUpperCase()}</span></td>
                            <td><div style="display:flex;gap:4px;flex-wrap:nowrap;">
                                <button type="button" class="btn btn-secondary btn-sm" style="padding:0.28rem 0.5rem;" onclick="GHApp.viewStudentModal(${s.id})">View</button>
                                <button type="button" class="btn btn-secondary btn-sm" style="padding:0.28rem 0.5rem;" onclick="GHApp.openEditStudentModal(${s.id})">Edit</button>
                                <button type="button" class="btn btn-secondary btn-sm" style="padding:0.28rem 0.5rem;color:var(--danger-red)!important;" onclick="GHApp.deleteStudent(${s.id})">Del</button>
                            </div></td>
                        </tr>`).join("")}
                    </tbody></table></div>
                </div>
                <div class="dash-card" id="gh-fac-asg">
                    <h3 class="card-heading">📋 Uploaded Coursework Assignments</h3>
                    <div class="table-responsive"><table class="edu-table"><thead><tr><th>Subject</th><th>Title</th><th>Class</th><th>Due Date</th><th>Max</th><th>Submissions</th></tr></thead><tbody>
                        ${SNAP.admin.asgs.map(a => `<tr><td><b>${esc(a.code)}</b> - ${esc(a.subj)}</td><td><b>${esc(a.title)}</b></td><td><span class="role-badge badge-faculty">${esc(a.class)}</span></td><td>${esc(a.due)}</td><td>${a.max}</td><td><b>${a.subs}</b> received</td></tr>`).join("")}
                    </tbody></table></div>
                </div>
            </div>
        </div>`;
    }

    // ---------- PARENT DASHBOARD ----------
    function renderParent() {
        const s = SNAP.students[0]; // Sai Teja linked to Venkatesh
        const unread = (notifsState.parent || []).filter(n => !n.is_read).length;
        return `
        <div class="dashboard-layout" style="min-height:calc(100vh - 66px);">
            <aside class="dashboard-sidebar">
                <div class="sidebar-user-block"><div class="user-avatar-circle">VE</div><div><div style="font-weight:700;font-size:0.92rem;">Venkatesh</div><div style="font-size:0.74rem;color:var(--primary-purple);font-weight:600;">Parent / Guardian Portal</div></div></div>
                <ul class="sidebar-nav">
                    <li><a href="#gh-par-ov" class="sidebar-link active">📊 Academic Overview</a></li>
                    <li><a href="#gh-par-ins" class="sidebar-link">✨ AI Insights Summary</a></li>
                    <li><a href="#gh-par-marks" class="sidebar-link">📝 Exam Marks</a></li>
                    <li><a href="#gh-par-fb" class="sidebar-link">💬 Faculty Feedback</a></li>
                    <li><a href="javascript:void(0)" onclick="GHApp.switchTab('notifications')" class="sidebar-link">🔔 Risk Alerts &amp; Notifications (${unread})</a></li>
                </ul>
                <div class="sidebar-footer"><button type="button" class="btn btn-primary btn-sm" style="width:100%;margin-bottom:8px;" onclick="window.print()">📥 Monthly Report (PDF)</button><button type="button" class="btn btn-secondary btn-sm" style="width:100%;" onclick="GHApp.switchTab('login')">Sign Out</button></div>
            </aside>
            <div class="dashboard-main">
                <div class="dash-topbar" id="gh-par-ov">
                    <div class="dash-greeting"><h1>Monitoring: <span style="color:var(--primary-purple);">${esc(s.name)}</span> 🎓</h1><p>ID: <b>${esc(s.code)}</b> &bull; Class: <b>${esc(s.class)}</b> &bull; Status: <b>${esc(s.indicator)}</b></p></div>
                </div>
                <div class="kpi-grid">
                    <div class="kpi-card"><div class="kpi-label">ATTENDANCE RATE</div><div class="kpi-value" style="color:var(--success-green);">${s.att_pct}%</div><div class="kpi-subtext">${s.att_sessions}/${s.tot_sessions} sessions</div></div>
                    <div class="kpi-card"><div class="kpi-label">INTERNAL MARKS</div><div class="kpi-value">${s.avg_internal}%</div><div class="kpi-subtext">Continuous avg</div></div>
                    <div class="kpi-card"><div class="kpi-label">ASSIGNMENTS</div><div class="kpi-value">${s.asg_pct}%</div><div class="kpi-subtext">${s.asg_done}/${s.asg_tot} submitted</div></div>
                    <div class="kpi-card"><div class="kpi-label">PREDICTED SCORE</div><div class="kpi-value" style="color:var(--primary-purple);">${s.pred}%</div><div class="kpi-subtext">Range: ${s.pred_low}–${s.pred_high}%</div></div>
                    <div class="kpi-card"><div class="kpi-label">ACADEMIC RISK</div><div class="kpi-value"><span class="status-badge status-${s.risk.toLowerCase()}">${s.risk.toUpperCase()}</span></div><div class="kpi-subtext">${esc(s.cat)}</div></div>
                    <div class="kpi-card"><div class="kpi-label">TOTAL SUBJECTS</div><div class="kpi-value">5</div><div class="kpi-subtext">Enrolled courses</div></div>
                </div>
                <div class="two-col-wide">
                    <div class="dash-card" style="margin-bottom:0;"><h3 class="card-heading">📊 Subject-Wise Examination Performance</h3><div style="height:250px;"><canvas id="ghParSub"></canvas></div></div>
                    <div class="dash-card" style="margin-bottom:0;"><h3 class="card-heading">📅 Monthly Attendance Trend</h3><div style="height:250px;"><canvas id="ghParAtt"></canvas></div></div>
                </div>
                <div class="dash-card" id="gh-par-ins" style="border-left:4px solid var(--primary-purple);">
                    <h3 class="card-heading">✨ EduPredict AI Insights for ${esc(s.name)}</h3>
                    <div class="insights-grid">${s.insights.map(ins => `<div class="insight-card severity-${ins.severity}"><div style="display:flex;justify-content:space-between;font-size:0.74rem;margin-bottom:4px;"><span style="font-weight:700;color:var(--primary-purple);">${esc(ins.category)}</span><span style="color:var(--muted-text);">${esc(ins.evidence)}</span></div><b style="font-size:0.9rem;display:block;margin-bottom:4px;">${esc(ins.title)}</b><p style="font-size:0.82rem;color:var(--muted-text);margin:0;">${esc(ins.message)}</p></div>`).join("")}</div>
                </div>
                <div class="dash-card" id="gh-par-marks">
                    <h3 class="card-heading">📝 Subject Examination Marks</h3>
                    <div class="table-responsive"><table class="edu-table"><thead><tr><th>Code</th><th>Subject</th><th>Exam</th><th>Score</th><th>%</th></tr></thead><tbody>
                        ${s.marks.map(m => `<tr><td><b>${esc(m.code)}</b></td><td>${esc(m.name)}</td><td>${esc(m.exam)}</td><td><b>${m.obt}</b> / ${m.max}</td><td><b style="color:var(--success-green);">${((m.obt / m.max) * 100).toFixed(1)}%</b></td></tr>`).join("")}
                    </tbody></table></div>
                </div>
                <div class="two-col-grid" id="gh-par-fb" style="margin-bottom:0;">
                    <div class="dash-card" style="margin-bottom:0;"><h3 class="card-heading">💬 Faculty Feedback</h3>
                        ${s.feedback.map(f => `<div style="background:var(--bg-page);border-left:3px solid var(--primary-purple);border-radius:8px;padding:12px;"><div style="display:flex;justify-content:space-between;font-size:0.78rem;color:var(--muted-text);"><b>${esc(f.faculty)} &bull; ${esc(f.cat)}</b><span>${esc(f.date)}</span></div><p style="font-size:0.9rem;margin-top:4px;">"${esc(f.text)}"</p></div>`).join("")}
                    </div>
                    <div class="dash-card" style="margin-bottom:0;"><h3 class="card-heading">🏡 Recommended Home Support Tips</h3>
                        ${s.recs.map((r, i) => `<div style="background:var(--bg-page);border:1px solid var(--border-purple);border-radius:8px;padding:10px 14px;margin-bottom:8px;"><b style="font-size:0.82rem;color:var(--primary-purple);">Suggestion #${i + 1}</b><p style="font-size:0.86rem;margin-top:2px;">${esc(r)}</p></div>`).join("")}
                    </div>
                </div>
            </div>
        </div>`;
    }

    // ---------- ADMIN DASHBOARD ----------
    function renderAdmin() {
        const ad = SNAP.admin;
        const unread = (notifsState.admin || []).filter(n => !n.is_read).length;
        return `
        <div class="dashboard-layout" style="min-height:calc(100vh - 66px);">
            <aside class="dashboard-sidebar">
                <div class="sidebar-user-block"><div class="user-avatar-circle">SR</div><div><div style="font-weight:700;font-size:0.92rem;">Srinivas Reddy</div><div style="font-size:0.74rem;color:var(--warning-orange);font-weight:700;">ADMIN &bull; ROOT ACCESS</div></div></div>
                <ul class="sidebar-nav">
                    <li><a href="#gh-adm-ov" class="sidebar-link active">📊 Institutional Overview</a></li>
                    <li><a href="#gh-adm-dept" class="sidebar-link">🏢 Department Analytics</a></li>
                    <li><a href="#gh-adm-health" class="sidebar-link">💚 System &amp; ML Health</a></li>
                    <li><a href="#gh-adm-users" class="sidebar-link">👥 Users &amp; Roles (${ad.counts.users})</a></li>
                    <li><a href="#gh-adm-logs" class="sidebar-link">📜 Activity Logs</a></li>
                    <li><a href="javascript:void(0)" onclick="GHApp.switchTab('notifications')" class="sidebar-link">🔔 Risk Alert Center (${unread})</a></li>
                </ul>
                <div class="sidebar-footer"><button type="button" class="btn btn-secondary btn-sm" style="width:100%;" onclick="GHApp.switchTab('login')">Sign Out</button></div>
            </aside>
            <div class="dashboard-main">
                <div class="dash-topbar" id="gh-adm-ov">
                    <div class="dash-greeting"><h1>Administrator Console &bull; <span style="color:var(--primary-purple);">Institutional Hub</span> ⚙️</h1><p>Welcome back, <b>Srinivas Reddy</b>! Institutional analytics, user management, and ML health.</p></div>
                </div>
                <div class="kpi-grid">
                    <div class="kpi-card"><div class="kpi-label">TOTAL STUDENTS</div><div class="kpi-value" style="color:var(--primary-purple);">${ad.counts.students}</div><div class="kpi-subtext">Verified profiles</div></div>
                    <div class="kpi-card"><div class="kpi-label">FACULTY MEMBERS</div><div class="kpi-value">${ad.counts.faculty}</div><div class="kpi-subtext">Teaching staff</div></div>
                    <div class="kpi-card"><div class="kpi-label">REGISTERED PARENTS</div><div class="kpi-value">${ad.counts.parents}</div><div class="kpi-subtext">Family portals</div></div>
                    <div class="kpi-card"><div class="kpi-label">AVG PREDICTED SCORE</div><div class="kpi-value" style="color:var(--primary-purple);">${ad.overall.avg_predicted}%</div><div class="kpi-subtext">Institutional avg</div></div>
                    <div class="kpi-card"><div class="kpi-label">AVG ATTENDANCE</div><div class="kpi-value">${ad.overall.avg_attendance}%</div><div class="kpi-subtext">Across students</div></div>
                    <div class="kpi-card"><div class="kpi-label">DEPARTMENTS / SUBJ</div><div class="kpi-value">${ad.counts.depts} / ${ad.counts.subjects}</div><div class="kpi-subtext">Active catalog</div></div>
                </div>
                <div class="two-col-wide" id="gh-adm-dept">
                    <div class="dash-card" style="margin-bottom:0;"><h3 class="card-heading">🏢 Department-Wise Performance Statistics</h3>
                        <div class="table-responsive"><table class="edu-table"><thead><tr><th>Dept</th><th>Students</th><th>Faculty</th><th>Avg Att</th><th>Avg Marks</th><th>Avg Pred</th><th>At Risk</th></tr></thead><tbody>
                            ${ad.depts.map(d => `<tr><td><b>${esc(d.code)}</b><br><small style="color:var(--muted-text);">${esc(d.name)}</small></td><td>${d.student_count}</td><td>${d.faculty_count}</td><td>${d.avg_attendance}%</td><td>${d.avg_internal}%</td><td><b style="color:var(--primary-purple);">${d.avg_predicted}%</b></td><td><span class="status-badge status-${d.at_risk_count > 0 ? "medium" : "low"}">${d.at_risk_count}</span></td></tr>`).join("")}
                        </tbody></table></div>
                    </div>
                    <div class="dash-card" style="margin-bottom:0;"><h3 class="card-heading">🎯 Institutional Risk Distribution</h3><div style="height:220px;"><canvas id="ghAdmRisk"></canvas></div></div>
                </div>
                <div class="dash-card" id="gh-adm-health" style="border-left:4px solid var(--primary-purple);">
                    <div style="display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:10px;margin-bottom:1rem;">
                        <h3 class="card-heading" style="margin:0;">💚 System Health &amp; ML Model Status</h3>
                        <div style="display:flex;gap:8px;flex-wrap:wrap;"><span class="health-pill health-ok">● DB: ${esc(ad.counts.engine)}</span><span class="health-pill health-ok">● ML Artifacts: Ready</span><span class="status-badge status-ontrack">${esc(ad.ml.version)}</span></div>
                    </div>
                    <div style="display:grid;grid-template-columns:repeat(auto-fit,minmax(180px,1fr));gap:1rem;margin-bottom:1rem;">
                        <div style="background:var(--bg-page);border:1px solid var(--border-purple);border-radius:12px;padding:1rem;"><div style="font-size:0.75rem;font-weight:700;color:var(--muted-text);">REGRESSION R² SCORE</div><div style="font-size:1.7rem;font-weight:800;color:var(--primary-purple);">${ad.ml.r2}</div><div style="font-size:0.73rem;color:var(--muted-text);">MAE: ${ad.ml.mae}% &bull; RMSE: ${ad.ml.rmse}%</div></div>
                        <div style="background:var(--bg-page);border:1px solid var(--border-purple);border-radius:12px;padding:1rem;"><div style="font-size:0.75rem;font-weight:700;color:var(--muted-text);">RISK CLASSIFIER ACCURACY</div><div style="font-size:1.7rem;font-weight:800;color:var(--success-green);">${ad.ml.risk_acc}%</div><div style="font-size:0.73rem;color:var(--muted-text);">F1: ${ad.ml.risk_f1} &bull; Logistic Regression</div></div>
                        <div style="background:var(--bg-page);border:1px solid var(--border-purple);border-radius:12px;padding:1rem;"><div style="font-size:0.75rem;font-weight:700;color:var(--muted-text);">CATEGORY CLASSIFIER F1</div><div style="font-size:1.7rem;font-weight:800;">${ad.ml.cat_f1}</div><div style="font-size:0.73rem;color:var(--muted-text);">Acc: ${ad.ml.cat_acc}% &bull; Decision Tree</div></div>
                    </div>
                    <div style="display:flex;gap:8px;flex-wrap:wrap;">${Object.entries(ad.counts.tables).map(([k, v]) => `<span style="font-size:0.76rem;background:var(--bg-page);border:1px solid var(--border-color);padding:4px 10px;border-radius:8px;"><b>${esc(k)}:</b> ${v} rows</span>`).join("")}</div>
                </div>
                <div class="dash-card" id="gh-adm-users">
                    <div style="display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:10px;margin-bottom:1rem;">
                        <h3 class="card-heading" style="margin:0;">👥 User Directory &amp; Role Permissions</h3>
                        <input id="gh-user-search" class="form-control" style="width:230px;padding:0.4rem 0.8rem;" placeholder="Search users..." oninput="GHApp.filterTable('gh-user-search','gh-users-tbl')">
                    </div>
                    <div class="table-responsive"><table class="edu-table" id="gh-users-tbl"><thead><tr><th>ID</th><th>User</th><th>Email</th><th>Role</th><th>Status</th></tr></thead><tbody>
                        ${ad.users.map(u => `<tr><td>#${u.id}</td><td><b>${esc(u.name)}</b><br><code style="font-size:0.74rem;">${esc(u.username)}</code></td><td>${esc(u.email)}</td><td><span class="role-badge badge-${u.role}" style="margin:0;">${u.role.toUpperCase()}</span></td><td><span class="status-badge ${u.active ? "status-low" : "status-high"}">${u.active ? "Active" : "Disabled"}</span></td></tr>`).join("")}
                    </tbody></table></div>
                </div>
                <div class="dash-card" id="gh-adm-logs" style="margin-bottom:0;">
                    <h3 class="card-heading">📜 Recent System Activity Logs</h3>
                    <div class="table-responsive"><table class="edu-table"><thead><tr><th>Time</th><th>User</th><th>Role</th><th>Action</th><th>Details</th></tr></thead><tbody>
                        ${ad.logs.slice(0, 12).map(l => `<tr><td style="white-space:nowrap;font-size:0.8rem;">${esc(l.created_at)}</td><td><code>${esc(l.username)}</code></td><td><span class="role-badge badge-${esc(l.user_role)}" style="margin:0;">${esc(l.user_role.toUpperCase())}</span></td><td><b>${esc(l.action)}</b></td><td style="color:var(--muted-text);font-size:0.82rem;">${esc(l.details)}</td></tr>`).join("")}
                    </tbody></table></div>
                </div>
            </div>
        </div>`;
    }

    // ---------- NOTIFICATION CENTER ----------
    function renderNotificationsCenter() {
        const role = activeRole || "faculty";
        const meta = DEMO_META[role];
        const items = notifsState[role] || [];
        const unread = items.filter(n => !n.is_read).length;

        return `
        <div class="dashboard-layout" style="min-height:calc(100vh - 66px);">
            <aside class="dashboard-sidebar">
                <div class="sidebar-user-block"><div class="user-avatar-circle">${meta.initials}</div><div><div style="font-weight:700;font-size:0.92rem;">${esc(meta.name)}</div><div style="font-size:0.74rem;color:var(--primary-purple);font-weight:600;">${esc(role.toUpperCase())}</div></div></div>
                <ul class="sidebar-nav">
                    <li><a href="javascript:void(0)" onclick="GHApp.switchTab('${role}')" class="sidebar-link">← Back to Dashboard</a></li>
                    <li><a href="javascript:void(0)" class="sidebar-link active">All Notifications (${items.length})</a></li>
                </ul>
                <div class="sidebar-footer"><button type="button" class="btn btn-secondary btn-sm" style="width:100%;" onclick="GHApp.markAllRead()">Mark All Read</button></div>
            </aside>
            <div class="dashboard-main">
                <div class="dash-topbar">
                    <div class="dash-greeting"><h1>Notifications &amp; Academic Risk Alerts</h1><p>Unread: <b>${unread}</b> &bull; Scoped to <b>${esc(meta.name)}</b> (${esc(role.toUpperCase())})</p></div>
                    <button type="button" class="btn btn-secondary btn-sm" onclick="GHApp.markAllRead()">Mark All Read</button>
                </div>
                ${role === "faculty" ? `
                <div class="dash-card">
                    <h3 class="card-heading">Log Intervention Note &amp; Follow-Up Status</h3>
                    <form onsubmit="GHApp.addIntervention(event)" class="intervention-form-grid">
                        <div class="form-group" style="margin:0;"><label class="form-label">Student</label><select id="gh-iv-stu" class="form-control">${SNAP.students.map(s => `<option value="${s.name}">${esc(s.name)} (${esc(s.code)})</option>`).join("")}</select></div>
                        <div class="form-group" style="margin:0;"><label class="form-label">Status</label><select id="gh-iv-status" class="form-control"><option>Pending</option><option>In Progress</option><option>Resolved</option><option>Escalated</option></select></div>
                        <div class="form-group" style="margin:0;"><label class="form-label">Notes</label><input id="gh-iv-notes" class="form-control" placeholder="e.g. Scheduled extra lab review" required></div>
                        <button type="submit" class="btn btn-primary" style="height:44px;">Save Note</button>
                    </form>
                </div>` : ""}
                <div class="dash-card">
                    <h3 class="card-heading">Notification History</h3>
                    ${items.length ? items.map(n => `
                        <div class="notif-center-card ${n.is_read ? "" : "notification-unread"}">
                            <div style="display:flex;justify-content:space-between;align-items:flex-start;gap:12px;flex-wrap:wrap;">
                                <div>
                                    <div style="display:flex;align-items:center;gap:8px;flex-wrap:wrap;margin-bottom:4px;">
                                        ${n.is_read ? "" : `<span class="notif-unread-dot"></span>`}
                                        <b style="font-size:0.95rem;">${esc(n.title)}</b>
                                        ${n.student_name ? `<span class="notif-meta-student">${esc(n.student_name)}</span>` : ""}
                                        ${n.risk_level ? `<span class="status-badge status-${n.risk_level.toLowerCase()}" style="font-size:0.72rem;padding:2px 8px;">${esc(n.risk_level)} Risk</span>` : `<span class="role-badge badge-faculty" style="margin:0;">${esc(n.type)}</span>`}
                                    </div>
                                    <p style="font-size:0.87rem;margin:4px 0;">${esc(n.message)}</p>
                                    ${n.reasons ? `<div style="font-size:0.8rem;color:var(--muted-text);margin-top:4px;"><b>Key Factors:</b> ${esc(n.reasons)}</div>` : ""}
                                    ${n.recommendations ? `<div style="font-size:0.8rem;color:var(--dark-purple);margin-top:4px;"><b>Recommended:</b> ${esc(n.recommendations.replace(/ \| /g, "; "))}</div>` : ""}
                                </div>
                                <div style="text-align:right;flex-shrink:0;">
                                    <div style="font-size:0.75rem;color:var(--muted-text);margin-bottom:4px;">${esc(n.created_at || "")}</div>
                                    ${n.is_read ? `<span style="font-size:0.74rem;color:var(--muted-text);">Read</span>` : `<button type="button" class="btn btn-secondary btn-sm" onclick="GHApp.markRead(${n.id}, event)">Mark as read</button>`}
                                </div>
                            </div>
                        </div>`).join("") : `<div class="empty-state">No notifications for this role yet.</div>`}
                </div>
                ${(role === "faculty" || role === "admin") ? `
                <div class="dash-card" style="margin-bottom:0;">
                    <h3 class="card-heading">Faculty Intervention Activities</h3>
                    ${interventions.length ? interventions.map(iv => `<div style="background:var(--bg-page);border:1px solid var(--border-color);border-radius:10px;padding:10px 12px;margin-bottom:8px;"><div style="display:flex;justify-content:space-between;"><b>${esc(iv.student_name)}</b><span class="status-badge status-${iv.status === "Resolved" ? "low" : (iv.status === "Escalated" ? "high" : "medium")}" style="font-size:0.7rem;">${esc(iv.status)}</span></div><p style="font-size:0.83rem;margin:4px 0;">${esc(iv.notes)}</p><div style="font-size:0.74rem;color:var(--muted-text);">By ${esc(iv.faculty_name)}</div></div>`).join("") : `<div class="empty-state">No faculty intervention notes logged yet.</div>`}
                </div>` : ""}
            </div>
        </div>`;
    }

    function renderChartsForTab() {
        destroyCharts();
        if (!window.EduCharts || !SNAP) return;
        const s0 = SNAP.students[0];
        if (activeTab === "student") {
            chartInstances.push(EduCharts.renderSubjectBarChart("ghSubChart", s0.subjects.map(x => x.code), s0.subjects.map(x => x.avg_pct)));
            chartInstances.push(EduCharts.renderAttendanceLineChart("ghAttChart", s0.att_months, s0.att_month_pcts));
            chartInstances.push(EduCharts.renderExamTrendChart("ghTrendChart", s0.trend_labels, s0.trend_scores));
            chartInstances.push(EduCharts.renderPredictionHistoryChart("ghHistChart", s0.hist.map(h => h.date), s0.hist.map(h => h.pred), s0.hist.map(h => h.actual)));
        } else if (activeTab === "faculty") {
            chartInstances.push(EduCharts.renderClassPerformanceChart("ghFacComp", SNAP.students.map(s => s.name.split(" ")[0]), SNAP.students.map(s => s.avg_internal), SNAP.students.map(s => s.pred)));
            const codes = ["CS501", "CS502", "CS503"];
            const avgs = codes.map(c => {
                const vals = SNAP.students.flatMap(s => s.subjects.filter(x => x.code === c).map(x => x.avg_pct));
                return vals.length ? +(vals.reduce((a, b) => a + b, 0) / vals.length).toFixed(1) : 0;
            });
            chartInstances.push(EduCharts.renderSubjectBarChart("ghFacSub", codes, avgs));
        } else if (activeTab === "parent") {
            chartInstances.push(EduCharts.renderSubjectBarChart("ghParSub", s0.subjects.map(x => x.code), s0.subjects.map(x => x.avg_pct)));
            chartInstances.push(EduCharts.renderAttendanceLineChart("ghParAtt", s0.att_months, s0.att_month_pcts));
        } else if (activeTab === "admin") {
            const rc = SNAP.admin.overall.risk_counts;
            chartInstances.push(EduCharts.renderRiskDoughnutChart("ghAdmRisk", rc.Low || 0, rc.Medium || 0, rc.High || 0));
        }
    }

    function render() {
        const vp = $("gh-viewport");
        if (!vp) return;
        let html = "";
        if (activeTab === "home") html = renderHome();
        else if (activeTab === "login") html = renderLogin();
        else if (activeTab === "register") html = renderRegister();
        else if (activeTab === "student") html = renderStudent();
        else if (activeTab === "faculty") html = renderFaculty();
        else if (activeTab === "parent") html = renderParent();
        else if (activeTab === "admin") html = renderAdmin();
        else if (activeTab === "notifications") html = renderNotificationsCenter();
        vp.innerHTML = html;
        renderChartsForTab();
    }

    // ---------- Public Actions ----------
    window.GHApp = {
        switchTab,
        flash,
        handleLogin(e) {
            e.preventDefault();
            const id = ($("gh-login-id").value || "").trim().toLowerCase();
            if (id.includes("admin") || id.includes("srinivas")) switchTab("admin");
            else if (id.includes("faculty") || id.includes("vidya") || id.includes("sharma")) switchTab("faculty");
            else if (id.includes("parent") || id.includes("venkatesh") || id.includes("patel")) switchTab("parent");
            else switchTab("student");
            flash("Signed in to EduPredict demo session.", "success");
        },
        updateSim() {
            const s0 = SNAP.students[0];
            const i = parseFloat($("sim-s-int").value);
            const a = parseFloat($("sim-s-att").value);
            const g = parseFloat($("sim-s-asg").value);
            const p = parseFloat($("sim-s-prac").value);
            const h = parseFloat($("sim-s-hrs").value);
            $("sim-v-int").textContent = i + "%";
            $("sim-v-att").textContent = a + "%";
            $("sim-v-asg").textContent = g + "%";
            $("sim-v-prac").textContent = p + "%";
            $("sim-v-hrs").textContent = h + " hrs";
            // Ground-truth regression formula weights from ml/generate_dataset.py
            const raw = Math.min(99.5, Math.max(35.0, 0.35 * i + 0.25 * s0.avg_internal + 0.18 * p + 0.12 * g + 0.10 * a + 0.8 * h));
            const score = +raw.toFixed(1);
            const delta = +(score - s0.pred).toFixed(1);
            $("sim-out-score").textContent = score.toFixed(1) + "%";
            const dEl = $("sim-out-delta");
            dEl.textContent = delta > 0 ? `▲ +${delta}% vs Saved ML Prediction` : (delta < 0 ? `▼ ${delta}% vs Saved ML Prediction` : "— Matches Current Baseline");
            dEl.className = "score-delta-badge " + (delta > 0 ? "delta-positive" : (delta < 0 ? "delta-negative" : "delta-neutral"));
            const cat = score >= 85 ? "Distinction" : (score >= 70 ? "First Class" : (score >= 55 ? "Second Class" : "Remedial"));
            const risk = score >= 70 ? "Low" : (score >= 55 ? "Medium" : "High");
            $("sim-out-cat").textContent = cat;
            const rEl = $("sim-out-risk");
            rEl.textContent = risk + " Risk";
            rEl.className = "status-badge status-" + risk.toLowerCase();
        },
        resetSim() {
            const s0 = SNAP.students[0];
            $("sim-s-int").value = Math.round(s0.avg_internal);
            $("sim-s-att").value = Math.round(s0.att_pct);
            $("sim-s-asg").value = Math.round(s0.asg_pct);
            $("sim-s-prac").value = Math.round(s0.practical);
            $("sim-s-hrs").value = 2.5;
            this.updateSim();
        },
        addTask(e) {
            e.preventDefault();
            const title = $("gh-task-title").value.trim();
            if (!title) return;
            studyTasks.unshift({ title, hours: parseFloat($("gh-task-hrs").value) || 1.5, prio: $("gh-task-prio").value, done: false });
            render();
        },
        toggleTask(i) { studyTasks[i].done = !studyTasks[i].done; render(); },
        delTask(i) { studyTasks.splice(i, 1); render(); },
        autoPlan() {
            studyTasks.unshift({ title: "Weekly self-review & past exam paper practice", hours: 1.5, prio: "Medium", done: false });
            flash("Generated personalized study target from your academic profile.", "success");
            render();
        },
        filterTable(inputId, tblId) {
            const el = $(inputId);
            const q = (el ? el.value : "").toLowerCase().trim();
            document.querySelectorAll(`#${tblId} tbody tr`).forEach(tr => {
                tr.style.display = tr.innerText.toLowerCase().includes(q) ? "" : "none";
            });
        },
        viewStudentModal(id) {
            const s = SNAP.students.find(x => x.id === id);
            if (!s) return;
            $("gh-modal-body").innerHTML = `
                <h3 style="margin-bottom:0.3rem;">${esc(s.name)} (${esc(s.code)})</h3>
                <p style="color:var(--muted-text);font-size:0.86rem;margin-bottom:0.9rem;">${esc(s.dept)} &bull; ${esc(s.class)}${s.roll_number ? ` &bull; Roll: ${esc(s.roll_number)}` : ""}</p>
                <div style="display:grid;grid-template-columns:1fr 1fr;gap:0.75rem;margin-bottom:0.9rem;font-size:0.83rem;">
                    <div style="background:var(--bg-page);border:1px solid var(--border-color);border-radius:10px;padding:0.75rem;"><b>Student:</b> ${esc(s.email)}<br><b>Phone:</b> ${esc(s.phone || "Not provided")}<br><b>Year:</b> ${esc(s.academic_year || "2026-2027")}</div>
                    <div style="background:var(--bg-page);border:1px solid var(--border-color);border-radius:10px;padding:0.75rem;"><b>Parent:</b> ${esc(s.parent_name || "Not linked")}<br><b>Email:</b> ${esc(s.parent_email || "—")}<br><b>Phone:</b> ${esc(s.parent_phone || "—")}</div>
                </div>
                <div style="display:grid;grid-template-columns:repeat(3,1fr);gap:0.75rem;margin-bottom:1rem;">
                    <div class="kpi-card"><div class="kpi-label">ATTENDANCE</div><div class="kpi-value" style="font-size:1.4rem;">${s.att_pct}%</div></div>
                    <div class="kpi-card"><div class="kpi-label">INTERNAL AVG</div><div class="kpi-value" style="font-size:1.4rem;">${s.avg_internal}%</div></div>
                    <div class="kpi-card"><div class="kpi-label">PREDICTED</div><div class="kpi-value" style="font-size:1.4rem;color:var(--primary-purple);">${s.pred}%</div></div>
                </div>
                <p style="font-size:0.86rem;margin-bottom:0.5rem;"><b>Weak Areas:</b> ${esc(s.weak_areas)}</p>
                <b style="font-size:0.86rem;color:var(--primary-purple);">Recommendations:</b>
                <ul style="margin:4px 0 0 1.2rem;font-size:0.84rem;line-height:1.5;">${s.recs.map(r => `<li>${esc(r)}</li>`).join("")}</ul>`;
            $("gh-modal").classList.add("open");
        },
        _studentFormHtml(s) {
            const d = s || { name:"", code:"", email:"", phone:"", dept_code:"CSE", academic_year:"2026-2027", sem:"Semester 5", class:"Class CSE-3A", roll_number:"", parent_name:"", parent_email:"", parent_phone:"" };
            const isEdit = !!s;
            return `
                <h3 style="margin-bottom:0.3rem;">${isEdit ? "Edit Student Information" : "Add New Student"}</h3>
                <p style="font-size:0.82rem;color:var(--muted-text);margin-bottom:1rem;">${isEdit ? "Changes update locally on GitHub Pages; full DB persistence runs on localhost." : "Adds student to Faculty and Admin views (full DB persistence runs on localhost)."}</p>
                <form onsubmit="GHApp.saveStudent(event, ${isEdit ? s.id : "null"})">
                    <div style="display:grid;grid-template-columns:1fr 1fr;gap:0.75rem;">
                        <div class="form-group" style="margin-bottom:0.5rem;"><label class="form-label">Student Name *</label><input id="gh-sf-name" class="form-control" value="${esc(d.name)}" required></div>
                        <div class="form-group" style="margin-bottom:0.5rem;"><label class="form-label">Student ID *</label><input id="gh-sf-code" class="form-control" value="${esc(d.code)}" required></div>
                        <div class="form-group" style="margin-bottom:0.5rem;"><label class="form-label">Email *</label><input id="gh-sf-email" type="email" class="form-control" value="${esc(d.email)}" required></div>
                        <div class="form-group" style="margin-bottom:0.5rem;"><label class="form-label">Phone Number</label><input id="gh-sf-phone" class="form-control" value="${esc(d.phone || "")}"></div>
                        <div class="form-group" style="margin-bottom:0.5rem;"><label class="form-label">Department *</label><select id="gh-sf-dept" class="form-control"><option ${d.dept_code==="CSE"?"selected":""}>CSE</option><option ${d.dept_code==="ECE"?"selected":""}>ECE</option><option ${d.dept_code==="MECH"?"selected":""}>MECH</option></select></div>
                        <div class="form-group" style="margin-bottom:0.5rem;"><label class="form-label">Academic Year *</label><input id="gh-sf-year" class="form-control" value="${esc(d.academic_year || "2026-2027")}" required></div>
                        <div class="form-group" style="margin-bottom:0.5rem;"><label class="form-label">Semester *</label><select id="gh-sf-sem" class="form-control"><option ${d.sem==="Semester 5"?"selected":""}>Semester 5</option><option ${d.sem==="Semester 6"?"selected":""}>Semester 6</option></select></div>
                        <div class="form-group" style="margin-bottom:0.5rem;"><label class="form-label">Section *</label><input id="gh-sf-class" class="form-control" value="${esc(d.class)}" required></div>
                        <div class="form-group" style="margin-bottom:0.5rem;grid-column:span 2;"><label class="form-label">Roll Number</label><input id="gh-sf-roll" class="form-control" value="${esc(d.roll_number || "")}"></div>
                        <div class="form-group" style="margin-bottom:0.5rem;"><label class="form-label">Parent Name</label><input id="gh-sf-pname" class="form-control" value="${esc(d.parent_name || "")}"></div>
                        <div class="form-group" style="margin-bottom:0.5rem;"><label class="form-label">Parent Phone</label><input id="gh-sf-pphone" class="form-control" value="${esc(d.parent_phone || "")}"></div>
                        <div class="form-group" style="margin-bottom:0.5rem;grid-column:span 2;"><label class="form-label">Parent Email</label><input id="gh-sf-pemail" type="email" class="form-control" value="${esc(d.parent_email || "")}"></div>
                    </div>
                    <div style="display:flex;justify-content:flex-end;gap:8px;margin-top:0.8rem;">
                        <button type="button" class="btn btn-secondary" onclick="document.getElementById('gh-modal').classList.remove('open')">Cancel</button>
                        <button type="submit" class="btn btn-primary">Save</button>
                    </div>
                </form>`;
        },
        openAddStudentModal() {
            $("gh-modal-body").innerHTML = this._studentFormHtml(null);
            $("gh-modal").classList.add("open");
        },
        openEditStudentModal(id) {
            const s = SNAP.students.find(x => x.id === id);
            if (!s) return;
            $("gh-modal-body").innerHTML = this._studentFormHtml(s);
            $("gh-modal").classList.add("open");
        },
        saveStudent(e, editId) {
            e.preventDefault();
            const code = $("gh-sf-code").value.trim().toUpperCase();
            const email = $("gh-sf-email").value.trim().toLowerCase();
            const dup = SNAP.students.find(x => x.id !== editId && (x.code.toUpperCase() === code || x.email.toLowerCase() === email));
            if (dup) { flash("Duplicate Student ID or Email detected.", "danger"); return; }
            const deptCode = $("gh-sf-dept").value;
            const payload = {
                name: $("gh-sf-name").value.trim(), code, email,
                phone: $("gh-sf-phone").value.trim(), dept_code: deptCode,
                dept: deptCode === "CSE" ? "Computer Science & Engineering" : (deptCode === "ECE" ? "Electronics & Communication Engineering" : "Mechanical Engineering"),
                academic_year: $("gh-sf-year").value.trim(), sem: $("gh-sf-sem").value,
                class: $("gh-sf-class").value.trim(), roll_number: $("gh-sf-roll").value.trim(),
                parent_name: $("gh-sf-pname").value.trim(), parent_email: $("gh-sf-pemail").value.trim(), parent_phone: $("gh-sf-pphone").value.trim()
            };
            if (editId) {
                Object.assign(SNAP.students.find(x => x.id === editId), payload);
                flash(`Updated '${payload.name}' (${code}).`, "success");
            } else {
                const nextId = Math.max(0, ...SNAP.students.map(x => x.id)) + 1;
                SNAP.students.push(Object.assign({ id: nextId, att_pct: 0, att_sessions: 0, tot_sessions: 0, avg_internal: 0, practical: 0, asg_pct: 0, asg_done: 0, asg_tot: 0, pred: 70.0, pred_low: 65.0, pred_high: 75.0, cat: "First Class", risk: "Low", indicator: "Data Pending", subjects: [], trend_labels: [], trend_scores: [], insights: [], factors: [], recs: ["Log initial marks and attendance to generate full AI insights."], risk_probs: {}, weak_areas: "Awaiting initial academic records", marks: [], activities: [], feedback: [], assignments: [], hist: [] }, payload));
                SNAP.admin.counts.students = SNAP.students.length;
                flash(`Added student '${payload.name}' (${code}).`, "success");
            }
            $("gh-modal").classList.remove("open");
            render();
        },
        deleteStudent(id) {
            const s = SNAP.students.find(x => x.id === id);
            if (!s || !confirm(`Delete student ${s.name} (${s.code})?`)) return;
            SNAP.students = SNAP.students.filter(x => x.id !== id);
            SNAP.admin.counts.students = SNAP.students.length;
            flash(`Removed student '${s.name}'.`, "info");
            render();
        },
        markRead(id, ev) {
            if (ev) ev.stopPropagation();
            const list = notifsState[activeRole] || [];
            const item = list.find(n => n.id === id);
            if (item) item.is_read = true;
            updateBell();
            if (activeTab === "notifications") render();
        },
        markAllRead() {
            (notifsState[activeRole] || []).forEach(n => { n.is_read = true; });
            updateBell();
            if (activeTab === "notifications") render();
            flash("All notifications marked as read.", "info");
        },
        addIntervention(e) {
            e.preventDefault();
            interventions.unshift({
                student_name: $("gh-iv-stu").value,
                faculty_name: "Vidya Devi",
                status: $("gh-iv-status").value,
                notes: $("gh-iv-notes").value.trim()
            });
            flash("Intervention note saved.", "success");
            render();
        }
    };

    document.addEventListener("DOMContentLoaded", function () {
        // 3-second automatic splash screen (matches localhost exactly)
        const splash = $("splash-screen");
        if (splash) {
            setTimeout(() => {
                splash.classList.add("splash-hidden");
                setTimeout(() => { splash.style.display = "none"; }, 600);
            }, 3000);
        }

        // Dark mode toggle
        const themeBtn = $("hub-theme-toggle");
        if (localStorage.getItem("edupredict_theme") === "dark") {
            document.body.classList.add("dark-mode");
            if (themeBtn) themeBtn.textContent = "☀️";
        }
        if (themeBtn) {
            themeBtn.addEventListener("click", () => {
                document.body.classList.toggle("dark-mode");
                const isDark = document.body.classList.contains("dark-mode");
                localStorage.setItem("edupredict_theme", isDark ? "dark" : "light");
                themeBtn.textContent = isDark ? "☀️" : "🌙";
            });
        }

        // Notification bell dropdown toggle
        const bellBtn = $("notif-bell-btn");
        const dropdown = $("notif-dropdown");
        if (bellBtn && dropdown) {
            bellBtn.addEventListener("click", e => { e.stopPropagation(); dropdown.classList.toggle("open"); });
            document.addEventListener("click", e => { if (!dropdown.contains(e.target) && !bellBtn.contains(e.target)) dropdown.classList.remove("open"); });
        }
        const markAllBtn = $("notif-mark-all-btn");
        if (markAllBtn) markAllBtn.addEventListener("click", e => { e.stopPropagation(); GHApp.markAllRead(); });
        const viewAll = $("notif-view-all-link");
        if (viewAll) viewAll.addEventListener("click", e => { e.preventDefault(); dropdown.classList.remove("open"); switchTab("notifications"); });

        // Close modal on backdrop click
        const modal = $("gh-modal");
        if (modal) modal.addEventListener("click", e => { if (e.target === modal) modal.classList.remove("open"); });

        // Load exact database snapshot so GitHub Pages matches localhost data 1:1
        fetch("static/data/demo_snapshot.json")
            .then(r => r.json())
            .then(d => {
                SNAP = d;
                notifsState = JSON.parse(JSON.stringify(d.notifications));
                interventions = (d.admin.interventions || []).slice();
                render();
                updateBell();
            })
            .catch(() => {
                render();
                flash("Could not load snapshot data.", "warning");
            });
    });
})();
