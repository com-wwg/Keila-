from workers import WorkerEntrypoint, wsgi
from app import app

class Default(WorkerEntrypoint):
    async def fetch(self, request):
        # Serve static assets through the Cloudflare Assets binding.
        path = request.url.split("?", 1)[0]
        if path.startswith("/static/"):
            return await self.env.ASSETS.fetch(request)
        return await wsgi.fetch(app, request, self.env)
