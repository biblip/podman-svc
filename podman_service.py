import os
import json
from typing import List, Dict, Callable, Optional
from datetime import timedelta
from command_executor import CommandExecutor


class MachineStatus:
    RUNNING = "RUNNING"
    STOPPED = "STOPPED"
    UNKNOWN = "UNKNOWN"


class ImageInfo:
    def __init__(self, repository, tag, image_id, size, created_at, containers, dangling):
        self.Repository = repository
        self.Tag = tag
        self.Id = image_id
        self.Size = size
        self.created_at = created_at
        self.containers = containers
        self.dangling = dangling


class PodmanService:
    def __init__(self, podman_path: str = "podman"):
        self.podman_path = podman_path
        self.executor = CommandExecutor()

    def list_container_directories(self, base_path: str) -> List[str]:
        if not os.path.isdir(base_path):
            return []
        return [
            name for name in os.listdir(base_path)
            if os.path.isdir(os.path.join(base_path, name)) and os.path.isfile(os.path.join(base_path, name, "Dockerfile"))
        ]

    def update_podman_executable_path(self, new_path: str):
        if new_path and new_path.strip():
            self.podman_path = new_path

    async def get_podman_machine_status(self, stdout_cb: Callable, stderr_cb: Callable, status_cb: Callable,
                                        timeout: Optional[timedelta]):
        cmd = [self.podman_path, "machine", "info", "--format", "json"]
        result = await self.executor.execute_command(cmd, stdout_cb, stderr_cb, status_cb, timeout.total_seconds())
        if result.exit_code != 0:
            return MachineStatus.UNKNOWN
        try:
            info = json.loads(result.stdout)
            for section in info.values():
                if isinstance(section, dict):
                    if "Running" in section:
                        return MachineStatus.RUNNING if section["Running"] else MachineStatus.STOPPED
                    if "MachineState" in section:
                        state = section["MachineState"].lower()
                        if state == "running":
                            return MachineStatus.RUNNING
                        elif state == "stopped":
                            return MachineStatus.STOPPED
        except Exception:
            pass
        return MachineStatus.UNKNOWN

    async def manage_podman_machine(self, machine_command: str, stdout_cb: Callable, stderr_cb: Callable,
                                    status_cb: Callable, timeout: Optional[timedelta]):
        cmd = [self.podman_path, "machine", machine_command.lower()]
        result = await self.executor.execute_command(cmd, stdout_cb, stderr_cb, status_cb, timeout.total_seconds())
        return result.stdout if result.exit_code == 0 else f"Failed: {result.stderr}"

    async def build_image(self, image_name: str, dockerfile_path: str, stdout_cb: Callable, stderr_cb: Callable,
                          status_cb: Callable, timeout: Optional[timedelta]):
        cmd = [self.podman_path, "build", "-t", image_name, dockerfile_path]
        result = await self.executor.execute_command(cmd, stdout_cb, stderr_cb, status_cb, timeout.total_seconds())
        return result.stdout if result.exit_code == 0 else f"Failed to build image '{image_name}'"

    async def pull_image(self, image_name: str, stdout_cb: Callable, stderr_cb: Callable, status_cb: Callable,
                         timeout: Optional[timedelta]):
        cmd = [self.podman_path, "pull", image_name]
        result = await self.executor.execute_command(cmd, stdout_cb, stderr_cb, status_cb, timeout.total_seconds())
        return result.exit_code == 0

    async def run_container(self, image_name: str, container_name: Optional[str], ports: List[str], env: Dict[str, str],
                            extra_args: List[str], volumes: List[str], networks: List[str], stdout_cb, stderr_cb,
                            status_cb, timeout: Optional[timedelta]):
        cmd = [self.podman_path, "run", "-d"]
        if container_name:
            cmd += ["--name", container_name]
        for p in ports or []:
            cmd += ["-p", p]
        for k, v in (env or {}).items():
            cmd += ["-e", f"{k}={v}"]
        for vol in volumes or []:
            cmd += ["-v", vol]
        for net in networks or []:
            cmd += ["--network", net]
        if extra_args:
            cmd += extra_args
        cmd.append(image_name)
        result = await self.executor.execute_command(cmd, stdout_cb, stderr_cb, status_cb, timeout.total_seconds())
        return result.stdout if result.exit_code == 0 else f"Failed to run container"

    async def container_exists(self, container_name: str, stdout_cb: Callable, stderr_cb: Callable,
                               status_cb: Callable, timeout: Optional[timedelta]):
        cmd = [self.podman_path, "container", "exists", container_name]
        result = await self.executor.execute_command(cmd, stdout_cb, stderr_cb, status_cb, timeout.total_seconds())
        return result.exit_code == 0

    async def image_exists(self, image_name: str, stdout_cb: Callable, stderr_cb: Callable, status_cb: Callable,
                           timeout: Optional[timedelta]):
        cmd = [self.podman_path, "images", "-q", image_name]
        result = await self.executor.execute_command(cmd, stdout_cb, stderr_cb, status_cb, timeout.total_seconds())
        return result.exit_code == 0 and bool(result.stdout.strip())

    async def stop_container(self, container_name: str, stdout_cb: Callable, stderr_cb: Callable, status_cb: Callable,
                             timeout: Optional[timedelta]):
        cmd = [self.podman_path, "stop", container_name]
        result = await self.executor.execute_command(cmd, stdout_cb, stderr_cb, status_cb, timeout.total_seconds())
        return result.exit_code == 0

    async def start_container(self, container_name: str, stdout_cb: Callable, stderr_cb: Callable, status_cb: Callable,
                              timeout: Optional[timedelta]):
        cmd = [self.podman_path, "start", container_name]
        result = await self.executor.execute_command(cmd, stdout_cb, stderr_cb, status_cb, timeout.total_seconds())
        return result.exit_code == 0

    async def remove_container(self, container_name: str, stdout_cb: Callable, stderr_cb: Callable, status_cb: Callable,
                               timeout: Optional[timedelta]):
        cmd = [self.podman_path, "rm", "-f", container_name]
        result = await self.executor.execute_command(cmd, stdout_cb, stderr_cb, status_cb, timeout.total_seconds())
        return result.exit_code == 0

    async def list_running_containers(self, stdout_cb: Callable, stderr_cb: Callable, status_cb: Callable,
                                      timeout: Optional[timedelta]):
        cmd = [self.podman_path, "ps", "--format", "{{.ID}},{{.Image}},{{.Names}},{{.Status}},{{.Ports}}"]
        result = await self.executor.execute_command(cmd, stdout_cb, stderr_cb, status_cb, timeout.total_seconds())
        if result.exit_code != 0:
            return []
        containers = []
        for line in result.stdout.splitlines():
            parts = line.split(",", 4)
            if len(parts) == 5:
                containers.append({
                    "id": parts[0],
                    "image": parts[1],
                    "name": parts[2],
                    "status": parts[3],
                    "ports": parts[4],
                })
        return containers

    async def list_all_containers(self, stdout_cb: Callable, stderr_cb: Callable, status_cb: Callable,
                                  timeout: Optional[timedelta]):
        cmd = [self.podman_path, "ps", "-a", "--format", "{{.ID}},{{.Image}},{{.Names}},{{.Status}}"]
        result = await self.executor.execute_command(cmd, stdout_cb, stderr_cb, status_cb, timeout.total_seconds())
        if result.exit_code != 0:
            return []
        containers = []
        for line in result.stdout.splitlines():
            parts = line.split(",", 3)
            if len(parts) == 4:
                containers.append({
                    "id": parts[0],
                    "image": parts[1],
                    "name": parts[2],
                    "status": parts[3],
                })
        return containers

    async def list_all_containers_full(self, stdout_cb: Callable, stderr_cb: Callable, status_cb: Callable,
                                       timeout: Optional[timedelta]):
        cmd = [self.podman_path, "ps", "-a", "--format", "json"]

        result = await self.executor.execute_command(cmd, stdout_cb, stderr_cb, status_cb, timeout.total_seconds())

        if result.exit_code != 0:
            return []

        try:
            return json.loads(result.stdout)
        except json.JSONDecodeError as e:
            stderr_cb(f"Failed to parse JSON: {str(e)}")
            return []

    async def list_images(self, stdout_cb: Callable, stderr_cb: Callable, status_cb: Callable,
                          timeout: Optional[timedelta]):
        cmd = [self.podman_path, "images", "--format", "json"]
        result = await self.executor.execute_command(cmd, stdout_cb, stderr_cb, status_cb, timeout.total_seconds())

        if result.exit_code != 0:
            return []

        try:
            image_list = json.loads(result.stdout)
            formatted = []

            for img in image_list:
                full_name = img.get("Names", []) or img.get("History", [])
                name = full_name[0] if full_name else "<none>:<none>"

                if ":" in name:
                    repo, tag = name.rsplit(":", 1)
                else:
                    repo, tag = name, "<none>"

                formatted.append(ImageInfo(
                    repository=repo,
                    tag=tag,
                    image_id=img.get("Id", "")[:12],
                    size=self.format_size(img.get("Size", 0)),
                    created_at=img.get("CreatedAt", ""),
                    containers=img.get("Containers", 0),
                    dangling=("none" in repo.lower()) or (not img.get("RepoTags") and not img.get("Names"))
                ))

            return formatted

        except Exception as e:
            stderr_cb(f"Failed to parse image list: {str(e)}")
            return []

    async def remove_image(self, image_name: str, stdout_cb: Callable, stderr_cb: Callable, status_cb: Callable,
                           timeout: Optional[timedelta]):
        cmd = [self.podman_path, "rmi", "-f", image_name]
        result = await self.executor.execute_command(cmd, stdout_cb, stderr_cb, status_cb, timeout.total_seconds())
        return result.exit_code == 0

    async def create_volume(self, volume_name: str, stdout_cb: Callable, stderr_cb: Callable, status_cb: Callable,
                            timeout: Optional[timedelta]):
        cmd = [self.podman_path, "volume", "create", volume_name]
        result = await self.executor.execute_command(cmd, stdout_cb, stderr_cb, status_cb, timeout.total_seconds())
        return result.exit_code == 0

    async def remove_volume(self, volume_name: str, stdout_cb: Callable, stderr_cb: Callable, status_cb: Callable,
                            timeout: Optional[timedelta]):
        cmd = [self.podman_path, "volume", "rm", volume_name]
        result = await self.executor.execute_command(cmd, stdout_cb, stderr_cb, status_cb, timeout.total_seconds())
        return result.exit_code == 0

    async def list_volumes(self, stdout_cb: Callable, stderr_cb: Callable, status_cb: Callable,
                           timeout: Optional[timedelta]):
        cmd = [self.podman_path, "volume", "ls", "--format", "json"]
        result = await self.executor.execute_command(cmd, stdout_cb, stderr_cb, status_cb, timeout.total_seconds())
        return result.stdout if result.exit_code == 0 else "[]"

    async def remove_dangling_images(self, stdout_cb: Callable, stderr_cb: Callable, status_cb: Callable,
                                     timeout: Optional[timedelta]):
        cmd = [self.podman_path, "image", "prune", "-f"]
        result = await self.executor.execute_command(cmd, stdout_cb, stderr_cb, status_cb, timeout.total_seconds())
        return result.exit_code == 0

    def format_size(self, bytes: int) -> str:
        if bytes >= 1_000_000_000:
            return f"{bytes / 1_000_000_000:.1f} GB"
        if bytes >= 1_000_000:
            return f"{bytes / 1_000_000:.1f} MB"
        if bytes >= 1_000:
            return f"{bytes / 1_000:.1f} KB"
        return f"{bytes} B"
