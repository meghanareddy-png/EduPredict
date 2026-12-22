"""
EduPredict Machine Learning Inference, Explainability & Recommendation Engine
Provides:
- Strict input validation & preprocessing
- Multi-model inference (Regression score, Performance Category, Risk Level)
- Empirical prediction interval from Random Forest ensemble tree spread
- Calibrated risk class probabilities from Logistic Regression
- Per-student explainable AI factor contributions
- Future Score Simulator computation (clearly labeled hypothetical)
"""

import os
import json
import math
import joblib
import numpy as np
import pandas as pd

ARTIFACTS_DIR = os.path.join(os.path.dirname(__file__), "model_artifacts")

_REGRESSOR = None
_CAT_CLASSIFIER = None
_RISK_CLASSIFIER = None
_SCALER = None
_METADATA = None

FEATURE_NAMES = [
    "previous_semester_marks",
    "attendance_percentage",
    "internal_examination_marks",
    "assignment_completion_pct",
    "practical_examination_marks",
    "classroom_participation",
    "study_hours_per_day"
]

FEATURE_BOUNDS = {
    "previous_semester_marks": (0.0, 100.0, 70.0),
    "attendance_percentage": (0.0, 100.0, 75.0),
    "internal_examination_marks": (0.0, 100.0, 65.0),
    "assignment_completion_pct": (0.0, 100.0, 70.0),
    "practical_examination_marks": (0.0, 100.0, 70.0),
    "classroom_participation": (0.0, 10.0, 6.0),
    "study_hours_per_day": (0.0, 16.0, 2.5)
}

FRIENDLY_LABELS = {
    "previous_semester_marks": "Previous Semester Marks",
    "attendance_percentage": "Attendance Rate",
    "internal_examination_marks": "Internal Exam Marks",
    "assignment_completion_pct": "Assignment Completion",
    "practical_examination_marks": "Practical Exam Marks",
    "classroom_participation": "Classroom Participation",
    "study_hours_per_day": "Daily Study Hours"
}


def load_models():
    global _REGRESSOR, _CAT_CLASSIFIER, _RISK_CLASSIFIER, _SCALER, _METADATA
    if _REGRESSOR is None:
        reg_path = os.path.join(ARTIFACTS_DIR, "regressor.joblib")
        cat_path = os.path.join(ARTIFACTS_DIR, "cat_classifier.joblib")
        risk_path = os.path.join(ARTIFACTS_DIR, "risk_classifier.joblib")
        scaler_path = os.path.join(ARTIFACTS_DIR, "scaler.joblib")
        meta_path = os.path.join(ARTIFACTS_DIR, "metadata.json")

        if not os.path.exists(reg_path):
            from ml.train_model import train_and_save_models
            train_and_save_models()

        _REGRESSOR = joblib.load(reg_path)
        _CAT_CLASSIFIER = joblib.load(cat_path)
        _RISK_CLASSIFIER = joblib.load(risk_path)
        _SCALER = joblib.load(scaler_path)

        with open(meta_path, "r") as f:
            _METADATA = json.load(f)


def reload_models():
    """Clears in-memory model cache after retraining."""
    global _REGRESSOR, _CAT_CLASSIFIER, _RISK_CLASSIFIER, _SCALER, _METADATA
    _REGRESSOR = None
    _CAT_CLASSIFIER = None
    _RISK_CLASSIFIER = None
    _SCALER = None
    _METADATA = None
    load_models()


def validate_features(features: dict) -> dict:
    """Validates and sanitizes incoming feature values."""
    cleaned = {}
    for name, (low, high, default) in FEATURE_BOUNDS.items():
        raw = features.get(name, default)
        if raw is None or raw == "":
            val = default
        else:
            try:
                val = float(raw)
            except (TypeError, ValueError):
                raise ValueError(f"Invalid numeric value for '{FRIENDLY_LABELS[name]}'.")
            if not math.isfinite(val):
                raise ValueError(f"Non-finite value provided for '{FRIENDLY_LABELS[name]}'.")
        cleaned[name] = round(min(high, max(low, val)), 2)
    return cleaned


