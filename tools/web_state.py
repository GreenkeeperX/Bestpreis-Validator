"""Per-server transient state, never shared between server instances."""
from dataclasses import dataclass, field
from pathlib import Path
import secrets
import threading


@dataclass
class ServerState:
    path: Path
    token: str = field(default_factory=lambda: secrets.token_urlsafe(32),init=False,repr=False)
    package_lock: object = field(default_factory=threading.Lock,init=False,repr=False)
    staged_package: dict = field(default_factory=dict,init=False,repr=False)
    organization_lock: object = field(default_factory=threading.Lock,init=False,repr=False)
    staged_organization: dict = field(default_factory=dict,init=False,repr=False)
