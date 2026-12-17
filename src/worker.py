from workers import WorkerEntrypoint, wsgi
from app import app

class Default(WorkerEntrypoint):
    async def fetch(self, request):
        url = request.url

        if "/static/" in url:
            from js import URL
            asset_url = URL.new(url)
            asset_url.pathname = asset_url.pathname.replace("/static/", "/", 1)
            return await self.env.ASSETS.fetch(asset_url)

        return await wsgi.fetch(app, request, self.env)
