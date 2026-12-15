"""Routes for managing per-plant solar data sources."""
from flask import Blueprint, jsonify, request
from app.services.source_service import (
    register_source,
    list_sources,
    activate_live_source,
    deactivate_live_source,
    SourceServiceError,
)

sources_bp = Blueprint('sources', __name__)


@sources_bp.route('/sources', methods=['GET'])
def get_sources():
    plant_id = request.args.get('plant_id')
    sources = list_sources(plant_id=plant_id)
    return jsonify({
        'status': 'success',
        'total': len(sources),
        'sources': [s.to_dict() for s in sources],
    }), 200


@sources_bp.route('/sources', methods=['POST'])
def create_source():
    data = request.get_json() or {}
    for field in ('plant_id', 'source_type', 'source_name'):
        if not data.get(field):
            return jsonify({'status': 'error', 'message': f"Missing required field '{field}'"}), 400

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
def activate_source(source_id):
    data = request.get_json() or {}
    plant_id = data.get('plant_id')
    if not plant_id:
        return jsonify({'status': 'error', 'message': "Missing required field 'plant_id'"}), 400
    try:
        source = activate_live_source(plant_id, source_id)
        return jsonify({'status': 'success', 'source': source.to_dict()}), 200
    except SourceServiceError as exc:
        return jsonify({'status': 'error', 'message': exc.message}), exc.status_code


@sources_bp.route('/sources/<int:source_id>/deactivate', methods=['POST'])
def deactivate_source(source_id):
    data = request.get_json() or {}
    plant_id = data.get('plant_id')
    if not plant_id:
        return jsonify({'status': 'error', 'message': "Missing required field 'plant_id'"}), 400
    try:
        source = deactivate_live_source(plant_id, source_id)
        return jsonify({'status': 'success', 'source': source.to_dict()}), 200
    except SourceServiceError as exc:
        return jsonify({'status': 'error', 'message': exc.message}), exc.status_code
