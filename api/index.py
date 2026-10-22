"""The web project's Vercel function: the API at tradedss.com/api, `swing.api.production`."""

from swing.api.production import create_production_app

app = create_production_app()
