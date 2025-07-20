import os
import json
from abc import ABC, abstractmethod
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

# Marker interface for runtimes that support machine/VM commands
class SupportsMachine:
    pass


class ContainerRuntime(ABC):
    """
    Abstract base class for any OCI-compatible container runtime (Podman, Docker, etc.).
    All methods mirror async operations on the CLI and return Python native types.
    """

    @abstractmethod
    async def get_machine_status(
            self,
            stdout_cb: Callable[[str], None],
            stderr_cb: Callable[[str], None],
            status_cb: Callable[[str], None],
            timeout: Optional[timedelta]
    ) -> str:
        pass

    @abstractmethod
    async def manage_machine(
            self,
            command: str,
            stdout_cb: Callable[[str], None],
            stderr_cb: Callable[[str], None],
            status_cb: Callable[[str], None],
            timeout: Optional[timedelta]
    ) -> str:
        pass

    @abstractmethod
    async def build_image(
            self,
            image_name: str,
            dockerfile_path: str,
            stdout_cb: Callable[[str], None],
            stderr_cb: Callable[[str], None],
            status_cb: Callable[[str], None],
            timeout: Optional[timedelta]
    ) -> str:
        pass

    @abstractmethod
    async def pull_image(
            self,
            image_name: str,
            stdout_cb: Callable[[str], None],
            stderr_cb: Callable[[str], None],
            status_cb: Callable[[str], None],
            timeout: Optional[timedelta]
    ) -> bool:
        pass

    @abstractmethod
    async def image_exists(
            self,
            image_name: str,
            stdout_cb: Callable[[str], None],
            stderr_cb: Callable[[str], None],
            status_cb: Callable[[str], None],
            timeout: Optional[timedelta]
    ) -> bool:
        pass

    @abstractmethod
    async def remove_image(
            self,
            image_name: str,
            stdout_cb: Callable[[str], None],
            stderr_cb: Callable[[str], None],
            status_cb: Callable[[str], None],
            timeout: Optional[timedelta]
    ) -> bool:
        pass

    @abstractmethod
    async def run_container(
            self,
            image_name: str,
            container_name: Optional[str],
            ports: List[str],
            env: Dict[str, str],
            extra_args: List[str],
            volumes: List[str],
            networks: List[str],
            stdout_cb: Callable[[str], None],
            stderr_cb: Callable[[str], None],
            status_cb: Callable[[str], None],
            timeout: Optional[timedelta]
    ) -> str:
        pass

    @abstractmethod
    async def container_exists(
            self,
            container_name: str,
            stdout_cb: Callable[[str], None],
            stderr_cb: Callable[[str], None],
            status_cb: Callable[[str], None],
            timeout: Optional[timedelta]
    ) -> bool:
        pass

    @abstractmethod
    async def start_container(
            self,
            container_name: str,
            stdout_cb: Callable[[str], None],
            stderr_cb: Callable[[str], None],
            status_cb: Callable[[str], None],
            timeout: Optional[timedelta]
    ) -> bool:
        pass

    @abstractmethod
    async def stop_container(
            self,
            container_name: str,
            stdout_cb: Callable[[str], None],
            stderr_cb: Callable[[str], None],
            status_cb: Callable[[str], None],
            timeout: Optional[timedelta]
    ) -> bool:
        pass

    @abstractmethod
    async def remove_container(
            self,
            container_name: str,
            stdout_cb: Callable[[str], None],
            stderr_cb: Callable[[str], None],
            status_cb: Callable[[str], None],
            timeout: Optional[timedelta]
    ) -> bool:
        pass

    @abstractmethod
    async def list_running_containers(
            self,
            stdout_cb: Callable[[str], None],
            stderr_cb: Callable[[str], None],
            status_cb: Callable[[str], None],
            timeout: Optional[timedelta]
    ) -> List[Dict[str, str]]:
        pass

    @abstractmethod
    async def list_all_containers(
            self,
            stdout_cb: Callable[[str], None],
            stderr_cb: Callable[[str], None],
            status_cb: Callable[[str], None],
            timeout: Optional[timedelta]
    ) -> List[Dict[str, str]]:
        pass

    @abstractmethod
    async def list_all_containers_full(
            self,
            stdout_cb: Callable[[str], None],
            stderr_cb: Callable[[str], None],
            status_cb: Callable[[str], None],
            timeout: Optional[timedelta]
    ) -> List[Dict]:
        pass

    @abstractmethod
    async def list_images(
            self,
            stdout_cb: Callable[[str], None],
            stderr_cb: Callable[[str], None],
            status_cb: Callable[[str], None],
            timeout: Optional[timedelta]
    ) -> List[ImageInfo]:
        pass

    @abstractmethod
    async def create_volume(
            self,
            volume_name: str,
            stdout_cb: Callable[[str], None],
            stderr_cb: Callable[[str], None],
            status_cb: Callable[[str], None],
            timeout: Optional[timedelta]
    ) -> bool:
        pass

    @abstractmethod
    async def remove_volume(
            self,
            volume_name: str,
            stdout_cb: Callable[[str], None],
            stderr_cb: Callable[[str], None],
            status_cb: Callable[[str], None],
            timeout: Optional[timedelta]
    ) -> bool:
        pass

    @abstractmethod
    async def list_volumes(
            self,
            stdout_cb: Callable[[str], None],
            stderr_cb: Callable[[str], None],
            status_cb: Callable[[str], None],
            timeout: Optional[timedelta]
    ) -> str:
        pass

    @abstractmethod
    async def remove_dangling_images(
            self,
            stdout_cb: Callable[[str], None],
            stderr_cb: Callable[[str], None],
            status_cb: Callable[[str], None],
            timeout: Optional[timedelta]
    ) -> bool:
        pass


