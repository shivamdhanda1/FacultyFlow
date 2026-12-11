from django.contrib.auth.views import LoginView, LogoutView
from django.urls import path

from . import accounts
from .access import StaffLoginForm


urlpatterns = [
    path("login/", LoginView.as_view(
        template_name="planner/login.html", authentication_form=StaffLoginForm,
    ), name="login"),
    path("logout/", LogoutView.as_view(), name="logout"),
    path("signup/", accounts.signup, name="signup"),
    path("profile/", accounts.profile, name="profile"),
    path("password/change/", accounts.AccountPasswordChangeView.as_view(), name="password_change"),
    path("invitations/new/", accounts.invite, name="staff_invite"),
]
