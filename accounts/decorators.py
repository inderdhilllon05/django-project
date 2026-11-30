from functools import wraps

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.shortcuts import redirect


def role_required(*allowed_roles):
    """Restrict access to authenticated users matching one of the allowed portal roles."""

    def decorator(view_func):
        @login_required
        @wraps(view_func)
        def _wrapped_view(request, *args, **kwargs):
            user = request.user
            if user.is_portal_admin and "admin" in allowed_roles:
                return view_func(request, *args, **kwargs)
            if user.role in allowed_roles:
                return view_func(request, *args, **kwargs)

            messages.error(
                request,
                "You do not have permission to access that module. Redirected to your dashboard.",
            )
            return redirect("dashboard:home")

        return _wrapped_view

    return decorator