def _compute_influencing_factors(cleaned: dict) -> list:
    """
    Explains key factors driving the student's prediction relative to the
    training cohort average weighted by Random Forest feature importance.
    """
    meta = _METADATA or {}
    importances = meta.get("feature_importances", {})
    benchmarks = meta.get("feature_benchmarks", {
        "previous_semester_marks": 72.0,
        "attendance_percentage": 78.0,
        "internal_examination_marks": 73.0,
        "assignment_completion_pct": 75.0,
        "practical_examination_marks": 74.0,
        "classroom_participation": 6.5,
        "study_hours_per_day": 3.0
    })
    stds = meta.get("feature_stds", {
        "previous_semester_marks": 13.0,
        "attendance_percentage": 11.0,
        "internal_examination_marks": 12.0,
        "assignment_completion_pct": 12.0,
        "practical_examination_marks": 11.0,
        "classroom_participation": 1.8,
        "study_hours_per_day": 1.3
    })

    factors = []
    for col in FEATURE_NAMES:
        val = cleaned[col]
        bench = float(benchmarks.get(col, 70.0))
        std = float(stds.get(col, 10.0)) or 10.0
        imp = float(importances.get(col, 1.0 / len(FEATURE_NAMES)))
        z_score = (val - bench) / std
        impact_score = z_score * imp * 100.0
        unit = " hrs" if col == "study_hours_per_day" else ("/10" if col == "classroom_participation" else "%")
        diff = round(val - bench, 1)

        if abs(z_score) < 0.2:
            direction = "neutral"
            label = "On Cohort Average"
        elif z_score > 0:
            direction = "positive"
            label = "Positive Driver"
        else:
            direction = "negative"
            label = "Dragging Score Down"

        factors.append({
            "feature": col,
            "label": FRIENDLY_LABELS[col],
            "value": val,
            "benchmark": round(bench, 1),
            "unit": unit,
            "difference": diff,
            "importance_pct": round(imp * 100, 1),
            "impact_score": round(impact_score, 2),
            "direction": direction,
            "status_label": label
        })

    factors.sort(key=lambda f: abs(f["impact_score"]), reverse=True)
    return factors


