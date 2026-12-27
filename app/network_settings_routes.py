"""Network settings persisted with the existing application preferences."""
from threading import Lock

from pydantic import BaseModel, Field

from . import global_network

UPDATE_LOCK = Lock()


class NetworkSettings(BaseModel):
    rate_kib: int = Field(ge=0, le=2147483647, strict=True)


def install(app, preference, save_preference, event):
    @app.get("/api/settings/network")
    def get_network_settings():
        return {"rate_kib": global_network.current_rate(),
                "api_performance_enabled": global_network.api_performance_enabled()}

    @app.put("/api/settings/network")
    def put_network_settings(data: NetworkSettings):
        # Persist before applying so a failed write cannot leave an unsaved limit.
        with UPDATE_LOCK:
            save_preference("global_bandwidth_kib", data.rate_kib)
            global_network.configure(data.rate_kib)
        event("info", "Network settings updated")
        return {"rate_kib": global_network.current_rate(),
                "api_performance_enabled": global_network.api_performance_enabled()}
