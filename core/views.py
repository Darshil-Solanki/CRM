from pathlib import Path

from django.conf import settings
from django.http import FileResponse, HttpResponse


def health(request):
    """Liveness check for the hosting platform. Touches no database, so it stays cheap."""
    return HttpResponse("ok", content_type="text/plain")


def spa(request, path=""):
    """Serve the built React app under /app/. Unknown paths get index.html so the
    client-side router can handle them. Hashed assets are cached for a year."""
    dist = Path(settings.SPA_DIST).resolve()
    index = dist / "index.html"
    if not index.is_file():
        return HttpResponse(
            "The frontend is not built. Run `npm run build` in the frontend directory.",
            status=503,
            content_type="text/plain",
        )

    if path:
        candidate = (dist / path).resolve()
        # Refuse anything that resolves outside the build folder.
        if dist in candidate.parents and candidate.is_file():
            response = FileResponse(candidate.open("rb"))
            if path.startswith("assets/"):
                response["Cache-Control"] = "public, max-age=31536000, immutable"
            return response

    response = FileResponse(index.open("rb"), content_type="text/html")
    response["Cache-Control"] = "no-cache"
    return response
