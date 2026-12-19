from __future__ import annotations

from sanic import Blueprint

from app.api.routes.age_groups import age_groups_bp
from app.api.routes.applications import applications_bp
from app.api.routes.auth import auth_bp
from app.api.routes.branches import branches_bp
from app.api.routes.broadcasts import broadcasts_bp
from app.api.routes.health import health_bp
from app.api.routes.managers import managers_bp
from app.api.routes.users import users_bp

api_bp = Blueprint.group(
    health_bp,
    auth_bp,
    applications_bp,
    branches_bp,
    age_groups_bp,
    managers_bp,
    users_bp,
    broadcasts_bp,
    url_prefix="/api",
)
