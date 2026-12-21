"""Routes for managing per-plant solar data sources."""
from flask import Blueprint, g, jsonify, request
from app.auth import get_owned_plant, require_firebase_auth
from app.models import Plant
from app.services.source_service import (
    register_source,
    list_sources,
    activate_live_source,
    deactivate_live_source,
    SourceServiceError,
)

sources_bp = Blueprint('sources', __name__)


@sources_bp.route('/sources', methods=['GET'])
@require_firebase_auth
def get_sources():
    uid = g.firebase_user['uid']
    plant_id = request.args.get('plant_id')
    if plant_id:
        if not get_owned_plant(plant_id, uid):
            return jsonify({'status': 'error', 'message': 'Plant not found'}), 404
        sources = list_sources(plant_id=plant_id)
    else:
        owned_ids = [p.id for p in Plant.query.filter_by(owner_uid=uid).all()]
        sources = [s for s in list_sources() if s.plant_id in owned_ids]
    return jsonify({
        'status': 'success',
        'total': len(sources),
        'sources': [s.to_dict() for s in sources],
    }), 200


@sources_bp.route('/sources', methods=['POST'])
@require_firebase_auth
def create_source():
    uid = g.firebase_user['uid']
    data = request.get_json() or {}
    for field in ('plant_id', 'source_type', 'source_name'):
        if not data.get(field):
            return jsonify({'status': 'error', 'message': f"Missing required field '{field}'"}), 400

    if not get_owned_plant(data['plant_id'], uid):
        return jsonify({'status': 'error', 'message': 'Plant not found'}), 404

    try:
        source = register_source(
            plant_id=data['plant_id'],
            source_type=data['source_type'],
            source_name=data['source_name'],
            config_json=data.get('config_json'),
            activate=bool(data.get('activate', False)),
        )
        return jsonify({'status': 'success', 'source': source.to_dict()}), 201
    except SourceServiceError as exc:
        return jsonify({'status': 'error', 'message': exc.message}), exc.status_code


@sources_bp.route('/sources/<int:source_id>/activate', methods=['POST'])
@require_firebase_auth
def activate_source(source_id):
    uid = g.firebase_user['uid']
    data = request.get_json() or {}
    plant_id = data.get('plant_id')
    if not plant_id:
        return jsonify({'status': 'error', 'message': "Missing required field 'plant_id'"}), 400
    if not get_owned_plant(plant_id, uid):
        return jsonify({'status': 'error', 'message': 'Plant not found'}), 404
    try:
        source = activate_live_source(plant_id, source_id)
        return jsonify({'status': 'success', 'source': source.to_dict()}), 200
    except SourceServiceError as exc:
        return jsonify({'status': 'error', 'message': exc.message}), exc.status_code


@sources_bp.route('/sources/<int:source_id>/deactivate', methods=['POST'])
@require_firebase_auth
def deactivate_source(source_id):
    uid = g.firebase_user['uid']
    data = request.get_json() or {}
    plant_id = data.get('plant_id')
    if not plant_id:
        return jsonify({'status': 'error', 'message': "Missing required field 'plant_id'"}), 400
    if not get_owned_plant(plant_id, uid):
        return jsonify({'status': 'error', 'message': 'Plant not found'}), 404
    try:
        source = deactivate_live_source(plant_id, source_id)
        return jsonify({'status': 'success', 'source': source.to_dict()}), 200
    except SourceServiceError as exc:
        return jsonify({'status': 'error', 'message': exc.message}), exc.status_code
