# monkeypatch.py
import os
os.environ["EVENTLET_HUB"] = "selects"

import eventlet
eventlet.monkey_patch()

import threading

from flask import Flask, Blueprint, request, jsonify, current_app
from flask_socketio import SocketIO, emit, join_room

from definition_manager import DefinitionManager
from container_runtime import get_container_runtime, MachineStatus, ImageInfo

from datetime import timedelta
from flask_cors import CORS
import asyncio
import json

from log_stream import LogStreamManager, StreamLogger

app = Flask(__name__)
CORS(app, origins=["http://localhost:2112", "http://127.0.0.1:2112", "http://local.shellaia.com:2112", "https://localhost:2112", "https://127.0.0.1:2112", "https://local.shellaia.com:2112"])
app.config["SECRET_KEY"] = "secret!"
socketio = SocketIO(app, cors_allowed_origins="*", async_mode="threading")
stream_manager = LogStreamManager(socketio)
podman_bp = Blueprint("podman", __name__)
service = get_container_runtime("docker", "docker")

# base_path before: "C:\\Users\\personal\\IdeaProjects\\emergent\\definitions"

_definition_manager = None

def get_definition_manager():
    global _definition_manager
    if _definition_manager is None:
        base_path = f"{current_app.config['APP_DATA_DIR']}\\containers"
        _definition_manager = DefinitionManager(base_path)
    return _definition_manager

def get_timeout():
    seconds = float(request.args.get("timeout", "300"))
    return timedelta(seconds=seconds)


def get_callbacks():
    return (
        lambda line: print(f"STDOUT: {line}"),
        lambda line: print(f"STDERR: {line}"),
        lambda status: print(f"STATUS: {status}")
    )

@socketio.on("connect")
def handle_connect():
    print("Client connected")


@socketio.on("subscribe")
def handle_subscribe(data):
    stream_id = data.get("streamId")
    if stream_id:
        join_room(stream_id)
        emit("info", f"Subscribed to {stream_id}")


@socketio.on("disconnect")
def handle_disconnect():
    print("Client disconnected")


@podman_bp.route("/containers", methods=["GET"])
def list_container_directories():
    """
    List directories that contain Dockerfiles.
    ---
    parameters:
      - name: basePath
        in: query
        type: string
        required: true
    responses:
      200:
        description: List of directory names
    """
    #base_path = request.args.get("basePath", "")
    #base_path = f"{current_app.config['APP_DATA_DIR']}\\containers"
    return jsonify(get_definition_manager().list_available_definitions())


@podman_bp.route("/podman/path", methods=["POST"])
def update_podman_path():
    """
    Update the podman executable path.
    ---
    parameters:
      - name: body
        in: body
        required: true
        schema:
          type: object
          properties:
            path:
              type: string
    responses:
      200:
        description: Updated
    """
    path = request.json.get("path")
    service.update_podman_executable_path(path)
    return jsonify({"updated": True})


@podman_bp.route("/podman/machine/status", methods=["GET"])
def get_machine_status():
    """
    Get the current status of the Podman machine.
    ---
    parameters:
      - name: timeout
        in: query
        type: number
        required: false
    responses:
      200:
        description: Status
    """
    out, err, sts = get_callbacks()
    status = asyncio.run(service.get_podman_machine_status(out, err, sts, get_timeout()))
    return jsonify({"status": status})


@podman_bp.route("/podman/machine/manage", methods=["POST"])
def manage_machine():
    """
    Start or stop the Podman machine.
    ---
    parameters:
      - name: body
        in: body
        required: true
        schema:
          type: object
          properties:
            command:
              type: string
              enum: [start, stop]
    responses:
      200:
        description: Command result
    """
    command = request.json.get("command")  # start or stop
    out, err, sts = get_callbacks()
    result = asyncio.run(service.manage_podman_machine(command, out, err, sts, get_timeout()))
    return jsonify({"result": result})


@podman_bp.route("/image/build", methods=["POST"])
def build_image():
    """
    Build a Podman image from Dockerfile.
    ---
    parameters:
      - name: body
        in: body
        required: true
        schema:
          type: object
          properties:
            imageName:
              type: string
            dockerfilePath:
              type: string
    responses:
      200:
        description: Build result
    """
    timeout_sec = get_timeout()
    data = request.json
    image_name = data["imageName"]
    image_dir = f"{current_app.config['APP_DATA_DIR']}\\containers\\{data['imageDir']}"

    stream_id = f"build-image:{image_name}"
    logger = StreamLogger(stream_id, stream_manager)

    def run_build():
        asyncio.run(service.build_image(
            image_name, image_dir, logger.stdout, logger.stderr, logger.status, timeout_sec
        ))

    threading.Thread(target=run_build).start()

    return jsonify({ "result": "started", "streamId": stream_id })


@podman_bp.route("/image/pull", methods=["POST"])
def pull_image():
    """
    A simple ping **********************************************.
    ---
    responses:
      200:
        description: Pong!
    """
    name = request.json["imageName"]
    out, err, sts = get_callbacks()
    result = asyncio.run(service.pull_image(name, out, err, sts, get_timeout()))
    return jsonify({"success": result})


@podman_bp.route("/image/exists", methods=["GET"])
def image_exists():
    """
    A simple ping **********************************************.
    ---
    responses:
      200:
        description: Pong!
    """
    name = request.args.get("imageName")
    out, err, sts = get_callbacks()
    result = asyncio.run(service.image_exists(name, out, err, sts, get_timeout()))
    return jsonify({"exists": result})