def predict_student_performance(features: dict) -> dict:
    """
    Computes expected marks, empirical prediction interval, performance category,
    risk level with calibrated probabilities, influencing factors, weak areas,
    and tailored recommendations.
    """
    load_models()
    cleaned = validate_features(features)

    vector = pd.DataFrame([cleaned], columns=FEATURE_NAMES)

    # 1. Regression Score + Ensemble Tree Spread (honest uncertainty range)
    pred_score = float(_REGRESSOR.predict(vector)[0])
    pred_score = round(min(99.5, max(30.0, pred_score)), 2)

    tree_preds = np.array([tree.predict(vector.values)[0] for tree in _REGRESSOR.estimators_])
    tree_std = float(np.std(tree_preds))
    interval_low = round(max(30.0, pred_score - 1.28 * tree_std), 1)
    interval_high = round(min(99.5, pred_score + 1.28 * tree_std), 1)

    # 2. Performance Category
    pred_cat = str(_CAT_CLASSIFIER.predict(vector)[0])

    # 3. Risk Level + Calibrated Probabilities
    vector_scaled = _SCALER.transform(vector)
    pred_risk = str(_RISK_CLASSIFIER.predict(vector_scaled)[0])

    risk_probs = {}
    if hasattr(_RISK_CLASSIFIER, "predict_proba"):
        probs = _RISK_CLASSIFIER.predict_proba(vector_scaled)[0]
        for cls_name, prob in zip(_RISK_CLASSIFIER.classes_, probs):
            risk_probs[str(cls_name)] = round(float(prob) * 100, 1)

    # 4. Explainable AI Factors
    influencing_factors = _compute_influencing_factors(cleaned)

    # 5. Weak areas detection
    weak_areas = []
    if cleaned["attendance_percentage"] < 75.0:
        weak_areas.append(f"Low Attendance ({cleaned['attendance_percentage']}% < 75% requirement)")
    if cleaned["internal_examination_marks"] < 60.0:
        weak_areas.append(f"Sub-optimal Internal Marks ({cleaned['internal_examination_marks']}%)")
    if cleaned["assignment_completion_pct"] < 70.0:
        weak_areas.append(f"Lagging Assignment Completion ({cleaned['assignment_completion_pct']}%)")
    if cleaned["practical_examination_marks"] < 60.0:
        weak_areas.append(f"Practical Lab Score ({cleaned['practical_examination_marks']}%)")
    if cleaned["study_hours_per_day"] < 2.0:
        weak_areas.append(f"Low Daily Study Time ({cleaned['study_hours_per_day']} hrs/day)")
    if not weak_areas:
        weak_areas.append("Balanced performance across academic indicators")

    # 6. Personalized recommendations
    recommendations = []
    if cleaned["attendance_percentage"] < 75.0:
        recommendations.append("Prioritize attending all remaining lecture hours to eliminate attendance shortage.")
    if cleaned["internal_examination_marks"] < 60.0:
        recommendations.append("Review core textbook problem sets and attend faculty office hours for difficult concepts.")
    if cleaned["assignment_completion_pct"] < 75.0:
        recommendations.append("Complete and submit upcoming assignments before deadlines to recover coursework marks.")
    if cleaned["practical_examination_marks"] < 65.0:
        recommendations.append("Practice lab exercises regularly and review practical viva fundamentals before evaluations.")
    if cleaned["study_hours_per_day"] < 3.0:
        recommendations.append("Dedicate at least 1.5 to 2 additional focused study hours daily in quiet study intervals.")
    if pred_risk == "High":
        recommendations.append("Schedule an urgent 1-on-1 mentorship session with your class faculty advisor.")
    elif pred_risk == "Medium":
        recommendations.append("Participate in peer study circles and clear conceptual doubts early.")
    else:
        recommendations.append("Maintain your consistent study routine and explore advanced technical electives.")

    meta = _METADATA or {}
    return {
        "success": True,
        "predicted_percentage": pred_score,
        "prediction_interval_low": interval_low,
        "prediction_interval_high": interval_high,
        "ensemble_spread": round(tree_std, 2),
        "performance_category": pred_cat,
        "risk_level": pred_risk,
        "risk_probabilities": risk_probs,
        "influencing_factors": influencing_factors,
        "weak_areas": "; ".join(weak_areas),
        "recommendations": " | ".join(recommendations),
        "recommendations_list": recommendations,
        "input_features": cleaned,
        "model_version": meta.get("version", "v2.0-scikit-ensemble"),
        "demo_mode": bool(meta.get("demo_mode", True)),
        "dataset_notice": meta.get(
            "dataset_notice",
            "Estimates are educational forecasts based on a development demo dataset and are not guaranteed exam results."
        )
    }


def simulate_future_score(baseline: dict, hypothetical: dict) -> dict:
    """
    Future Score Simulator:
    Computes baseline ML prediction vs. hypothetical scenario and returns difference metrics.
    """
    base_res = predict_student_performance(baseline)
    hypo_features = base_res["input_features"].copy()
    hypo_features.update(hypothetical)
    hypo_res = predict_student_performance(hypo_features)

    delta = round(hypo_res["predicted_percentage"] - base_res["predicted_percentage"], 2)

    return {
        "success": True,
        "is_hypothetical": True,
        "baseline": base_res,
        "hypothetical": hypo_res,
        "score_difference": delta,
        "improved": delta > 0,
        "notice": "Hypothetical simulation only — these estimates are generated for educational planning and are separate from your saved ML prediction. Not guaranteed examination results."
    }


def get_model_metadata() -> dict:
    load_models()
    return _METADATA or {}
