"""
Prediction API Endpoints
Includes strict input validation and safe error responses.
"""

from flask import Blueprint, request, jsonify
from ml.predict import predict_student_performance, simulate_future_score, get_model_metadata

prediction_bp = Blueprint("prediction", __name__, url_prefix="/api/prediction")


@prediction_bp.route("/predict", methods=["POST"])
def run_predict():
    data = request.get_json(silent=True) or {}
    if not isinstance(data, dict):
        return jsonify({"success": False, "error": "Request body must be a JSON object."}), 400
    try:
        res = predict_student_performance(data)
        return jsonify(res)
    except ValueError as e:
        return jsonify({"success": False, "error": str(e)}), 400
    except Exception:
        return jsonify({"success": False, "error": "Prediction engine encountered an internal error."}), 500


@prediction_bp.route("/simulate", methods=["POST"])
def run_simulate():
    data = request.get_json(silent=True) or {}
    baseline = data.get("baseline", {})
    hypothetical = data.get("hypothetical", {})
    if not isinstance(baseline, dict) or not isinstance(hypothetical, dict):
        return jsonify({"success": False, "error": "Both baseline and hypothetical must be JSON objects."}), 400
    try:
        res = simulate_future_score(baseline, hypothetical)
        return jsonify(res)
    except ValueError as e:
        return jsonify({"success": False, "error": str(e)}), 400
    except Exception:
        return jsonify({"success": False, "error": "Simulation engine encountered an internal error."}), 500


@prediction_bp.route("/model-info", methods=["GET"])
def model_info():
    return jsonify(get_model_metadata())