class BaseRuntime(ContainerRuntime):
    """
    Implements common methods for both Podman and Docker via CLI.
    """

    def __init__(self, bin_path: str):
        self.runtime_cmd = bin_path
        self.executor = CommandExecutor()

    async def build_image(self, image_name: str, dockerfile_path: str,
                          stdout_cb: Callable[[str], None], stderr_cb: Callable[[str], None],
                          status_cb: Callable[[str], None], timeout: Optional[timedelta]) -> str:
        cmd = [self.runtime_cmd, "build", "-t", image_name, dockerfile_path]
        result = await self.executor.execute_command(cmd, stdout_cb, stderr_cb, status_cb,
                                                     timeout and timeout.total_seconds())
        return result.stdout if result.exit_code == 0 else f"Error: {result.stderr}"

    async def pull_image(self, image_name: str,
                         stdout_cb: Callable[[str], None], stderr_cb: Callable[[str], None],
                         status_cb: Callable[[str], None], timeout: Optional[timedelta]) -> bool:
        cmd = [self.runtime_cmd, "pull", image_name]
        result = await self.executor.execute_command(cmd, stdout_cb, stderr_cb, status_cb,
                                                     timeout and timeout.total_seconds())
        return result.exit_code == 0

    async def image_exists(self, image_name: str,
                           stdout_cb: Callable[[str], None], stderr_cb: Callable[[str], None],
                           status_cb: Callable[[str], None], timeout: Optional[timedelta]) -> bool:
        cmd = [self.runtime_cmd, "images", "-q", image_name]
        result = await self.executor.execute_command(cmd, stdout_cb, stderr_cb, status_cb,
                                                     timeout and timeout.total_seconds())
        return result.exit_code == 0 and bool(result.stdout.strip())

    async def remove_image(self, image_name: str,
                           stdout_cb: Callable[[str], None], stderr_cb: Callable[[str], None],
                           status_cb: Callable[[str], None], timeout: Optional[timedelta]) -> bool:
        cmd = [self.runtime_cmd, "rmi", "-f", image_name]
        result = await self.executor.execute_command(cmd, stdout_cb, stderr_cb, status_cb,
                                                     timeout and timeout.total_seconds())
        return result.exit_code == 0

    async def run_container(self, image_name: str, container_name: Optional[str],
                            ports: List[str], env: Dict[str, str], extra_args: List[str],
                            volumes: List[str], networks: List[str],
                            stdout_cb: Callable[[str], None], stderr_cb: Callable[[str], None],
                            status_cb: Callable[[str], None], timeout: Optional[timedelta]) -> str:
        cmd = [self.runtime_cmd, "run", "-d"]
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
        result = await self.executor.execute_command(cmd, stdout_cb, stderr_cb, status_cb,
                                                     timeout and timeout.total_seconds())
        return result.stdout if result.exit_code == 0 else f"Error: {result.stderr}"

    async def container_exists(self, container_name: str,
                               stdout_cb: Callable[[str], None], stderr_cb: Callable[[str], None],
                               status_cb: Callable[[str], None], timeout: Optional[timedelta]) -> bool:
        cmd = [self.runtime_cmd, "container", "exists", container_name]
        result = await self.executor.execute_command(cmd, stdout_cb, stderr_cb, status_cb,
                                                     timeout and timeout.total_seconds())
        return result.exit_code == 0

    async def start_container(self, container_name: str,
                              stdout_cb: Callable[[str], None], stderr_cb: Callable[[str], None],
                              status_cb: Callable[[str], None], timeout: Optional[timedelta]) -> bool:
        cmd = [self.runtime_cmd, "start", container_name]
        result = await self.executor.execute_command(cmd, stdout_cb, stderr_cb, status_cb,
                                                     timeout and timeout.total_seconds())
        return result.exit_code == 0

    async def stop_container(self, container_name: str,
                             stdout_cb: Callable[[str], None], stderr_cb: Callable[[str], None],
                             status_cb: Callable[[str], None], timeout: Optional[timedelta]) -> bool:
        cmd = [self.runtime_cmd, "stop", container_name]
        result = await self.executor.execute_command(cmd, stdout_cb, stderr_cb, status_cb,
                                                     timeout and timeout.total_seconds())
        return result.exit_code == 0

    async def remove_container(self, container_name: str,
                               stdout_cb: Callable[[str], None], stderr_cb: Callable[[str], None],
                               status_cb: Callable[[str], None], timeout: Optional[timedelta]) -> bool:
        cmd = [self.runtime_cmd, "rm", "-f", container_name]
        result = await self.executor.execute_command(cmd, stdout_cb, stderr_cb, status_cb,
                                                     timeout and timeout.total_seconds())
        return result.exit_code == 0

    async def list_running_containers(self,
                                      stdout_cb: Callable[[str], None], stderr_cb: Callable[[str], None],
                                      status_cb: Callable[[str], None], timeout: Optional[timedelta]) -> List[
        Dict[str, str]]:
        cmd = [self.runtime_cmd, "ps", "--format", "{{.ID}},{{.Image}},{{.Names}},{{.Status}},{{.Ports}}"]
        result = await self.executor.execute_command(cmd, stdout_cb, stderr_cb, status_cb,
                                                     timeout and timeout.total_seconds())
        if result.exit_code != 0:
            return []
        containers = []
        for line in result.stdout.splitlines():
            parts = line.split(",", 4)
            if len(parts) == 5:
                containers.append({
                    "id": parts[0], "image": parts[1], "name": parts[2],
                    "status": parts[3], "ports": parts[4]
                })
        return containers

    async def list_all_containers(self,
                                  stdout_cb: Callable[[str], None], stderr_cb: Callable[[str], None],
                                  status_cb: Callable[[str], None], timeout: Optional[timedelta]) -> List[
        Dict[str, str]]:
        cmd = [self.runtime_cmd, "ps", "-a", "--format", "{{.ID}},{{.Image}},{{.Names}},{{.Status}}"]
        result = await self.executor.execute_command(cmd, stdout_cb, stderr_cb, status_cb,
                                                     timeout and timeout.total_seconds())
        if result.exit_code != 0:
            return []
        containers = []
        for line in result.stdout.splitlines():
            parts = line.split(",", 3)
            if len(parts) == 4:
                containers.append({
                    "id": parts[0], "image": parts[1], "name": parts[2], "status": parts[3]
                })
        return containers

    async def create_volume(self, volume_name: str,
                            stdout_cb: Callable[[str], None], stderr_cb: Callable[[str], None],
                            status_cb: Callable[[str], None], timeout: Optional[timedelta]) -> bool:
        cmd = [self.runtime_cmd, "volume", "create", volume_name]
        result = await self.executor.execute_command(cmd, stdout_cb, stderr_cb, status_cb,
                                                     timeout and timeout.total_seconds())
        return result.exit_code == 0

    async def remove_volume(self, volume_name: str,
                            stdout_cb: Callable[[str], None], stderr_cb: Callable[[str], None],
                            status_cb: Callable[[str], None], timeout: Optional[timedelta]) -> bool:
        cmd = [self.runtime_cmd, "volume", "rm", volume_name]
        result = await self.executor.execute_command(cmd, stdout_cb, stderr_cb, status_cb,
                                                     timeout and timeout.total_seconds())
        return result.exit_code == 0

    async def list_volumes(self,
                           stdout_cb: Callable[[str], None], stderr_cb: Callable[[str], None],
                           status_cb: Callable[[str], None], timeout: Optional[timedelta]) -> str:
        cmd = [self.runtime_cmd, "volume", "ls", "--format", "json"]
        result = await self.executor.execute_command(cmd, stdout_cb, stderr_cb, status_cb,
                                                     timeout and timeout.total_seconds())
        return result.stdout if result.exit_code == 0 else "[]"

    async def remove_dangling_images(self,
                                     stdout_cb: Callable[[str], None], stderr_cb: Callable[[str], None],
                                     status_cb: Callable[[str], None], timeout: Optional[timedelta]) -> bool:
        cmd = [self.runtime_cmd, "image", "prune", "-f"]
        result = await self.executor.execute_command(cmd, stdout_cb, stderr_cb, status_cb,
                                                     timeout and timeout.total_seconds())
        return result.exit_code == 0

    def format_size(self, bytes: int) -> str:
        if bytes >= 1_000_000_000:
            return f"{bytes / 1_000_000_000:.1f} GB"
        if bytes >= 1_000_000:
            return f"{bytes / 1_000_000:.1f} MB"
        if bytes >= 1_000:
            return f"{bytes / 1_000:.1f} KB"
        return f"{bytes} B"


