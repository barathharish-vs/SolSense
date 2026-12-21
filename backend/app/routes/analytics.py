"""Routes for MySQL-backed Analytics & Reports (Phase G) with user ownership."""
from flask import Blueprint, Response, g, jsonify, request
from app.auth import get_owned_plant, require_firebase_auth
from app.models import Plant
from app.services.analytics_service import (
    AnalyticsServiceError,
    generate_analytics_csv,
    get_analytics_report,
)

analytics_bp = Blueprint("analytics", __name__)


def _resolve_owned_plant_id(uid, plant_id):
    if plant_id:
        plant = get_owned_plant(plant_id, uid)
        return plant.id if plant else None
    plant = Plant.query.filter_by(owner_uid=uid).order_by(Plant.created_at.asc()).first()
    return plant.id if plant else None


@analytics_bp.route("/analytics", methods=["GET"])
@require_firebase_auth
def analytics():
    """GET /api/analytics - Scoped strictly to an owned plant."""
    uid = g.firebase_user["uid"]
    owned_plant_id = _resolve_owned_plant_id(uid, request.args.get("plant_id"))
    if not owned_plant_id:
        return jsonify({"status": "error", "message": "Plant not found"}), 404

    try:
        report = get_analytics_report(
            plant_id=owned_plant_id,
            period=request.args.get("period", "daily"),
            start_date=request.args.get("start_date"),
            end_date=request.args.get("end_date"),
        )
        return jsonify(report), 200
    except AnalyticsServiceError as exc:
        return jsonify({"status": "error", "message": exc.message}), exc.status_code


@analytics_bp.route("/analytics/export/csv", methods=["GET"])
@require_firebase_auth
def export_analytics_csv():
    """GET /api/analytics/export/csv - Export CSV strictly for an owned plant."""
    uid = g.firebase_user["uid"]
    owned_plant_id = _resolve_owned_plant_id(uid, request.args.get("plant_id"))
    if not owned_plant_id:
        return jsonify({"status": "error", "message": "Plant not found"}), 404

    try:
        report = get_analytics_report(
            plant_id=owned_plant_id,
            period=request.args.get("period", "daily"),
            start_date=request.args.get("start_date"),
            end_date=request.args.get("end_date"),
        )
        csv_text = generate_analytics_csv(report)
        filename = f"solsense_analytics_{owned_plant_id}_{report['period']}.csv"
        return Response(
            csv_text,
            mimetype="text/csv",
            headers={"Content-Disposition": f'attachment; filename="{filename}"'},
        )
    except AnalyticsServiceError as exc:
        return jsonify({"status": "error", "message": exc.message}), exc.status_code
