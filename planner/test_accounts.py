from datetime import timedelta

from django.conf import settings
from django.contrib.auth import get_user_model
from django.test import Client, TestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from .models import StaffInvitation


User = get_user_model()
OLD_PASSWORD = "Old-maple-keys-52"
NEW_PASSWORD = "New-bamboo-cards-64"


@override_settings(REQUIRE_LOGIN=True)
class AccountTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.owner = User.objects.create_user(
            username=settings.WORKSPACE_OWNER_USERNAME, password=OLD_PASSWORD, is_staff=True,
        )
        cls.staff = User.objects.create_user(
            username="instructor", password=OLD_PASSWORD, is_staff=True,
        )

    def test_profile_requires_login_and_only_updates_the_owner_of_the_session(self):
        self.assertEqual(self.client.get(reverse("profile")).status_code, 302)
        self.client.force_login(self.staff)
        response = self.client.post(reverse("profile"), {
            "first_name": "Maya", "last_name": "Shah", "email": "user@example.com",
            "username": "changed", "is_superuser": "true", "id": self.owner.pk,
        }, follow=True)
        self.assertContains(response, "Profile updated.")
        self.staff.refresh_from_db()
        self.owner.refresh_from_db()
        self.assertEqual(self.staff.get_full_name(), "Maya Shah")
        self.assertEqual(self.staff.email, "user@example.com")
        self.assertEqual(self.staff.username, "instructor")
        self.assertFalse(self.staff.is_superuser)
        self.assertFalse(self.owner.first_name)

    def test_password_change_validates_then_keeps_only_the_current_session(self):
        self.client.force_login(self.staff)
        existing_session = Client()
        existing_session.force_login(self.staff)
        change_url = reverse("password_change")
        bad_current = self.client.post(change_url, {
            "old_password": "incorrect", "new_password1": NEW_PASSWORD, "new_password2": NEW_PASSWORD,
        })
        self.assertIn("old_password", bad_current.context["form"].errors)
        weak = self.client.post(change_url, {
            "old_password": OLD_PASSWORD, "new_password1": "1234", "new_password2": "1234",
        })
        self.assertIn("new_password2", weak.context["form"].errors)
        response = self.client.post(change_url, {
            "old_password": OLD_PASSWORD, "new_password1": NEW_PASSWORD, "new_password2": NEW_PASSWORD,
        }, follow=True)
        self.assertContains(response, "Password changed.")
        self.assertEqual(existing_session.get(reverse("profile")).status_code, 302)
        self.assertFalse(Client().login(username=self.staff.username, password=OLD_PASSWORD))
        self.assertTrue(Client().login(username=self.staff.username, password=NEW_PASSWORD))

    def test_owner_can_invite_a_new_staff_user_once(self):
        self.client.force_login(self.staff)
        self.assertEqual(self.client.post(reverse("staff_invite")).status_code, 403)
        self.client.force_login(self.owner)
        issued = self.client.post(reverse("staff_invite"))
        code = issued.context["code"]
        invitation = StaffInvitation.objects.get()
        self.assertNotEqual(invitation.code_digest, code)
        signup_data = {"invite_code": code, "password1": NEW_PASSWORD, "password2": NEW_PASSWORD}
        newcomer = Client()
        self.assertContains(newcomer.get(reverse("signup")), "Create an account")
        accepted = newcomer.post(reverse("signup"), {**signup_data, "username": "new-instructor"}, follow=True)
        self.assertContains(accepted, "Your account is ready.")
        self.assertTrue(User.objects.get(username="new-instructor").is_staff)
        self.assertEqual(newcomer.post(reverse("staff_invite")).status_code, 403)
        replay = Client().post(reverse("signup"), {**signup_data, "username": "second-instructor"})
        self.assertIn("invite_code", replay.context["form"].errors)
        self.assertFalse(User.objects.filter(username="second-instructor").exists())

    def test_expired_codes_and_posts_without_csrf_are_rejected(self):
        self.client.force_login(self.owner)
        code = self.client.post(reverse("staff_invite")).context["code"]
        StaffInvitation.objects.update(expires_at=timezone.now() - timedelta(seconds=1))
        signup_data = {
            "invite_code": code, "username": "late-instructor",
            "password1": NEW_PASSWORD, "password2": NEW_PASSWORD,
        }
        response = Client().post(reverse("signup"), signup_data)
        self.assertIn("invite_code", response.context["form"].errors)
        self.assertFalse(User.objects.filter(username="late-instructor").exists())
        csrf_client = Client(enforce_csrf_checks=True)
        self.assertEqual(csrf_client.post(reverse("signup"), signup_data).status_code, 403)
        csrf_client.force_login(self.owner)
        for route in ["profile", "password_change", "staff_invite"]:
            self.assertEqual(csrf_client.post(reverse(route)).status_code, 403)
