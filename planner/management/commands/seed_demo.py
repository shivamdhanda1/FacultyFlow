from datetime import time

from django.core.management.base import BaseCommand
from django.db import transaction

from planner.models import Allocation, Course, Faculty, Room


FACULTY = [
    ("Dr. Maya Patel", "Computer Science", 10),
    ("Prof. Adrian Cole", "Computer Science", 8),
    ("Dr. Sofia Chen", "Mathematics", 6),
    ("Dr. Ravi Menon", "Electronics", 8),
    ("Prof. Elena Ruiz", "Design", 8),
    ("Dr. Noah Brooks", "Computer Science", 10),
    ("Dr. Aisha Khan", "Mathematics", 8),
    ("Prof. Theo Morgan", "Design", 8),
]
COURSES = [
    ("CS201", "Data Structures", "Computer Science", "blue"),
    ("CS204", "Database Systems", "Computer Science", "teal"),
    ("MA201", "Applied Mathematics", "Mathematics", "amber"),
    ("EC202", "Digital Electronics", "Electronics", "purple"),
    ("DS201", "Interaction Design", "Design", "rose"),
    ("CS302", "Machine Learning", "Computer Science", "navy"),
    ("MA102", "Linear Algebra", "Mathematics", "purple"),
    ("DS102", "Design Foundations", "Design", "amber"),
    ("CS101", "Programming Fundamentals", "Computer Science", "teal"),
    ("EC301", "Embedded Systems", "Electronics", "blue"),
]
ROOMS = [
    ("Hall A101", 60), ("Hall B204", 45), ("Lab C102", 32), ("Studio D201", 28),
    ("Hall B105", 48), ("Lab E101", 30),
]
# Each row is a distinct recurring weekly meeting.
# Fields: weekday, start, end, course code, instructor index, room index, cohort.
MEETINGS = [
    (0, "09:00", "10:30", "CS201", 0, 0, "CS 2A"),
    (0, "10:00", "11:30", "DS102", 7, 3, "DS 1A"),
    (0, "10:30", "12:00", "CS204", 1, 2, "CS 2A"),
    (0, "11:00", "12:30", "MA201", 2, 1, "MA 2A"),
    (0, "13:00", "14:30", "EC202", 3, 5, "EC 2A"),
    (0, "14:30", "16:00", "CS302", 5, 0, "CS 3A"),
    (1, "08:30", "10:00", "MA102", 6, 1, "MA 1A"),
    (1, "09:00", "10:30", "CS201", 0, 0, "CS 2B"),
    (1, "10:30", "12:30", "CS204", 1, 2, "CS 2B"),
    (1, "11:00", "12:30", "MA201", 2, 4, "MA 2B"),
    (1, "13:00", "15:00", "DS201", 4, 3, "DS 2A"),
    (1, "15:00", "16:30", "EC301", 3, 5, "EC 3A"),
    (2, "09:00", "10:30", "CS201", 0, 0, "CS 2A"),
    (2, "10:30", "12:00", "CS204", 1, 2, "CS 2A"),
    (2, "13:00", "14:30", "MA201", 2, 1, "MA 2A"),
    (2, "14:30", "16:00", "DS201", 4, 3, "DS 2A"),
    (3, "09:00", "10:30", "CS101", 0, 0, "CS 1A"),
    (3, "10:30", "12:00", "MA201", 2, 1, "MA 2B"),
    (3, "11:00", "12:30", "DS102", 7, 3, "DS 1A"),
    (3, "13:00", "14:30", "CS204", 1, 2, "CS 2B"),
    (3, "14:00", "15:30", "EC202", 3, 5, "EC 2A"),
    (3, "15:30", "17:00", "CS302", 5, 0, "CS 3B"),
    (4, "09:00", "10:30", "MA201", 2, 1, "MA 2A"),
    (4, "10:00", "11:30", "CS101", 0, 2, "CS 1B"),
    (4, "11:30", "13:00", "CS204", 1, 2, "CS 2A"),
    (4, "13:00", "14:30", "MA102", 6, 1, "MA 1A"),
    (4, "14:30", "16:00", "EC301", 3, 5, "EC 3A"),
    (4, "15:00", "16:30", "DS201", 4, 3, "DS 2B"),
]


class Command(BaseCommand):
    help = "Populate an empty workspace with a sample academic timetable."

    @transaction.atomic
    def handle(self, *args, **options):
        if any(model.objects.exists() for model in (Faculty, Course, Room, Allocation)):
            self.stdout.write("The workspace already contains records. Existing data was preserved.")
            return
        faculty = [Faculty.objects.create(name=name, department=dept, weekly_capacity=cap) for name, dept, cap in FACULTY]
        courses = {code: Course.objects.create(code=code, title=title, department=dept, color=color) for code, title, dept, color in COURSES}
        rooms = [Room.objects.create(name=name, seats=seats) for name, seats in ROOMS]
        for day, start, end, code, teacher, room, group in MEETINGS:
            Allocation.objects.create(
                course=courses[code], faculty=faculty[teacher], room=rooms[room], group=group,
                weekday=day, start_time=time.fromisoformat(start), end_time=time.fromisoformat(end),
            )
        self.stdout.write(self.style.SUCCESS(
            f"Created {len(faculty)} faculty, {len(courses)} courses, {len(rooms)} rooms and {len(MEETINGS)} weekly classes."
        ))
