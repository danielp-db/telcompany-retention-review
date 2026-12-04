from .core import create_app
from .router import router
from .sf_api import router as sf_router

# Salesforce REST routes are mounted at the root (/services/...), the browser API under /api.
app = create_app(routers=[router, sf_router])
