from dataclasses import dataclass, field
from typing import List, Dict

@dataclass
class DefinitionConfig:
    ports: List[str] = field(default_factory=list)
    env: Dict[str, str] = field(default_factory=dict)
    volumes: List[str] = field(default_factory=list)
    networks: List[str] = field(default_factory=list)
    extraArgs: List[str] = field(default_factory=list)
