"""Custom role catalogue and fail-closed authorization for application APIs."""
import json
import re
import uuid

from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel, Field

BUILTINS = ("admin", "network", "general")
READ_ONLY = {"dashboard", "settings.logs", "settings.changelog"}
AREAS = {
    "dashboard": "Dashboard", "sync": "Sync operations", "directories": "Directories",
    "sources": "Sync sources", "files": "File manager",
    "settings.general": "Application preferences", "settings.profile": "Profile settings",
    "settings.notifications": "Notification settings", "settings.backups": "Backup settings",
    "settings.logs": "Logs", "settings.theme": "Profile appearance",
    "settings.details": "App details", "settings.changelog": "Changelog",
    "settings.security": "Security overview", "settings.network": "Network settings",
}


def initialize(c):
    c.execute("""CREATE TABLE IF NOT EXISTS custom_roles (
        id TEXT PRIMARY KEY, name TEXT NOT NULL UNIQUE COLLATE NOCASE, permissions TEXT NOT NULL)""")


def custom(role):
    return isinstance(role, str) and role.startswith("custom:")


def grants(c, role):
    if not custom(role):
        return {}
    row = c.execute("SELECT permissions FROM custom_roles WHERE id=?", (role,)).fetchone()
    return json.loads(row[0]) if row else {}


def valid_role(c, role):
    return role in BUILTINS or (custom(role) and bool(c.execute(
        "SELECT 1 FROM custom_roles WHERE id=?", (role,)).fetchone()))


def permits(granted, area, write=False):
    value = granted.get(area)
    return value == "write" or (not write and value == "read")


def api_area(path, method):
    """Return the required area and whether the action changes application data."""
    write = method not in ("GET", "HEAD", "OPTIONS")
    parts = path.strip("/").split("/")
    if (len(parts) == 4 and parts[0] == "api" and parts[1] in
            ("jobs", "directories", "connections", "mounts") and parts[3] == "access"):
        return "settings.security", write
    if path in ("/api/settings/profile", "/api/settings/avatar"):
        return "settings.profile", write
    if path in ("/api/settings/theme", "/api/preferences/shortcuts"):
        return "settings.theme", write
    if path == "/api/changelog" or path == "/api/changelog/seen":
        return "settings.changelog", False
    if path in ("/api/dashboard", "/api/status"):
        return "dashboard", False
    if path == "/api/settings/general":
        return "settings.general", write
    if path == "/api/settings/network":
        return "settings.network", write
    if path == "/api/settings/usage" or path == "/api/performance":
        return "settings.network", False
    if path.startswith("/api/settings/notifications/") or path in (
        "/api/settings/notification-types", "/api/settings/notification-deliveries"):
        return "settings.notifications", write
    if path.startswith("/api/settings/backups") or path in (
        "/api/settings/backup", "/api/settings/backup-password",
        "/api/settings/recovery-export", "/api/settings/restore"):
        # Recovery and password changes remain administrator-only.
        if path in ("/api/settings/restore", "/api/settings/backup-password", "/api/settings/recovery-export",
                    "/api/settings/backups/download", "/api/settings/backup"):
            return None, True
        return "settings.backups", write
    if path in ("/api/logs", "/api/logs/runs"):
        return "settings.logs", False
    if path in ("/api/settings/details", "/api/settings/resources", "/api/settings/check-updates"):
        return "settings.details", write
    if path == "/api/settings/resource-access" and not write:
        return "settings.security", False
    if path.startswith("/api/jobs") or path.startswith("/api/runs") or path in (
        "/api/operations/search", "/api/operations/health", "/api/operations/activity",
        "/api/operations/recovery", "/api/operations/recovery/restore", "/api/operations/conflicts",
        "/api/operations/conflicts/restore", "/api/operations/monitoring", "/api/operations/availability",
        "/api/operations/templates") or path.startswith("/api/operations/templates/"):
        return "sync", write
    if path == "/api/mounts" or path.startswith("/api/directories"):
        return "directories", write
    if path.startswith(("/api/connections", "/api/ssh/", "/api/cloud/")) or path == "/api/providers":
        return "sources", write
    if path.startswith(("/api/file-manager/", "/api/files/")) or path in ("/api/files", "/api/properties"):
        return "files", write
    return None, write


