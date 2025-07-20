import signal
import subprocess
import sys

from platformdirs import user_data_dir, user_config_dir, user_cache_dir

from podman_controller import podman_bp, app as flask_app  # Import your Flask app instance

from image_definition_controler import image_def_bp


# Add controller prefix
flask_app.register_blueprint(podman_bp, url_prefix="/api")
flask_app.register_blueprint(image_def_bp, url_prefix="/api")

print(flask_app.url_map)

# Global shutdown flag
running = True

def ensure_podman_machine():
    try:
        result = subprocess.run(
            ["podman", "machine", "list"],
            check=True, capture_output=True, text=True
        )
        output = result.stdout.lower()
        print("-----------------")
        print(output)
        print("-----------------")
        if "running" in output:
            print("Podman machine is already running.")
            return
        elif "stopped" in output:
            print("Podman machine exists but is stopped. Starting...")
            subprocess.run(["podman", "machine", "start"], check=True)
            return
        elif "podman-machine-default" in output:
            print("Podman machine exists.")
            return

    except subprocess.CalledProcessError as e:
        print("Warning: Could not list machines:", e)

    print("No machine found or list failed, attempting init...")

    try:
        subprocess.run([
            "podman", "machine", "init", "--now",
            "--cpus", "2", "--memory", "2048", "--disk-size", "20"
        ], check=True)
        print("Podman machine initialized and started.")
    except subprocess.CalledProcessError as e:
        print("Error: Podman machine init failed.")
        print(f"Command: {e.cmd}")
        print(f"Exit Code: {e.returncode}")
        print(f"Output: {e.output}")

def stop_handler(sig, frame):
    global running
    print("Signal received. Shutting down podman machine...")
    subprocess.run(["podman", "machine", "stop"], check=False)
    running = False
    sys.exit(0)

signal.signal(signal.SIGTERM, stop_handler)
signal.signal(signal.SIGINT, stop_handler)

# === Boot Process ===
ensure_podman_machine()

# Optional: start again to ensure it's running
#subprocess.run(["podman", "machine", "start"], check=True)

# App directories (if needed)
app_name = "Emergent"
app_author = "Shellaia"  # Optional, used on Windows
flask_app.config.update({
    'APP_DATA_DIR': user_data_dir(app_name, app_author, roaming=True),
    'APP_CONFIG_DIR': user_config_dir(app_name, app_author),
    'APP_CACHE_DIR': user_cache_dir(app_name, app_author),
    'TRUST_PROXY_HEADERS': False,
})

# === Start Flask Server ===
if __name__ == "__main__":
    flask_app.run(host="127.0.0.1", port=5000, debug=False)