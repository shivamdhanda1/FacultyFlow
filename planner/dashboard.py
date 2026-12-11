from collections import defaultdict
from datetime import timedelta

from django.shortcuts import render
from django.utils import timezone

from .models import Allocation, Course, WEEKDAYS
from .services import faculty_workloads


def dashboard(request):
    today = timezone.localdate()
    default_day = today.weekday() if today.weekday() < 5 else 0
    day_param = request.GET.get("day", "")
    selected_day = int(day_param) if day_param in {"0", "1", "2", "3", "4"} else default_day
    monday = today - timedelta(days=today.weekday())
    if today.weekday() >= 5:
        monday += timedelta(weeks=1)
    days = [
        {"number": number, "name": name, "date": monday + timedelta(days=number)}
        for number, name in WEEKDAYS
    ]
    allocations = list(Allocation.objects.select_related("course", "faculty", "room"))
    workloads = faculty_workloads()
    totals = defaultdict(lambda: {"hours": 0, "capacity": 0})
    for entry in workloads:
        dept = totals[entry["faculty"].department]
        dept["hours"] += entry["hours"]
        dept["capacity"] += entry["capacity"]
    departments = []
    for department, total in totals.items():
        percent = round(total["hours"] / total["capacity"] * 100) if total["capacity"] else 0
        departments.append({"name": department, "percent": percent, "bar_width": min(percent, 100)})
    departments.sort(key=lambda entry: (-entry["percent"], entry["name"]))
    faculty_count = len(workloads)
    course_count = Course.objects.count()
    hours = sum(item.hours for item in allocations)
    dept_count = len(departments)
    assigned_courses = len({item.course_id for item in allocations})
    faculty_stats = f"{dept_count} department" + ("s" if dept_count != 1 else "")
    metrics = [
        ("users", "sage", "Faculty members", faculty_count, "", faculty_stats),
        ("book", "violet", "Courses", course_count, "", f"{assigned_courses} with allocations"),
        ("calendar", "sand", "Weekly sessions", len(allocations), "", "Monday to Friday"),
        ("clock", "blue", "Teaching hours", f"{hours:.1f}".removesuffix(".0"), "h", "Scheduled per week"),
    ]
    sessions = [item for item in allocations if item.weekday == selected_day]
    return render(request, "planner/dashboard.html", {
        "active_page": "dashboard", "page_title": "Overview", "metrics": metrics,
        "days": days, "selected_day": selected_day, "selected_date": days[selected_day]["date"],
        "sessions": sessions, "departments": departments[:4], "department_count": dept_count,
    })


def guide(request):
    return render(request, "planner/guide.html", {"active_page": "guide", "page_title": "Workspace guide"})
