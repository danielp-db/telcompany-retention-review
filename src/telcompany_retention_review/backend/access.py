"""Access by enterprise group.

Layer 1 (platform): only service_team_manager / service_team_operator hold CAN_USE on the app,
so anyone else is stopped by the Databricks Apps gateway before reaching this code.
Layer 2 (here): per-action checks from the signed-in user's own groups, read with their OBO
token (scope iam.current-user:read). Re-checked on every request (20 s cache), so a group
change takes effect without redeploying.
"""
from __future__ import annotations

import hashlib
import time
from dataclasses import dataclass

from databricks.sdk import WorkspaceClient
from fastapi import Depends, Header, HTTPException

from .services import audit, ws
from .settings import SETTINGS as S

_CACHE: dict[str, tuple[float, "Principal"]] = {}
_TTL = 20.0


@dataclass
class Principal:
    email: str
    display_name: str
    groups: list[str]

    @property
    def is_manager(self) -> bool:
        return S.manager_group in self.groups

    @property
    def is_operator(self) -> bool:
        return S.operator_group in self.groups

    @property
    def role(self) -> str:
        return "manager" if self.is_manager else "operator" if self.is_operator else "none"

    def as_dict(self) -> dict:
        return {"email": self.email, "display_name": self.display_name, "groups": self.groups,
                "role": self.role, "is_manager": self.is_manager, "is_operator": self.is_operator,
                "manager_group": S.manager_group, "operator_group": S.operator_group}


def _lookup(token: str | None) -> Principal:
    key = hashlib.sha256((token or "local").encode()).hexdigest()
    hit = _CACHE.get(key)
    if hit and time.time() - hit[0] < _TTL:
        return hit[1]
    client = WorkspaceClient(token=token, auth_type="pat") if token else ws()
    me = client.current_user.me()
    groups = sorted({g.display for g in (me.groups or []) if g.display})
    p = Principal(email=me.user_name or "", display_name=me.display_name or me.user_name or "",
                  groups=groups)
    _CACHE[key] = (time.time(), p)
    return p


def current_principal(
    x_forwarded_access_token: str | None = Header(default=None),
) -> Principal:
    return _lookup(x_forwarded_access_token)


def _deny(p: Principal, action: str, need: str) -> None:
    audit().access(p.email, action, False, p.groups, f"requires group {need}")
    raise HTTPException(403, {
        "code": "ACCESS_DENIED",
        "message": f"{action} is limited to members of '{need}'.",
        "user": p.email, "groups": p.groups, "required_group": need,
    })


def require_manager(action: str, audit_allowed: bool = True):
    """Denials are always audited; allowed calls only for state-changing actions (not polling reads)."""
    def dep(p: Principal = Depends(current_principal)) -> Principal:
        if not p.is_manager:
            _deny(p, action, S.manager_group)
        if audit_allowed:
            audit().access(p.email, action, True, p.groups, "manager")
        return p
    return dep


def require_operator(action: str):
    def dep(p: Principal = Depends(current_principal)) -> Principal:
        if not p.is_operator:
            _deny(p, action, S.operator_group)
        return p
    return dep


def require_member(p: Principal = Depends(current_principal)) -> Principal:
    if not (p.is_manager or p.is_operator):
        _deny(p, "Using the Retention Review app", f"{S.manager_group} or {S.operator_group}")
    return p
