from django.contrib.auth import get_user_model
from django.test import Client, TestCase, override_settings
from django.urls import reverse

from .models import Allocation, Course, Faculty, Room


@override_settings(REQUIRE_LOGIN=True)
class PlanningApiTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        users = get_user_model()
        cls.staff = users.objects.create_user(username="planner", is_staff=True)
        cls.reader = users.objects.create_user(username="reader")
        cls.faculty = Faculty.objects.create(name="Mira Lane", department="Design", weekly_capacity=2)
        cls.course = Course.objects.create(code="DS102", title="Design Studio", department="Design")
        cls.room = Room.objects.create(name="Studio A", seats=20)

    def setUp(self):
        self.client.force_login(self.staff)

    def meeting_values(self, **changes):
        return {
            "course": self.course.pk, "faculty": self.faculty.pk, "room": self.room.pk,
            "group": "Design 1", "weekday": 0, "start_time": "09:00", "end_time": "10:30",
            **changes,
        }

    def create_meeting(self, **changes):
        response = self.client.post(
            reverse("api_allocations"), self.meeting_values(**changes), content_type="application/json",
        )
        self.assertEqual(response.status_code, 201, response.content)
        return response.json()

    def test_workspace_requires_staff_sign_in(self):
        anonymous = Client()
        response = anonymous.get(reverse("api_index"))
        self.assertEqual(response.status_code, 401)
        self.assertIn("error", response.json())
        self.assertRedirects(
            anonymous.get(reverse("faculty")), reverse("login") + "?next=" + reverse("faculty"),
            fetch_redirect_response=False,
        )
        anonymous.force_login(self.reader)
        self.assertEqual(anonymous.get(reverse("api_index")).status_code, 403)
        self.assertEqual(anonymous.get(reverse("faculty")).status_code, 403)
        endpoints = self.client.get(reverse("api_index")).json()["endpoints"]
        for name in ("courses", "faculty", "rooms", "allocations", "timetable", "workloads"):
            self.assertEqual(endpoints[name], reverse("api_" + name))
            self.assertEqual(self.client.get(endpoints[name]).status_code, 200)

    def test_csrf_is_required_for_session_writes(self):
        client = Client(enforce_csrf_checks=True)
        client.force_login(self.staff)
        collection = reverse("api_allocations")
        response = client.post(collection, self.meeting_values(), content_type="application/json")
        self.assertEqual(response.status_code, 403)
        self.assertFalse(Allocation.objects.exists())

        client.get(reverse("allocation_add"))
        csrf_header = {"HTTP_X_CSRFTOKEN": client.cookies["csrftoken"].value}
        response = client.post(collection, self.meeting_values(), content_type="application/json", **csrf_header)
        self.assertEqual(response.status_code, 201)
        detail = reverse("api_allocation", args=[response.json()["id"]])
        self.assertEqual(client.patch(detail, {"group": "Updated"}, content_type="application/json").status_code, 403)
        self.assertEqual(client.delete(detail).status_code, 403)
        self.assertEqual(Allocation.objects.get().group, "Design 1")
        self.assertEqual(client.delete(detail, **csrf_header).status_code, 204)

    def test_catalog_creation_and_validation(self):
        entries = [
            ("faculty", {"name": "Kai West", "department": "Computing", "weekly_capacity": 12}),
            ("courses", {"code": "cs205", "title": "Networks", "department": "Computing", "color": "blue"}),
            ("rooms", {"name": "Lab 4", "seats": 25}),
        ]
        for kind, payload in entries:
            with self.subTest(kind=kind):
                url = reverse("api_" + kind)
                response = self.client.post(url, payload, content_type="application/json")
                self.assertEqual(response.status_code, 201, response.content)
                result = response.json()
                self.assertIn(result, self.client.get(url).json()["results"])
                if kind == "courses":
                    self.assertEqual(result["code"], "CS205")
        response = self.client.post(reverse("api_rooms"), {"name": "Studio A", "seats": 30},
                                    content_type="application/json")
        self.assertEqual(response.status_code, 422)
        self.assertIn("name", response.json()["errors"])
        response = self.client.post(reverse("api_faculty"), {"name": "Ana", "department": "Math", "weekly_capacity": 0},
                                    content_type="application/json")
        self.assertEqual(response.status_code, 422)
        self.assertIn("weekly_capacity", response.json()["errors"])

    def test_allocation_crud_preserves_fields_in_partial_updates(self):
        meeting = self.create_meeting()
        detail = reverse("api_allocation", args=[meeting["id"]])
        self.assertEqual(self.client.get(detail).json(), meeting)
        self.assertEqual(meeting["course_title"], self.course.title)
        self.assertEqual(meeting["room_name"], self.room.name)
        response = self.client.patch(detail, {"group": "Design 2", "weekday": 3}, content_type="application/json")
        self.assertEqual(response.status_code, 200, response.content)
        self.assertEqual(response.json(), meeting | {"group": "Design 2", "weekday": 3})
        self.assertEqual(self.client.get(reverse("api_allocations")).json()["results"], [response.json()])
        self.assertEqual(self.client.delete(detail).status_code, 204)
        self.assertEqual(self.client.get(detail).status_code, 404)
        self.assertEqual(self.client.delete(detail).status_code, 404)

    def test_conflicting_create_and_update_preserve_the_timetable(self):
        self.create_meeting()
        other = self.create_meeting(weekday=1)
        response = self.client.post(reverse("api_allocations"), self.meeting_values(start_time="08:30", end_time="09:30"),
                                    content_type="application/json")
        self.assertEqual(response.status_code, 422)
        self.assertEqual(set(response.json()["errors"]), {"faculty", "room", "group"})
        detail = reverse("api_allocation", args=[other["id"]])
        response = self.client.patch(detail, {"weekday": 0}, content_type="application/json")
        self.assertEqual(response.status_code, 422)
        self.assertEqual(self.client.get(detail).json(), other)
        self.assertEqual(Allocation.objects.count(), 2)

    def test_timetable_weekday_filter_validates_the_day(self):
        monday = self.create_meeting()
        friday = self.create_meeting(weekday=4)
        timetable = reverse("api_timetable")
        self.assertEqual(self.client.get(timetable).json()["results"], [monday, friday])
        self.assertEqual(self.client.get(timetable, {"day": "4"}).json()["results"], [friday])
        self.assertEqual(self.client.get(timetable, {"day": "1"}).json()["results"], [])
        self.assertEqual(self.client.get(timetable, {"day": "5"}).status_code, 400)

    def test_workloads_reflect_creation_edits_and_removal(self):
        def assert_workload(hours, percent, status):
            row = self.client.get(reverse("api_workloads")).json()["results"][0]
            self.assertEqual(row["faculty"], self.faculty.pk)
            self.assertEqual((row["hours"], row["percent"], row["status"]), (hours, percent, status))

        assert_workload(0, 0, "Unassigned")
        meeting = self.create_meeting()
        assert_workload(1.5, 75, "Balanced")
        detail = reverse("api_allocation", args=[meeting["id"]])
        self.assertEqual(self.client.patch(detail, {"end_time": "12:00"}, content_type="application/json").status_code, 200)
        assert_workload(3, 150, "Over capacity")
        self.assertEqual(self.client.delete(detail).status_code, 204)
        assert_workload(0, 0, "Unassigned")

    def test_request_body_errors_do_not_write(self):
        url = reverse("api_allocations")
        invalid = [
            ("invalid JSON", "application/json", 400),
            ({"weekday": [1, 2]}, "application/json", 400),
            ({"extra": "field"}, "application/json", 400),
            ("weekday=2", "application/x-www-form-urlencoded", 415),
            ({"course": 2000}, "application/json", 422),
            (self.meeting_values(start_time=900), "application/json", 422),
        ]
        for body, content_type, status in invalid:
            with self.subTest(body=body):
                response = self.client.post(url, body, content_type=content_type)
                self.assertEqual(response.status_code, status, response.content)
        self.assertFalse(Allocation.objects.exists())
