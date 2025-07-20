import os
import re
import shutil
import tarfile
import time
import zipfile
from werkzeug.utils import secure_filename

import yaml
from pathlib import Path
from typing import List, Dict, Optional
from definition_config import DefinitionConfig  # or just define it above

class DefinitionManager:
    def __init__(self, definitions_path: str):
        self.base_path = Path(definitions_path)

    def list_available_definitions(self) -> List[str]:
        if not self.base_path.exists() or not self.base_path.is_dir():
            return []

        return [
            p.name for p in self.base_path.iterdir()
            if p.is_dir() and (p / "Dockerfile").exists()
        ]

    def list_archived_versions(self, definition_name: str) -> list[dict]:
        versions_dir = self.base_path / "versions" / definition_name
        if not versions_dir.exists():
            return []

        versions = []
        for f in versions_dir.glob("*.zip"):
            tag_match = re.search(rf"{definition_name}-(.+)\.zip", f.name)
            tag = tag_match.group(1) if tag_match else None
            timestamp = None
            if tag and re.match(r"\d{8}-\d{6}", tag):
                timestamp = datetime.strptime(tag, "%Y%m%d-%H%M%S").strftime("%Y-%m-%d %H:%M:%S")
                tag = None
            versions.append({
                "filename": f.name,
                "tag": tag,
                "timestamp": timestamp,
                "size": f.stat().st_size
            })
        return versions

    def create_definition(self, name: str, config: DefinitionConfig, env_overrides: Dict[str, str] = None) -> bool:
        target_dir = self.base_path / name
        if target_dir.exists():
            return False  # already exists

        try:
            target_dir.mkdir(parents=True, exist_ok=False)

            # Save definition.yaml
            yaml_path = target_dir / "definition.yaml"
            with yaml_path.open("w", encoding="utf-8") as f:
                yaml.dump(config.__dict__, f, sort_keys=False)

            # Save optional .env
            if env_overrides:
                env_path = target_dir / ".env"
                with env_path.open("w", encoding="utf-8") as f:
                    for k, v in env_overrides.items():
                        f.write(f"{k}={v}\n")

            # Create a placeholder Dockerfile
            dockerfile_path = target_dir / "Dockerfile"
            with dockerfile_path.open("w", encoding="utf-8") as f:
                f.write(f"# Dockerfile for {name}\nFROM alpine\n")

            return True
        except Exception as e:
            print(f"Failed to create definition: {e}")
            shutil.rmtree(target_dir, ignore_errors=True)
            return False

    def get_definition_config(self, name: str) -> Optional[DefinitionConfig]:
        if name not in self.list_available_definitions():
            return None
        return self.load_config_for(name)

    def update_definition(self, name: str, config: DefinitionConfig, env_overrides: Dict[str, str] = None) -> bool:
        target_dir = self.base_path / name
        if not target_dir.exists():
            return False  # cannot update non-existent definition

        try:
            yaml_path = target_dir / "definition.yaml"
            with yaml_path.open("w", encoding="utf-8") as f:
                yaml.dump(config.__dict__, f, sort_keys=False)

            if env_overrides is not None:
                env_path = target_dir / ".env"
                with env_path.open("w", encoding="utf-8") as f:
                    for k, v in env_overrides.items():
                        f.write(f"{k}={v}\n")

            return True
        except Exception as e:
            print(f"Failed to update definition: {e}")
            return False

    def load_config_for(self, definition_name: str) -> DefinitionConfig:
        def_dir = self.base_path / definition_name
        yaml_file = def_dir / "definition.yaml"
        env_file = def_dir / ".env"

        if not yaml_file.exists():
            return DefinitionConfig()

        env_overrides = self._parse_dotenv_file(env_file) if env_file.exists() else {}

        with yaml_file.open(encoding="utf-8") as f:
            raw_yaml = f.read()

        processed_yaml = self._substitute_env_variables(raw_yaml, env_overrides)

        try:
            data = yaml.safe_load(processed_yaml)
            if not data:
                return DefinitionConfig()
            return DefinitionConfig(
                ports=data.get("ports", []),
                env=data.get("env", {}),
                volumes=data.get("volumes", []),
                networks=data.get("networks", []),
                extraArgs=data.get("extraArgs", [])
            )
        except Exception as e:
            print(f"Failed to parse definition.yaml for {definition_name}: {e}")
            return DefinitionConfig()

    def get_build_path(self, definition_name: str) -> Path:
        return self.base_path / definition_name

    def delete_definition(self, name: str) -> bool:
        target_dir = self.base_path / name
        if not target_dir.exists() or not target_dir.is_dir():
            return False

        try:
            # Remove the directory and all contents
            import shutil
            shutil.rmtree(target_dir)
            return True
        except Exception as e:
            print(f"Failed to delete definition: {e}")
            return False

    def create_zip(self, name: str) -> Path:
        source_dir = self.base_path / name
        if not source_dir.exists():
            raise FileNotFoundError(f"No such definition: {name}")
        zip_path = self.base_path / f"{name}.zip"
        shutil.make_archive(str(zip_path).replace(".zip", ""), "zip", root_dir=source_dir)
        return zip_path

    def create_tar_gz(self, name: str) -> Path:
        source_dir = self.base_path / name
        if not source_dir.exists():
            raise FileNotFoundError(f"No such definition: {name}")
        tar_path = self.base_path / f"{name}.tar.gz"
        with tarfile.open(tar_path, "w:gz") as tar:
            tar.add(source_dir, arcname=name)
        return tar_path

    def extract_archive(self, file_storage, format: str, tag: str = None) -> str:
        filename = secure_filename(file_storage.filename)
        temp_upload_path = self.base_path / filename
        file_storage.save(temp_upload_path)

        # Step 1: Extract to temporary folder first
        extract_tmp = self.base_path / f"__extract_tmp__{int(time.time())}"
        extract_tmp.mkdir(parents=True, exist_ok=True)

        try:
            if format == "zip":
                with zipfile.ZipFile(temp_upload_path, "r") as zip_ref:
                    zip_ref.extractall(extract_tmp)
                    root_folder = Path(zip_ref.namelist()[0].split('/')[0])
            elif format == "tar.gz":
                with tarfile.open(temp_upload_path, "r:gz") as tar_ref:
                    tar_ref.extractall(extract_tmp)
                    root_folder = Path(tar_ref.getnames()[0].split('/')[0])
            else:
                raise ValueError("Unsupported archive format")

            # Step 2: Validate presence of Dockerfile
            extracted_def = extract_tmp / root_folder
            if not (extracted_def / "Dockerfile").exists():
                raise ValueError("Uploaded definition must contain a Dockerfile")

            # Step 3: If name exists, archive old version
            dest_path = self.base_path / root_folder
            if dest_path.exists():
                self._archive_old_definition(root_folder.name, tag=tag)

            # Step 4: Replace or move into place
            shutil.move(str(extracted_def), str(dest_path))

            return root_folder.name

        finally:
            # Cleanup
            temp_upload_path.unlink(missing_ok=True)
            shutil.rmtree(extract_tmp, ignore_errors=True)

    def restore_version(self, definition_name: str, archive_filename: str) -> bool:
        archive_path = self.base_path / "versions" / definition_name / archive_filename
        if not archive_path.exists():
            return False

        # Remove current active definition
        current_def = self.base_path / definition_name
        if current_def.exists():
            shutil.rmtree(current_def, ignore_errors=True)

        # Extract archived version
        with zipfile.ZipFile(archive_path, "r") as zip_ref:
            zip_ref.extractall(self.base_path)

        return True

    @staticmethod
    def _archive_old_definition(self, name: str, tag: str = None):
        source_dir = self.base_path / name
        if not source_dir.exists():
            return

        versions_dir = self.base_path / "versions" / name
        versions_dir.mkdir(parents=True, exist_ok=True)

        if tag:
            archive_name = f"{name}-{tag}.zip"
        else:
            timestamp = datetime.now().strftime("%Y%m%d-%H%M%S")
            archive_name = f"{name}-{timestamp}.zip"

        archive_path = versions_dir / archive_name
        shutil.make_archive(str(archive_path).replace(".zip", ""), "zip", root_dir=source_dir)

        shutil.rmtree(source_dir, ignore_errors=True)

    @staticmethod
    def _substitute_env_variables(text: str, overrides: Dict[str, str]) -> str:
        pattern = re.compile(r"\$\{([A-Z0-9_]+)(?::([^}]*))?}")

        def replacer(match):
            var_name, default_val = match.group(1), match.group(2)
            value = overrides.get(var_name, os.getenv(var_name, default_val or ""))
            return value

        return pattern.sub(replacer, text)

    @staticmethod
    def _parse_dotenv_file(env_file: Path) -> Dict[str, str]:
        env_map = {}
        with env_file.open("r", encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if not line or line.startswith("#"):
                    continue
                if "=" in line:
                    key, value = line.split("=", 1)
                    env_map[key.strip()] = value.strip()
        return env_map
