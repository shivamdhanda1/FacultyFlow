from datetime import time
from io import StringIO

from django.core.exceptions import ValidationError
from django.core.management import call_command
from django.test import TestCase

from .forms import AllocationForm
from .models import Allocation, Course, Faculty, Room
from .services import faculty_workloads, suggest_slot


class SchedulingTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.teacher = Faculty.objects.create(name="Dr. Maya Patel", department="CS", weekly_capacity=2)
        cls.other_teacher = Faculty.objects.create(name="Sam", department="CS")
        cls.room = Room.objects.create(name="Hall A")
        cls.other_room = Room.objects.create(name="Lab B")
        cls.course = Course.objects.create(code="CS201", title="Data Structures", department="CS")

    def allocation(self, **changes):
        values = {
            "course": self.course, "faculty": self.teacher, "room": self.room, "group": "CS 2A",
            "weekday": 0, "start_time": time(9), "end_time": time(10, 30),
        }
        return Allocation(**(values | changes))

    def test_each_shared_resource_blocks_only_overlapping_times(self):
        self.allocation().save()
        separate = {"room": self.other_room, "faculty": self.other_teacher, "group": "CS 1B"}
        for field, value in (("room", self.room), ("faculty", self.teacher), ("group", "cs   2a")):
            with self.subTest(field=field), self.assertRaises(ValidationError) as error:
                self.allocation(**(separate | {field: value})).save()
            self.assertEqual(set(error.exception.message_dict), {field})
        self.allocation(**separate).save()
        self.allocation(start_time=time(10, 30), end_time=time(11)).save()
        self.allocation(weekday=1).save()
        self.assertEqual(Allocation.objects.count(), 4)

    def test_allocation_can_move_and_excludes_itself_from_conflicts(self):
        meeting = self.allocation()
        meeting.save()
        meeting.group = "CS 2B"
        meeting.save()
        meeting.weekday = 1
        meeting.save()
        self.allocation().save()
        meeting.weekday = 0
        with self.assertRaises(ValidationError):
            meeting.save()
        meeting.refresh_from_db()
        self.assertEqual(meeting.weekday, 1)

    def test_time_and_day_validation(self):
        for changes in (
            {"start_time": time(7, 59)}, {"end_time": time(18, 1)},
            {"end_time": time(9)}, {"end_time": time(8, 59)}, {"weekday": 5},
            {"start_time": time(9, 0, 30)}, {"group": "  "},
        ):
            with self.subTest(changes=changes), self.assertRaises(ValidationError):
                self.allocation(**changes).save()

    def test_form_reports_conflicts_before_save(self):
        self.allocation().save()
        form = AllocationForm(data={
            "course": self.course.pk, "faculty": self.teacher.pk, "room": self.room.pk, "group": "CS 2A",
            "weekday": 0, "start_time": "08:45", "end_time": "09:15",
        })
        self.assertFalse(form.is_valid())
        self.assertEqual(set(form.errors), {"faculty", "room", "group"})

    def test_workload_accounts_for_partial_hours_and_flags_excess(self):
        self.allocation().save()
        rows = {row["faculty"].pk: row for row in faculty_workloads()}
        self.assertEqual(rows[self.teacher.pk]["hours"], 1.5)
        self.assertEqual(rows[self.teacher.pk]["percent"], 75)
        self.assertEqual(rows[self.other_teacher.pk]["status"], "Unassigned")
        self.allocation(weekday=2, end_time=time(9, 30)).save()
        self.assertEqual(faculty_workloads()[0]["status"], "Near capacity")
        self.allocation(weekday=3).save()
        self.assertEqual(faculty_workloads()[0]["status"], "Over capacity")

    def test_suggestion_fits_gap_for_all_resources(self):
        self.allocation(start_time=time(8), end_time=time(9)).save()
        self.allocation(faculty=self.other_teacher, group="OTHER", start_time=time(9), end_time=time(9, 50)).save()
        self.allocation(faculty=self.other_teacher, room=self.other_room, start_time=time(9, 50), end_time=time(10, 10)).save()
        args = (self.course, self.teacher, self.room, "cs 2a")
        self.assertEqual(suggest_slot(*args, duration_minutes=45, weekday=0), (0, time(10, 10), time(10, 55)))
        self.assertIsNone(suggest_slot(*args, duration_minutes=600, weekday=0))
        self.assertEqual(suggest_slot(*args, duration_minutes=600), (1, time(8), time(18)))


class DemoTests(TestCase):
    def test_seed_preserves_edits_on_rerun(self):
        call_command("seed_demo", stdout=StringIO())
        meetings = Allocation.objects.count()
        self.assertEqual(Allocation.objects.filter(weekday=2).count(), 4)
        self.assertEqual(meetings, 28)
        Allocation.objects.first().delete()
        call_command("seed_demo", stdout=StringIO())
        self.assertEqual(Allocation.objects.count(), meetings - 1)
