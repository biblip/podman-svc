import zipfile

from flask import Blueprint, request, jsonify, send_file
from werkzeug.utils import secure_filename
from definition_config import DefinitionConfig
from definition_manager import DefinitionManager


image_def_bp = Blueprint('image_definition', __name__)
definition_service = DefinitionManager("/path/to/definitions")  # Adjust as needed

# Create a new definition
@image_def_bp.route("/definitions", methods=["POST"])
def create_definition():
    try:
        data = request.json
        name = data.get("name")
        config_data = data.get("config", {})
        env_data = data.get("env", {})

        if not name:
            return jsonify({"error": "Missing definition name"}), 400

        config = DefinitionConfig(
            ports=config_data.get("ports", []),
            env=config_data.get("env", {}),
            volumes=config_data.get("volumes", []),
            networks=config_data.get("networks", []),
            extraArgs=config_data.get("extraArgs", [])
        )

        success = definition_service.create_definition(name, config, env_data)

        if not success:
            return jsonify({"error": "Definition already exists or failed to create"}), 400

        return jsonify({"result": "created", "name": name}), 201

    except Exception as e:
        return jsonify({"error": str(e)}), 500

# List all definitions
@image_def_bp.route("/definitions", methods=["GET"])
def list_definitions():
    try:
        defs = definition_service.list_available_definitions()
        return jsonify(defs)
    except Exception as e:
        return jsonify({"error": str(e)}), 500

# Get a specific definition
@image_def_bp.route("/definitions/<name>", methods=["GET"])
def get_definition(name):
    try:
        config = definition_service.get_definition_config(name)
        if config is None:
            return jsonify({"error": "Definition not found"}), 404
        return jsonify(config.__dict__)
    except Exception as e:
        return jsonify({"error": str(e)}), 500

# Update a specific definition
@image_def_bp.route("/definitions/<name>", methods=["PUT"])
def update_definition(name):
    try:
        if name not in definition_service.list_available_definitions():
            return jsonify({"error": "Definition not found"}), 404

        data = request.json
        config_data = data.get("config", {})
        env_data = data.get("env", {})

        config = DefinitionConfig(
            ports=config_data.get("ports", []),
            env=config_data.get("env", {}),
            volumes=config_data.get("volumes", []),
            networks=config_data.get("networks", []),
            extraArgs=config_data.get("extraArgs", [])
        )

        success = definition_service.update_definition(name, config, env_data)
        if not success:
            return jsonify({"error": "Failed to update definition"}), 500

        return jsonify({"result": "updated", "name": name})

    except Exception as e:
        return jsonify({"error": str(e)}), 500

@image_def_bp.route("/definitions/<name>", methods=["DELETE"])
def delete_definition(name):
    try:
        if name not in definition_service.list_available_definitions():
            return jsonify({"error": "Definition not found"}), 404

        success = definition_service.delete_definition(name)
        if not success:
            return jsonify({"error": "Failed to delete definition"}), 500

        return jsonify({"result": "deleted", "name": name})
    except Exception as e:
        return jsonify({"error": str(e)}), 500

@image_def_bp.route("/definitions/<name>/download.zip", methods=["GET"])
def download_zip(name):
    try:
        zip_path = definition_service.create_zip(name)
        return send_file(zip_path, as_attachment=True)
    except Exception as e:
        return jsonify({"error": str(e)}), 500


@image_def_bp.route("/definitions/<name>/download.tar.gz", methods=["GET"])
def download_tar(name):
    try:
        tar_path = definition_service.create_tar_gz(name)
        return send_file(tar_path, as_attachment=True)
    except Exception as e:
        return jsonify({"error": str(e)}), 500


@image_def_bp.route("/definitions/upload", methods=["POST"])
def upload_definition():
    if 'file' not in request.files:
        return jsonify({"error": "No file part"}), 400

    file = request.files['file']
    filename = secure_filename(file.filename)

    if filename.endswith(".zip"):
        format = "zip"
    elif filename.endswith(".tar.gz"):
        format = "tar.gz"
    else:
        return jsonify({"error": "Unsupported format"}), 400

    tag = request.args.get("tag")

    try:
        extracted_name = definition_service.extract_archive(file, format, tag=tag)
        return jsonify({"result": "uploaded", "name": extracted_name})
    except Exception as e:
        return jsonify({"error": str(e)}), 500

@image_def_bp.route("/definitions/<name>/versions", methods=["GET"])
def list_definition_versions(name):
    versions = definition_service.list_archived_versions(name)
    return jsonify({ "definition": name, "versions": versions })

@image_def_bp.route("/definitions/<name>/restore", methods=["POST"])
def restore_definition_version(name):
    data = request.json
    archive_file = data.get("archive")

    if not archive_file:
        return jsonify({ "error": "Missing archive filename" }), 400

    success = definition_service.restore_version(name, archive_file)
    if not success:
        return jsonify({ "error": "Version not found" }), 404

    return jsonify({ "status": "restored", "definition": name, "archive": archive_file })

@image_def_bp.route("/api/definitions/<name>/preview", methods=["GET"])
def preview_archive(name):
    archive = request.args.get("archive")
    if not archive:
        return jsonify({ "error": "Missing archive name" }), 400

    archive_path = definition_service.base_path / "versions" / name / archive
    if not archive_path.exists():
        return jsonify({ "error": "Archive not found" }), 404

    try:
        with zipfile.ZipFile(archive_path, 'r') as zip_ref:
            files = zip_ref.namelist()
        return jsonify({
            "definition": name,
            "archive": archive,
            "contents": files
        })
    except zipfile.BadZipFile:
        return jsonify({ "error": "Corrupted zip archive" }), 500
