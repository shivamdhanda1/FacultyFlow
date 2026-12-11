from datetime import time

from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import connection, models, transaction
from django.db.models import F, Q


WEEKDAYS = tuple(enumerate(("Monday", "Tuesday", "Wednesday", "Thursday", "Friday")))
COLORS = [(color, color.title()) for color in ("navy", "teal", "amber", "rose", "purple", "blue")]
DAY_START = time(8)
DAY_END = time(18)


def minutes(t):
    return t.hour * 60 + t.minute


class Faculty(models.Model):
    name = models.CharField(max_length=100)
    department = models.CharField(max_length=100)
    weekly_capacity = models.PositiveSmallIntegerField(
        "weekly teaching capacity (hours)", default=16,
        validators=[MinValueValidator(1), MaxValueValidator(50)],
    )

    class Meta:
        verbose_name_plural = "faculty"
        ordering = ["name", "pk"]
        constraints = [models.CheckConstraint(condition=Q(weekly_capacity__range=(1, 50)), name="faculty_capacity_range")]

    def __str__(self):
        return self.name

    @property
    def initials(self):
        parts = self.name.split()
        if parts and parts[0].rstrip(".").lower() in {"dr", "prof", "professor", "mr", "mrs", "ms"}:
            parts = parts[1:]
        selected = parts if len(parts) < 2 else [parts[0], parts[-1]]
        return "".join(part[0].upper() for part in selected)


class Course(models.Model):
    code = models.CharField(max_length=20, unique=True)
    title = models.CharField(max_length=120)
    department = models.CharField(max_length=100)
    color = models.CharField(max_length=12, choices=COLORS, default="teal")

    class Meta:
        ordering = ["code"]

    def __str__(self):
        return f"{self.code} · {self.title}"


class Room(models.Model):
    name = models.CharField(max_length=60, unique=True)
    seats = models.PositiveSmallIntegerField(default=40, validators=[MinValueValidator(1)])

    class Meta:
        ordering = ["name"]
        constraints = [models.CheckConstraint(condition=Q(seats__gte=1), name="room_positive_seats")]

    def __str__(self):
        return self.name


class Allocation(models.Model):
    course = models.ForeignKey(Course, on_delete=models.PROTECT, related_name="allocations")
    faculty = models.ForeignKey(Faculty, on_delete=models.PROTECT, related_name="allocations")
    room = models.ForeignKey(Room, on_delete=models.PROTECT, related_name="allocations")
    weekday = models.PositiveSmallIntegerField(choices=WEEKDAYS)
    start_time = models.TimeField()
    end_time = models.TimeField()
    group = models.CharField("student group", max_length=60)

    class Meta:
        ordering = ["weekday", "start_time", "room__name", "pk"]
        indexes = [models.Index(fields=["weekday", "start_time", "end_time"], name="planner_day_time_idx")]
        constraints = [
            models.CheckConstraint(condition=Q(weekday__range=(0, 4)), name="allocation_weekday_range"),
            models.CheckConstraint(condition=Q(start_time__gte=DAY_START, end_time__lte=DAY_END) & Q(end_time__gt=F("start_time")), name="allocation_valid_hours"),
        ]

    def __str__(self):
        return f"{self.course.code} · {self.get_weekday_display()} {self.start_time:%H:%M}"

    @property
    def hours(self):
        return (minutes(self.end_time) - minutes(self.start_time)) / 60

    def clean(self):
        super().clean()
        if self.group:
            self.group = " ".join(self.group.split())
        if not self.group:
            raise ValidationError({"group": "Enter a student group."})
        if not isinstance(self.start_time, time) or not isinstance(self.end_time, time):
            return
        if self.start_time.second or self.end_time.second or self.start_time.microsecond or self.end_time.microsecond:
            raise ValidationError("Use times in whole minutes.")
        if self.start_time >= self.end_time:
            raise ValidationError({"end_time": "Choose an end time after the class starts."})
        if self.start_time < DAY_START or self.end_time > DAY_END:
            raise ValidationError("Classes must take place between 08:00 and 18:00.")
        if self.weekday not in range(5):
            return

        overlapping = Allocation.objects.filter(
            weekday=self.weekday, start_time__lt=self.end_time, end_time__gt=self.start_time,
        ).exclude(pk=self.pk)
        errors = {}
        for other_faculty, other_room, other_group in overlapping.filter(
            Q(faculty_id=self.faculty_id) | Q(room_id=self.room_id) | Q(group__iexact=self.group),
        ).values_list("faculty_id", "room_id", "group"):
            if self.faculty_id == other_faculty:
                errors["faculty"] = "This faculty member is teaching another class at this time."
            if self.room_id == other_room:
                errors["room"] = "This room is booked for another class at this time."
            if self.group.casefold() == other_group.casefold():
                errors["group"] = "This student group has another class at this time."
        if errors:
            raise ValidationError(errors)

    def save(self, *args, **kwargs):
        # Recheck availability inside the write transaction, including edits and admin saves.
        # The project uses SQLite's IMMEDIATE transactions to serialize concurrent allocations.
        with transaction.atomic():
            # Booking intervals can collide even when the affected rows do not exist yet.
            # Serialize the availability check and insert across all PostgreSQL workers.
            if connection.vendor == "postgresql":
                with connection.cursor() as cursor:
                    cursor.execute("SELECT pg_advisory_xact_lock(734609215)")
            self.full_clean()
            super().save(*args, **kwargs)


class StaffInvitation(models.Model):
    code_digest = models.CharField(max_length=64, unique=True)
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL)
    expires_at = models.DateTimeField()
    used_at = models.DateTimeField(null=True, blank=True)
