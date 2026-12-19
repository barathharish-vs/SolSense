"""Routes for MySQL-backed Analytics & Reports (Phase G)."""
from flask import Blueprint, Response, jsonify, request
from app.services.analytics_service import (
    AnalyticsServiceError,
    generate_analytics_csv,
    get_analytics_report,
)

analytics_bp = Blueprint("analytics", __name__)


@analytics_bp.route("/analytics", methods=["GET"])
def analytics():
    """
    GET /api/analytics
    Query params: plant_id, period (daily|weekly|monthly|yearly|custom), start_date, end_date
    """
    try:
        report = get_analytics_report(
            plant_id=request.args.get("plant_id"),
            period=request.args.get("period", "daily"),
            start_date=request.args.get("start_date"),
            end_date=request.args.get("end_date"),
        )
        return jsonify(report), 200
    except AnalyticsServiceError as exc:
        return jsonify({"status": "error", "message": exc.message}), exc.status_code


@analytics_bp.route("/analytics/export/csv", methods=["GET"])
def export_analytics_csv():
    """GET /api/analytics/export/csv - Export actual MySQL analytics report as CSV."""
    try:
        report = get_analytics_report(
            plant_id=request.args.get("plant_id"),
            period=request.args.get("period", "daily"),
            start_date=request.args.get("start_date"),
            end_date=request.args.get("end_date"),
        )
        csv_text = generate_analytics_csv(report)
        plant_id = (report.get("plant") or {}).get("id", "all")
        filename = f"solsense_analytics_{plant_id}_{report['period']}.csv"
        return Response(
            csv_text,
            mimetype="text/csv",
            headers={"Content-Disposition": f'attachment; filename="{filename}"'},
        )
    except AnalyticsServiceError as exc:
        return jsonify({"status": "error", "message": exc.message}), exc.status_code
