"""Disposable, loopback-only preview of live sync details. Run from any directory.

    python tests/fixtures/live_progress_preview.py
    Open http://127.0.0.1:18115/ui/dashboard
    Sign in with the disposable admin / admin account.

All data and credentials are temporary. No real sync runs are started.
The synthetic progress stays at 67% for screenshots until the process stops.
"""
import json
import os
from pathlib import Path
import sys
import tempfile
import time
from contextlib import asynccontextmanager

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

if __name__ == "__main__":
    import uvicorn
    from cryptography.fernet import Fernet
    from starlette.responses import JSONResponse

    with tempfile.TemporaryDirectory(prefix="cink-live-preview-") as temporary:
        root = Path(temporary)
        mount = root / "preview-mount"
        mount.mkdir()
        os.environ["APP_DATA_DIR"] = str(root / "data")
        os.environ["SYNC_MOUNTS"] = str(mount)
        os.environ["CREDENTIAL_KEY_FILE"] = str(root / "key")
        os.environ["CREDENTIAL_KEY"] = Fernet.generate_key().decode("ascii")
        os.environ["CINK_BACKUP_DIR"] = str(root / "backups")
        import app.main as main

        original_lifespan = main.app.router.lifespan_context

        @asynccontextmanager
        async def preview_lifespan(app):
            async with original_lifespan(app):
                with main.db() as c:
                    c.execute("UPDATE owner SET must_change=0 WHERE id=1")
                    c.execute("""INSERT INTO jobs
                        (id,name,source_type,source_mount,source_path,dest_mount,dest_path,enabled,created)
                        VALUES (?,?,?,?,?,?,?,?,?)""",
                        ("preview-job", "Preview media sync", "local", mount.name, "source",
                         mount.name, "destination", 0, time.time()))
                    c.execute("""INSERT INTO runs (id,job_id,start,status,summary,logs)
                        VALUES (?,?,?,?,?,?)""",
                        ("preview-run", "preview-job", time.time()-38, "running", "{}", "Preview fixture"))
                main.save_preference("dashboard_show_manual", True)
                yield

        main.app.router.lifespan_context = preview_lifespan

        @main.app.middleware("http")
        async def preview_status(request, call_next):
            if request.method not in ("GET", "HEAD") and not request.url.path.startswith("/api/auth/"):
                return JSONResponse({"detail": "Preview is read-only"}, status_code=403)
            response = await call_next(request)
            if request.url.path != "/api/status" or response.status_code != 200:
                return response
            body = b"".join([part async for part in response.body_iterator])
            data = json.loads(body)
            size = 1024**3
            speed = 8 * 1024**2
            data["active"] = ["preview-job"]
            data["progress"] = {"preview-job": {
                "run_id": "preview-run", "start": time.time()-38, "elapsed": 38,
                "mode": "sync", "phase": "Copying", "files": 3, "completed": 2,
                "bytes_planned": size, "bytes_done": int(size*.67), "bytes_total": size,
                "speed": speed, "average_speed": speed, "transfer_seconds": 38,
                "samples": [speed*(.7 + (i % 5)*.075) for i in range(60)],
                "folders": 2, "items": [], "bandwidth_kib": 0,
                "currents": [{"path": "Media/example.mkv", "status": "Copying",
                              "done": int(size*.67), "size": size}]
            }}
            return JSONResponse(data)

        uvicorn.run(main.app, host="127.0.0.1", port=int(os.getenv("CINK_PREVIEW_PORT", "18115")))
