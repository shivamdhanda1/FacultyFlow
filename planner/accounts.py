import hashlib
import secrets
from datetime import timedelta

from django import forms
from django.conf import settings
from django.contrib import messages
from django.contrib.auth import get_user_model, login
from django.contrib.auth.decorators import login_required
from django.contrib.auth.forms import UserCreationForm
from django.contrib.auth.views import PasswordChangeView
from django.contrib.messages.views import SuccessMessageMixin
from django.db import IntegrityError, transaction
from django.http import HttpResponseForbidden
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse_lazy
from django.utils import timezone
from django.views.decorators.cache import never_cache
from django.views.decorators.debug import sensitive_post_parameters
from django.views.decorators.http import require_http_methods

from .models import StaffInvitation


User = get_user_model()


class ProfileForm(forms.ModelForm):
    class Meta:
        model = User
        fields = ["first_name", "last_name", "email"]
        widgets = {
            "first_name": forms.TextInput(attrs={"autocomplete": "given-name"}),
            "last_name": forms.TextInput(attrs={"autocomplete": "family-name"}),
            "email": forms.EmailInput(attrs={"autocomplete": "email"}),
        }


class SignupForm(UserCreationForm):
    invite_code = forms.CharField(
        max_length=64, label="Invitation code",
        widget=forms.TextInput(attrs={"autocomplete": "off", "spellcheck": "false"}),
    )
    field_order = ["invite_code", "username", "email", "password1", "password2"]

    class Meta(UserCreationForm.Meta):
        fields = ["username", "email"]
        widgets = {
            "username": forms.TextInput(attrs={"autocomplete": "username"}),
            "email": forms.EmailInput(attrs={"autocomplete": "email"}),
        }


def can_invite(user):
    return user.is_staff and (user.is_superuser or user.get_username() == settings.WORKSPACE_OWNER_USERNAME)


def digest_code(code):
    return hashlib.sha256(code.encode("utf-8")).hexdigest()


@login_required
@never_cache
@require_http_methods(["GET", "POST"])
def profile(request):
    form = ProfileForm(request.POST if request.method == "POST" else None, instance=request.user)
    if request.method == "POST" and form.is_valid():
        if form.changed_data:
            form.save(commit=False).save(update_fields=form.changed_data)
        messages.success(request, "Profile updated.")
        return redirect("profile")
    return render(request, "planner/pages/profile.html", {
        "form": form, "can_invite": can_invite(request.user),
        "page_title": "Profile", "active_page": "profile",
    })


class AccountPasswordChangeView(SuccessMessageMixin, PasswordChangeView):
    template_name = "planner/pages/password_change.html"
    success_url = reverse_lazy("profile")
    success_message = "Password changed."
    extra_context = {"page_title": "Change password", "active_page": "profile"}

    @transaction.atomic
    def post(self, request, *args, **kwargs):
        # Recheck the old password against the locked row if two changes arrive together.
        request.user = get_object_or_404(User.objects.select_for_update(), pk=request.user.pk)
        return super().post(request, *args, **kwargs)


@login_required
@never_cache
@require_http_methods(["GET", "POST"])
def invite(request):
    if not can_invite(request.user):
        return HttpResponseForbidden("Only the workspace owner can create invitations.")
    code = None
    if request.method == "POST":
        code = secrets.token_urlsafe(24)
        StaffInvitation.objects.create(
            code_digest=digest_code(code), created_by=request.user,
            expires_at=timezone.now() + timedelta(hours=24),
        )
    return render(request, "planner/pages/staff_invite.html", {
        "code": code, "page_title": "Invite a user", "active_page": "profile",
    })


@sensitive_post_parameters("password1", "password2", "invite_code")
@never_cache
@require_http_methods(["GET", "POST"])
def signup(request):
    if request.user.is_authenticated:
        return redirect("profile")
    form = SignupForm(request.POST if request.method == "POST" else None)
    if request.method == "POST" and form.is_valid():
        try:
            with transaction.atomic():
                now = timezone.now()
                claimed = StaffInvitation.objects.filter(
                    code_digest=digest_code(form.cleaned_data["invite_code"]),
                    used_at__isnull=True, expires_at__gt=now,
                ).update(used_at=now)
                if claimed:
                    user = form.save(commit=False)
                    user.is_staff = True
                    user.save()
        except IntegrityError:
            form.add_error("username", "This username is already in use.")
        else:
            if claimed:
                login(request, user)
                messages.success(request, "Your account is ready.")
                return redirect("profile")
            form.add_error("invite_code", "Use a valid, unused invitation code.")
    return render(request, "planner/signup.html", {"form": form})
