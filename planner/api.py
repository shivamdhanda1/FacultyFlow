"""Version-one JSON endpoints for the planning workspace."""
import json

from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.forms.models import model_to_dict
from django.http import HttpResponse, JsonResponse
from django.urls import reverse
from django.views.decorators.http import require_GET, require_http_methods

from .forms import AllocationForm, CourseForm, FacultyForm, RoomForm
from .models import Allocation
from .services import faculty_workloads


CATALOG = {"faculty": FacultyForm, "courses": CourseForm, "rooms": RoomForm}


def error(message, status):
    return JsonResponse({"error": message}, status=status)


def parse_body(request, fields):
    if request.content_type != "application/json":
        return None, error("Send an application/json object.", 415)
    try:
        body = json.loads(request.body)
    except (ValueError, UnicodeDecodeError):
        return None, error("Invalid JSON.", 400)
    if not isinstance(body, dict) or set(body) - set(fields):
        return None, error("Expected an object containing only documented fields.", 400)
    if any(isinstance(v, (list, dict, bool)) for v in body.values()):
        return None, error("Field values must be scalar strings or numbers.", 400)
    return {key: str(value) if isinstance(value, (int, float)) else value for key, value in body.items()}, None


def meeting_data(item):
    return {
        "id": item.pk, "course": item.course_id, "course_code": item.course.code,
        "course_title": item.course.title, "color": item.course.color,
        "faculty": item.faculty_id, "faculty_name": item.faculty.name,
        "room": item.room_id, "room_name": item.room.name, "group": item.group,
        "weekday": item.weekday, "start_time": item.start_time.strftime("%H:%M"),
        "end_time": item.end_time.strftime("%H:%M"), "edit_url": reverse("allocation_edit", args=[item.pk]),
    }


def save(form, serialize, created):
    if not form.is_valid():
        return JsonResponse({"errors": form.errors.get_json_data()}, status=422)
    try:
        with transaction.atomic():
            item = form.save()
    except ValidationError as exc:
        return JsonResponse({"errors": exc.message_dict if hasattr(exc, "message_dict") else exc.messages}, status=409)
    except IntegrityError:
        return error("A conflicting record already exists.", 409)
    return JsonResponse(serialize(item), status=201 if created else 200)


@require_GET
def index(request):
    names = [*CATALOG, "allocations", "timetable", "workloads"]
    return JsonResponse({"version": 1, "endpoints": {n: reverse("api_" + n) for n in names}})


@require_http_methods(["GET", "POST"])
def resource(request, kind):
    form_type = CATALOG[kind]
    if request.method == "GET":
        rows = form_type._meta.model.objects.values("id", *form_type._meta.fields)
        return JsonResponse({"results": list(rows)})
    data, invalid = parse_body(request, form_type._meta.fields)
    if invalid:
        return invalid
    return save(form_type(data), lambda obj: {"id": obj.pk, **model_to_dict(obj, fields=form_type._meta.fields)}, True)


@require_GET
def timetable(request):
    rows = Allocation.objects.select_related("course", "faculty", "room")
    day = request.GET.get("day")
    if day is not None:
        if day not in {"0", "1", "2", "3", "4"}:
            return error("day must be 0 (Monday) through 4 (Friday).", 400)
        rows = rows.filter(weekday=int(day))
    return JsonResponse({"results": [meeting_data(row) for row in rows]})


@require_GET
def workloads(request):
    items = faculty_workloads()
    return JsonResponse({"results": [{**item, "faculty": item["faculty"].pk, "name": item["faculty"].name} for item in items]})


@require_http_methods(["GET", "POST"])
def allocations(request):
    if request.method == "GET":
        return timetable(request)
    data, invalid = parse_body(request, AllocationForm._meta.fields)
    if invalid:
        return invalid
    return save(AllocationForm(data), meeting_data, True)


@require_http_methods(["GET", "PATCH", "DELETE"])
def allocation(request, pk):
    with transaction.atomic():
        query = Allocation.objects.all()
        if request.method != "GET":
            query = query.select_for_update()
        item = query.filter(pk=pk).first()
        if item is None:
            return error("Allocation not found.", 404)
        if request.method == "GET":
            return JsonResponse(meeting_data(item))
        if request.method == "DELETE":
            item.delete()
            return HttpResponse(status=204)
        data, invalid = parse_body(request, AllocationForm._meta.fields)
        if invalid:
            return invalid
        values = model_to_dict(item, fields=AllocationForm._meta.fields)
        return save(AllocationForm(values | data, instance=item), meeting_data, False)
