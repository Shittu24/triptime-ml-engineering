"""Release identity around the unchanged TripTime prediction service."""

import os
from pathlib import Path

from triptime.api import create_app as original_app, default_loader
from triptime.release_ops import contained, read, verify_release


def create_app():
    folder = Path(os.environ["TRIPTIME_RELEASE_DIR"]).resolve()
    manifest = read(folder / "release.json")

    def loader(_):
        verified = verify_release(folder)
        return default_loader(contained(folder, verified["experiment"]))

    app = original_app(folder / "experiment", loader=loader, max_pending=manifest["max_pending"])

    @app.get("/release", tags=["operations"])
    async def release_identity():
        return {"release_id": manifest["release_id"], "label": manifest["label"],
                "max_pending": manifest["max_pending"], "ready": app.state.model is not None}

    return app
