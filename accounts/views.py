import logging

from django.contrib import messages
from django.contrib.auth import login, logout
from django.shortcuts import redirect, render
from django.views.decorators.http import require_POST

from .forms import PortalLoginForm, PortalRegistrationForm

logger = logging.getLogger("academia_portal")


def register_view(request):
    """Register a new Student or Company account and create its corresponding profile."""
    if request.user.is_authenticated:
        return redirect("dashboard:home")

    if request.method == "POST":
        form = PortalRegistrationForm(request.POST)
        if form.is_valid():
            user = form.save()
            login(request, user)
            logger.info("New %s account registered: %s", user.role, user.username)
            messages.success(
                request,
                f"Welcome to SkillBridge, {user.full_name}! Your {user.get_role_display()} account is ready.",
            )
            if user.is_student:
                return redirect("profiles:edit_student_profile")
            if user.is_company:
                return redirect("profiles:edit_company_profile")
            return redirect("dashboard:home")
        messages.error(request, "Please correct the highlighted errors below.")
    else:
        initial_role = request.GET.get("role", "student")
        if initial_role not in ("student", "company"):
            initial_role = "student"
        form = PortalRegistrationForm(initial={"role": initial_role})

    return render(request, "accounts/register.html", {"form": form})


def login_view(request):
    """Authenticate a Student, Company, or Admin user using username or email."""
    if request.user.is_authenticated:
        return redirect("dashboard:home")

    if request.method == "POST":
        form = PortalLoginForm(request, data=request.POST)
        if form.is_valid():
            user = form.get_user()
            login(request, user)
            logger.info("User logged in: %s (%s)", user.username, user.role)
            messages.success(request, f"Welcome back, {user.full_name}!")
            next_url = request.POST.get("next") or request.GET.get("next")
            if next_url:
                return redirect(next_url)
            return redirect("dashboard:home")
        messages.error(request, "Invalid username/email or password.")
    else:
        form = PortalLoginForm(request)

    return render(
        request,
        "accounts/login.html",
        {"form": form, "next": request.GET.get("next", "")},
    )


@require_POST
def logout_view(request):
    """Log out the current user safely via POST."""
    logout(request)
    messages.info(request, "You have been signed out securely.")
    return redirect("dashboard:landing")
