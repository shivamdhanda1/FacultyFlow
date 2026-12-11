from datetime import time

from django.db.models import Prefetch, Q

from .models import Allocation, DAY_END, DAY_START, Faculty, minutes


def faculty_workloads():
    """Count recurring teaching hours once per meeting, preserving fractional hours."""
    workloads = []
    meetings = Allocation.objects.only("faculty_id", "start_time", "end_time").order_by()
    for faculty in Faculty.objects.prefetch_related(Prefetch("allocations", queryset=meetings, to_attr="meetings")):
        total_minutes = sum(minutes(item.end_time) - minutes(item.start_time) for item in faculty.meetings)
        percent = round(total_minutes * 100 / (faculty.weekly_capacity * 60))
        if not total_minutes:
            status = "Unassigned"
        elif total_minutes > faculty.weekly_capacity * 60:
            status = "Over capacity"
        elif total_minutes >= faculty.weekly_capacity * 60 * 0.85:
            status = "Near capacity"
        else:
            status = "Balanced"
        workloads.append({
            "faculty": faculty, "hours": total_minutes / 60, "capacity": faculty.weekly_capacity,
            "percent": percent, "status": status,
        })
    return workloads


def suggest_slot(course, faculty, room, group, duration_minutes=60, weekday=None, exclude_pk=None):
    """Find the earliest opening for all three resources on the requested day(s)."""
    if not isinstance(duration_minutes, int) or not 0 < duration_minutes <= minutes(DAY_END) - minutes(DAY_START):
        return None
    if weekday is not None and weekday not in range(5):
        return None
    days = range(5) if weekday is None else [weekday]
    group = " ".join(group.split())
    busy = Allocation.objects.filter(weekday__in=days).filter(
        Q(faculty=faculty) | Q(room=room) | Q(group__iexact=group),
    ).exclude(pk=exclude_pk).order_by("weekday", "start_time")
    blocked = {day: [] for day in days}
    for day, start, end in busy.values_list("weekday", "start_time", "end_time"):
        blocked[day].append((minutes(start), minutes(end)))
    for day in days:
        candidate = minutes(DAY_START)
        for start, end in blocked[day]:
            if candidate + duration_minutes <= start:
                break
            candidate = max(candidate, end)
        if candidate + duration_minutes <= minutes(DAY_END):
            return day, time(*divmod(candidate, 60)), time(*divmod(candidate + duration_minutes, 60))
    return None