@podman_bp.route("/container/run", methods=["POST"])
def run_container():
    """
    Run a container with advanced options.
    ---
    parameters:
      - name: body
        in: body
        required: true
        schema:
          type: object
          properties:
            imageName:
              type: string
            containerName:
              type: string
            ports:
              type: array
              items:
                type: string
            env:
              type: object
            extraArgs:
              type: array
              items:
                type: string
            volumes:
              type: array
              items:
                type: string
            networks:
              type: array
              items:
                type: string
    responses:
      200:
        description: Container run output
    """
    data = request.json
    out, err, sts = get_callbacks()

    cfg = get_definition_manager().load_config_for(data["imageName"])

    result = asyncio.run(service.run_container(
        data["imageName"],
        data.get("containerName"),
        data.get("ports", cfg.ports),
        data.get("env", cfg.env),
        data.get("extraArgs", cfg.extraArgs),
        data.get("volumes", cfg.volumes),
        data.get("networks", cfg.networks),
        out, err, sts, get_timeout()
    ))
    return jsonify({"result": result})


@podman_bp.route("/container/exists", methods=["GET"])
def container_exists():
    """
    A simple ping **********************************************.
    ---
    responses:
      200:
        description: Pong!
    """
    name = request.args.get("containerName")
    out, err, sts = get_callbacks()
    result = asyncio.run(service.container_exists(name, out, err, sts, get_timeout()))
    return jsonify({"exists": result})


@podman_bp.route("/container/stop", methods=["POST"])
def stop_container():
    """
    A simple ping **********************************************.
    ---
    responses:
      200:
        description: Pong!
    """
    name = request.args.get("containerName")
    out, err, sts = get_callbacks()
    result = asyncio.run(service.stop_container(name, out, err, sts, get_timeout()))
    return jsonify({"success": result})


@podman_bp.route("/container/start", methods=["POST"])
def start_container():
    """
    A simple ping **********************************************.
    ---
    responses:
      200:
        description: Pong!
    """
    name = request.args.get("containerName")
    out, err, sts = get_callbacks()
    result = asyncio.run(service.start_container(name, out, err, sts, get_timeout()))
    return jsonify({"success": result})


@podman_bp.route("/container/remove", methods=["DELETE"])
def remove_container():
    """
    A simple ping **********************************************.
    ---
    responses:
      200:
        description: Pong!
    """
    name = request.args.get("containerName")
    out, err, sts = get_callbacks()
    result = asyncio.run(service.remove_container(name, out, err, sts, get_timeout()))
    return jsonify({"success": result})


@podman_bp.route("/containers/running", methods=["GET"])
def list_running():
    """
    List currently running containers.
    ---
    responses:
      200:
        description: List of containers
    """
    out, err, sts = get_callbacks()
    result = asyncio.run(service.list_running_containers(out, err, sts, get_timeout()))
    return jsonify(result)


@podman_bp.route("/containers/all", methods=["GET"])
def list_all():
    """
    A simple ping **********************************************.
    ---
    responses:
      200:
        description: Pong!
    """
    out, err, sts = get_callbacks()
    result = asyncio.run(service.list_all_containers_full(out, err, sts, get_timeout()))
    return jsonify(result)


@podman_bp.route("/images", methods=["GET"])
def list_images():
    """
    List local Podman images.
    ---
    responses:
      200:
        description: List of images
    """
    out, err, sts = get_callbacks()
    images = asyncio.run(service.list_images(out, err, sts, get_timeout()))
    return jsonify([vars(img) for img in images])


@podman_bp.route("/image/remove", methods=["DELETE"])
def remove_image():
    """
    Remove a local image by name.
    ---
    parameters:
      - name: imageName
        in: query
        type: string
        required: true
    responses:
      200:
        description: Success flag
    """
    name = request.args.get("imageName")
    out, err, sts = get_callbacks()
    result = asyncio.run(service.remove_image(name, out, err, sts, get_timeout()))
    return jsonify({"success": result})


@podman_bp.route("/volume/create", methods=["POST"])
def create_volume():
    """
    Create a new volume.
    ---
    parameters:
      - name: body
        in: body
        required: true
        schema:
          type: object
          properties:
            volumeName:
              type: string
    responses:
      200:
        description: Success flag
    """
    name = request.json["volumeName"]
    out, err, sts = get_callbacks()
    result = asyncio.run(service.create_volume(name, out, err, sts, get_timeout()))
    return jsonify({"success": result})


@podman_bp.route("/volume/remove", methods=["DELETE"])
def remove_volume():
    """
    Remove a volume.
    ---
    parameters:
      - name: volumeName
        in: query
        type: string
        required: true
    responses:
      200:
        description: Success flag
    """
    name = request.args.get("volumeName")
    out, err, sts = get_callbacks()
    result = asyncio.run(service.remove_volume(name, out, err, sts, get_timeout()))
    return jsonify({"success": result})


@podman_bp.route("/volumes", methods=["GET"])
def list_volumes():
    """
    List all Podman volumes.
    ---
    responses:
      200:
        description: JSON array of volumes
    """
    out, err, sts = get_callbacks()
    result = asyncio.run(service.list_volumes(out, err, sts, get_timeout()))
    return jsonify(json.loads(result))


@podman_bp.route("/images/prune", methods=["DELETE"])
def prune_images():
    """
    Remove all dangling images.
    ---
    responses:
     200:
       description: Success flag
    """
    out, err, sts = get_callbacks()
    result = asyncio.run(service.remove_dangling_images(out, err, sts, get_timeout()))
    return jsonify({"success": result})

if __name__ == "__main__":
    app.run(debug=True)

