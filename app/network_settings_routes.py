"""Network settings persisted with the existing application preferences."""
from threading import Lock

from pydantic import BaseModel, Field

from . import global_network

UPDATE_LOCK = Lock()


class NetworkSettings(BaseModel):
    rate_kib: int = Field(ge=0, le=2147483647, strict=True)
    enabled: bool | None = None


def install(app, preference, save_preference, event):
    def settings():
        rate = preference("global_bandwidth_kib", 0)
        enabled = preference("global_bandwidth_enabled", bool(rate))
        return {"rate_kib": rate, "enabled": enabled,
                "api_performance_enabled": global_network.api_performance_enabled()}

    @app.get("/api/settings/network")
    def get_network_settings():
        return settings()

    @app.put("/api/settings/network")
    def put_network_settings(data: NetworkSettings):
        enabled = bool(data.rate_kib) if data.enabled is None else data.enabled
        if enabled and not data.rate_kib:
            from fastapi import HTTPException
            raise HTTPException(422, "Set a positive bandwidth limit before enabling it.")
        # Persist before applying so a failed write cannot leave an unsaved limit.
        with UPDATE_LOCK:
            save_preference("global_bandwidth_kib", data.rate_kib)
            save_preference("global_bandwidth_enabled", enabled)
            global_network.configure(data.rate_kib if enabled else 0)
        event("info", "Network settings updated")
        return settings()
