"""Per-server transient state, never shared between server instances."""
from dataclasses import dataclass, field
from pathlib import Path
import secrets
import threading
from time import monotonic


@dataclass
class ServerState:
    path: Path
    token: str = field(default_factory=lambda: secrets.token_urlsafe(32),init=False,repr=False)
    package_lock: object = field(default_factory=threading.Lock,init=False,repr=False)
    staged_package: dict = field(default_factory=dict,init=False,repr=False)
    organization_lock: object = field(default_factory=threading.Lock,init=False,repr=False)
    staged_organization: dict = field(default_factory=dict,init=False,repr=False)

    def prune_expired(self,now=None):
        """Release expired previews without waiting for an admitted action."""
        if now is None:
            now=monotonic()
        for lock,staged in ((self.package_lock,self.staged_package),
                            (self.organization_lock,self.staged_organization)):
            if not lock.acquire(blocking=False):
                continue
            try:
                deadline=staged.get('deadline')
                if deadline is not None and deadline<=now:
                    staged.clear()
            finally:
                lock.release()