class DockerRuntime(BaseRuntime):
    """
    Docker-specific tweaks: no machine commands, custom container_exists via `docker inspect`.
    """

    async def list_images(
            self,
            stdout_cb: Callable[[str], None],
            stderr_cb: Callable[[str], None],
            status_cb: Callable[[str], None],
            timeout: Optional[timedelta]
    ) -> List[ImageInfo]:
        cmd = [self.runtime_cmd, "images", "--format", "json"]
        result = await self.executor.execute_command(
            cmd, stdout_cb, stderr_cb, status_cb,
            timeout and timeout.total_seconds()
        )
        print (" ************************ ")
        print ( result.stdout )
        if result.exit_code != 0:
            return []

        # Gather raw JSON objects, whether in a single array or one-per-line
        raw_entries = []
        text = result.stdout.strip()
        if text.startswith("[") and text.endswith("]"):
            # Podman: full array
            try:
                raw_entries = json.loads(text)
            except json.JSONDecodeError as e:
                stderr_cb(f"Failed to parse JSON array: {e}")
                return []
        else:
            # Docker: one JSON object per line
            for line in text.splitlines():
                line = line.strip()
                if not line:
                    continue
                try:
                    raw_entries.append(json.loads(line))
                except json.JSONDecodeError as e:
                    stderr_cb(f"Skipping invalid JSON line: {e}")

        formatted: List[ImageInfo] = []
        for img in raw_entries:
            # Determine repo/tag
            if "Names" in img or "History" in img:
                names = img.get("Names", []) or img.get("History", [])
                full = names[0] if names else "<none>:<none>"
                if ":" in full:
                    repo, tag = full.rsplit(":", 1)
                else:
                    repo, tag = full, "<none>"
            else:
                repo = img.get("Repository", "<none>")
                tag = img.get("Tag", "<none>")

            # Short ID
            raw_id = img.get("Id") or img.get("ID") or ""
            image_id = raw_id[:12]

            # Size string
            size = img.get("Size", img.get("VirtualSize", ""))

            # Created timestamp
            created_at = img.get("CreatedAt", "")

            # Containers (Podman JSON gives int, Docker may give "N/A")
            cnt = img.get("Containers", 0)
            try:
                containers = int(cnt) if isinstance(cnt, (int, str)) and str(cnt).isdigit() else 0
            except:
                containers = 0

            # Dangling determination
            dangling = ("none" in repo.lower()) or (not img.get("RepoTags") and not img.get("Names", []))

            formatted.append(ImageInfo(
                repository=repo,
                tag=tag,
                image_id=image_id,
                size=self.format_size(int(img.get("Size", 0))) if isinstance(img.get("Size", 0),
                                                                             (int, float)) else size,
                created_at=created_at,
                containers=containers,
                dangling=dangling
            ))

        return formatted

    async def list_all_containers_full(
            self,
            stdout_cb: Callable[[str], None],
            stderr_cb: Callable[[str], None],
            status_cb: Callable[[str], None],
            timeout: Optional[timedelta]
    ) -> List[Dict]:
        cmd = [self.runtime_cmd, "ps", "-a", "--format", "json"]
        result = await self.executor.execute_command(
            cmd, stdout_cb, stderr_cb, status_cb,
            timeout and timeout.total_seconds()
        )
        if result.exit_code != 0:
            return []
        try:
            return json.loads(f"[{','.join(result.stdout.strip().splitlines())}]")
        except json.JSONDecodeError as e:
            stderr_cb(f"Failed to parse JSON: {e}")
            return []

    async def get_machine_status(self, stdout_cb: Callable[[str], None], stderr_cb: Callable[[str], None],
                                 status_cb: Callable[[str], None], timeout: Optional[timedelta]) -> str:
        # Docker Desktop assumed running
        return MachineStatus.RUNNING

    async def manage_machine(self, command: str, stdout_cb: Callable[[str], None],
                             stderr_cb: Callable[[str], None], status_cb: Callable[[str], None],
                             timeout: Optional[timedelta]) -> str:
        # No-op
        return ""

    async def container_exists(self, container_name: str, stdout_cb: Callable[[str], None],
                               stderr_cb: Callable[[str], None], status_cb: Callable[[str], None],
                               timeout: Optional[timedelta]) -> bool:
        cmd = [self.runtime_cmd, "container", "inspect", "--format", "{{.Id}}", container_name]
        result = await self.executor.execute_command(cmd, stdout_cb, stderr_cb, status_cb,
                                                     timeout and timeout.total_seconds())
        return result.exit_code == 0 and bool(result.stdout.strip())