def allowed(c, role, path, method):
    area, write = api_area(path, method)
    return bool(area and permits(grants(c, role), area, write))


def manages(c, role, kind):
    area = {"job": "sync", "directory": "directories", "source": "sources", "mount": "directories"}.get(kind)
    permissions = grants(c, role)
    return bool(area and permits(permissions, "settings.security", True) and permits(permissions, area, True))


def role_choices(c, actor, kind=None):
    builtins = [{"id": role, "name": role.title()} for role in BUILTINS
                if (actor["role"] == "admin" or role != "admin") and
                (kind != "source" or role != "general")]
    return builtins + [{"id": row["id"], "name": row["name"]}
                       for row in c.execute("SELECT id,name FROM custom_roles ORDER BY name")]


def policy_names(c, policy, actor):
    roles = {r["id"]: r["name"] for r in role_choices(c, {"role": "admin"})}
    users = {r["id"]: r["username"] for r in c.execute("SELECT id,username,role FROM owner")
             if r["id"] in policy["users"] and (actor["role"] == "admin" or r["role"] != "admin")}
    return {"role_names": {rid: roles[rid] for rid in policy["roles"] if rid in roles},
            "user_names": users}


class RoleInput(BaseModel):
    name: str = Field(min_length=1, max_length=64)
    permissions: dict[str, str] = Field(default_factory=dict)


