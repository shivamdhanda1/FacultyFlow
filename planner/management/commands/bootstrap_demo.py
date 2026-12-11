import os

from django.conf import settings
from django.contrib.auth import get_user_model
from django.contrib.auth.hashers import make_password
from django.core.management import call_command
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction


class Command(BaseCommand):
    help = "Create the first demo staff account and sample schedule on free hosting."

    @transaction.atomic
    def handle(self, *args, **options):
        users = get_user_model().objects
        if users.filter(is_active=True, is_staff=True).exists():
            return

        password = os.getenv("DJANGO_BOOTSTRAP_PASSWORD", "")
        if len(password) < 16:
            raise CommandError("Set DJANGO_BOOTSTRAP_PASSWORD to a secret of at least 16 characters.")

        user, created = users.get_or_create(
            username=settings.WORKSPACE_OWNER_USERNAME,
            defaults={"is_staff": True, "password": make_password(password)},
        )
        if not user.is_active or not user.is_staff:
            raise CommandError("The demo username is already reserved by an inactive or non-staff account.")
        if created:
            call_command("seed_demo")
            self.stdout.write("Demo staff account created.")