class PodmanRuntime(ContainerRuntime, SupportsMachine):
    """
    Podman-specific runtime: supports `machine` commands plus all BaseRuntime verbs.
    """

    async def list_images(
            self,
            stdout_cb: Callable[[str], None],
            stderr_cb: Callable[[str], None],
            status_cb: Callable[[str], None],
            timeout: Optional[timedelta]
    ) -> List[ImageInfo]:
        cmd = [self.runtime_cmd, "images", "--format", "json"]
        result = await self.executor.execute_command(
            cmd, stdout_cb, stderr_cb, status_cb,
            timeout and timeout.total_seconds()
        )

        if result.exit_code != 0:
            return []

        try:
            raw = json.loads(result.stdout)
            formatted: List[ImageInfo] = []
            for img in raw:
                print (img)
                names = img.get("Names", []) or img.get("History", [])
                full = names[0] if names else "<none>:<none>"
                if ":" in full:
                    repo, tag = full.rsplit(":", 1)
                else:
                    repo, tag = full, "<none>"
                formatted.append(ImageInfo(
                    repository=repo,
                    tag=tag,
                    image_id=img.get("Id", "")[:12],
                    size=self.format_size(img.get("Size", 0)),
                    created_at=img.get("CreatedAt", ""),
                    containers=img.get("Containers", 0),
                    dangling=("none" in repo.lower())
                             or (not img.get("RepoTags") and not img.get("Names"))
                ))
            return formatted
        except Exception as e:
            stderr_cb(f"Failed to parse image list: {e}")
            return []

    async def list_all_containers_full(
            self,
            stdout_cb: Callable[[str], None],
            stderr_cb: Callable[[str], None],
            status_cb: Callable[[str], None],
            timeout: Optional[timedelta]
    ) -> List[Dict]:
        cmd = [self.runtime_cmd, "ps", "-a", "--format", "json"]
        result = await self.executor.execute_command(
            cmd, stdout_cb, stderr_cb, status_cb,
            timeout and timeout.total_seconds()
        )
        if result.exit_code != 0:
            return []
        try:
            return json.loads(result.stdout)
        except json.JSONDecodeError as e:
            stderr_cb(f"Failed to parse JSON: {e}")
            return []

    async def get_machine_status(
            self,
            stdout_cb: Callable[[str], None],
            stderr_cb: Callable[[str], None],
            status_cb: Callable[[str], None],
            timeout: Optional[timedelta]
    ) -> str:
        cmd = [self.runtime_cmd, "machine", "info", "--format", "json"]
        result = await self.executor.execute_command(
            cmd,
            stdout_cb, stderr_cb, status_cb,
            timeout and timeout.total_seconds()
        )
        if result.exit_code != 0:
            return MachineStatus.UNKNOWN

        try:
            data = json.loads(result.stdout)
            # search for either a boolean "Running" or textual "MachineState"
            for section in data.values():
                if isinstance(section, dict):
                    if "Running" in section:
                        return MachineStatus.RUNNING if section["Running"] else MachineStatus.STOPPED
                    if "MachineState" in section:
                        state = section["MachineState"].lower()
                        if state == "running":
                            return MachineStatus.RUNNING
                        if state == "stopped":
                            return MachineStatus.STOPPED
        except Exception:
            pass

        return MachineStatus.UNKNOWN

    async def manage_machine(
            self,
            command: str,
            stdout_cb: Callable[[str], None],
            stderr_cb: Callable[[str], None],
            status_cb: Callable[[str], None],
            timeout: Optional[timedelta]
    ) -> str:
        cmd = [self.runtime_cmd, "machine", command.lower()]
        result = await self.executor.execute_command(
            cmd,
            stdout_cb, stderr_cb, status_cb,
            timeout and timeout.total_seconds()
        )
        return result.stdout if result.exit_code == 0 else f"Error: {result.stderr}"


def get_container_runtime(
        runtime: Optional[str] = None,
        bin_path: Optional[str] = None
) -> ContainerRuntime:
    """
    Factory: selects DockerRuntime or PodmanRuntime based on env or args.
    """
    runtime = runtime or os.environ.get("CONTAINER_RUNTIME", "podman")
    bin_path = bin_path or os.environ.get("CONTAINER_BIN_PATH", runtime)
    if runtime.lower() == "docker":
        return DockerRuntime(bin_path)
    if runtime.lower() == "podman":
        return PodmanRuntime(bin_path)
    raise ValueError(f"Unsupported runtime: {runtime}")