def install(app, get_db):
    router = APIRouter(prefix="/api/security")

    def require_admin(request):
        user = getattr(request.state, "user", None)
        if not user or user["role"] != "admin":
            raise HTTPException(403, "Administrator access required.")

    def validate(data, previous=None):
        name = data.name.strip()
        if not name or name.casefold() in BUILTINS:
            raise HTTPException(400, "Choose a unique role name.")
        if any(k not in AREAS or v not in ("read", "write") for k, v in data.permissions.items()):
            raise HTTPException(400, "Unknown permission.")
        if any(k in READ_ONLY and v == "write" and (previous or {}).get(k) != "write"
               for k, v in data.permissions.items()):
            raise HTTPException(400, "This area supports read access only.")
        if not data.permissions:
            raise HTTPException(400, "Choose at least one permission.")
        # Security administration is reserved to built-in administrators.
        return name

    @router.get("/roles")
    def roles(request: Request):
        require_admin(request)
        with get_db() as c:
            initialize(c)
            result = [{"id": role, "name": role.title(), "builtin": True, "permissions": {}} for role in BUILTINS]
            result.extend({"id": r["id"], "name": r["name"], "builtin": False,
                           "permissions": json.loads(r["permissions"])}
                          for r in c.execute("SELECT * FROM custom_roles ORDER BY name"))
        return {"roles": result, "permissions": [{"id": k, "label": v, "readOnly": k in READ_ONLY}
                for k, v in AREAS.items()]}

    @router.post("/roles")
    def create(data: RoleInput, request: Request):
        require_admin(request)
        name = validate(data)
        import sqlite3
        with get_db() as c:
            initialize(c)
            rid = "custom:" + uuid.uuid4().hex
            try:
                c.execute("INSERT INTO custom_roles VALUES(?,?,?)", (rid, name, json.dumps(data.permissions)))
            except sqlite3.IntegrityError:
                raise HTTPException(409, "Role name already exists.") from None
        return {"id": rid, "name": name, "builtin": False, "permissions": data.permissions}

    @router.put("/roles/{rid}")
    def update(rid: str, data: RoleInput, request: Request):
        require_admin(request)
        import sqlite3
        with get_db() as c:
            initialize(c)
            existing = c.execute("SELECT permissions FROM custom_roles WHERE id=?", (rid,)).fetchone()
            if not existing:
                raise HTTPException(404, "Custom role not found.")
            name = validate(data, json.loads(existing[0]))
            try:
                cur = c.execute("UPDATE custom_roles SET name=?,permissions=? WHERE id=?",
                                (name, json.dumps(data.permissions), rid))
            except sqlite3.IntegrityError:
                raise HTTPException(409, "Role name already exists.") from None
            if not cur.rowcount:
                raise HTTPException(404, "Custom role not found.")
            c.execute("DELETE FROM sessions WHERE user_id IN (SELECT id FROM owner WHERE role=?)", (rid,))
        return {"id": rid, "name": name, "builtin": False, "permissions": data.permissions}

    @router.delete("/roles/{rid}")
    def delete(rid: str, request: Request):
        require_admin(request)
        with get_db() as c:
            initialize(c)
            c.execute("BEGIN IMMEDIATE")
            if c.execute("SELECT 1 FROM owner WHERE role=?", (rid,)).fetchone():
                raise HTTPException(409, "Reassign users before deleting this role.")
            for table in ("job_access", "resource_access"):
                if c.execute(f"SELECT 1 FROM {table}, json_each({table}.roles) WHERE json_each.value=?",
                             (rid,)).fetchone():
                    raise HTTPException(409, "Remove this role from resource policies first.")
            if not c.execute("DELETE FROM custom_roles WHERE id=?", (rid,)).rowcount:
                raise HTTPException(404, "Custom role not found.")
        return {"status": "deleted"}

    @router.get("/resource-policies")
    def policies(request: Request):
        # Custom roles reach this endpoint only through the security read gate.
        user = getattr(request.state, "user", None)
        with get_db() as c:
            if not user or (user["role"] != "admin" and not permits(grants(c, user["role"]), "settings.security")):
                raise HTTPException(403, "Security permission required.")
            from . import access_feature, job_access, resource_access, main
            if not access_feature.enabled(c):
                return {"policies": []}
            permissions = grants(c, user["role"])
            admin = user["role"] == "admin"
            result = []
            for r in c.execute("SELECT * FROM job_access"):
                name = c.execute("SELECT name FROM jobs WHERE id=?", (r["job_id"],)).fetchone()
                if (not admin and not permits(permissions, "sync")) or not job_access.visible(c, r["job_id"], user):
                    continue
                if name:
                    result.append({"kind": "job", "id": r["job_id"], "name": name[0],
                                   "policy": {"everyone": False, "roles": json.loads(r["roles"]),
                                              "users": json.loads(r["users"]), "authority": r["authority"]}})
            for r in c.execute("SELECT * FROM resource_access"):
                if r["kind"] not in ("directory", "source", "mount"):
                    continue
                table = {"directory": "directories", "source": "connections"}.get(r["kind"])
                row = c.execute(f"SELECT * FROM {table} WHERE id=?", (r["resource_id"],)).fetchone() if table else None
                area = "sources" if r["kind"] == "source" else "directories"
                if not admin and not permits(permissions, area):
                    continue
                if r["kind"] == "directory":
                    accessible = row and resource_access.directory_allowed(c, main.MOUNTS, row, user)
                elif r["kind"] == "mount":
                    accessible = r["resource_id"] in main.MOUNTS and resource_access.allowed(
                        c, main.MOUNTS, "local", r["resource_id"], user=user)
                else:
                    accessible = resource_access.allowed(c, main.MOUNTS, "remote", r["resource_id"], user=user)
                    if r["kind"] == "source":
                        accessible = accessible and job_access.permits(resource_access.policy(c, "source", r["resource_id"]), user)
                if not accessible:
                    continue
                name = row
                if table and not name:
                    continue
                result.append({"kind": r["kind"], "id": r["resource_id"], "name": name["name"] if name else r["resource_id"],
                               "policy": {"everyone": False, "roles": json.loads(r["roles"]),
                                          "users": json.loads(r["users"]), "authority": r["authority"]}})
            for item in result:
                item.update(policy_names(c, item["policy"], user))
        return {"policies": result}

    app.include_router(router)
