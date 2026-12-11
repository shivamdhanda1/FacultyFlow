from django.conf import settings
from django.contrib.auth.forms import AuthenticationForm
from django.contrib.auth.views import redirect_to_login
from django.core.exceptions import ValidationError
from django.db import DatabaseError, connection
from django.http import HttpResponseForbidden, JsonResponse
from django.urls import reverse


class StaffLoginForm(AuthenticationForm):
    def confirm_login_allowed(self, user):
        super().confirm_login_allowed(user)
        if not user.is_staff:
            raise ValidationError("This workspace requires a staff account.")


class StaffWorkspaceMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        if settings.REQUIRE_LOGIN and request.path not in (settings.LOGIN_URL, "/healthz/", reverse("signup")):
            staff = request.user.is_authenticated and request.user.is_active and request.user.is_staff
            if not staff:
                if request.path.startswith("/api/"):
                    return JsonResponse({"error": "Staff sign-in required."}, status=403 if request.user.is_authenticated else 401)
                if request.user.is_authenticated:
                    return HttpResponseForbidden("Staff account required.")
                return redirect_to_login(request.get_full_path(), settings.LOGIN_URL)
        return self.get_response(request)


def health(request):
    try:
        with connection.cursor() as cursor:
            cursor.execute("SELECT 1")
    except DatabaseError:
        return JsonResponse({"status": "unavailable"}, status=503)
    return JsonResponse({"status": "ok"})
