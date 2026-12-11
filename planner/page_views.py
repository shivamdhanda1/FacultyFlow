import csv
from datetime import time
from urllib.parse import urlencode

from django.contrib import messages
from django.core.exceptions import ValidationError
from django.core.paginator import Paginator
from django.db import IntegrityError, transaction
from django.db.models import Q
from django.http import HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.views.decorators.http import require_GET, require_http_methods

from .forms import AllocationForm, CourseForm, FacultyForm, RoomForm
from .models import Allocation, Course, Faculty, WEEKDAYS, minutes
from .services import faculty_workloads, suggest_slot


DIRECTORY = 'planner/pages/'


def _render(request, template, section, title, **context):
    return render(request, DIRECTORY + template, {
        'active_page': section, 'page_title': title, **context,
    })


def _departments(model):
    return model.objects.order_by('department').values_list('department', flat=True).distinct()


def _query_string(request, **changes):
    params = request.GET.copy()
    for key, value in changes.items():
        if value is None:
            params.pop(key, None)
        else:
            params[key] = value
    return params.urlencode()


def _faculty_filters(request):
    return urlencode({k: request.GET[k] for k in ('q', 'department') if request.GET.get(k)})


@require_GET
def faculty_directory(request):
    query = request.GET.get('q', '').strip()
    department = request.GET.get('department', '')
    people = [
        item for item in faculty_workloads()
        if (not department or item['faculty'].department == department)
        and (not query or query.casefold() in item['faculty'].name.casefold())
    ]
    people.sort(key=lambda person: person['faculty'].name.casefold())
    for item in people:
        item['status_class'] = {
            'Over capacity': 'critical', 'Near capacity': 'near', 'Unassigned': 'idle',
        }.get(item['status'], 'balanced')
    return _render(request, 'faculty.html', 'faculty', 'Faculty', people=people,
                   departments=_departments(Faculty), query=query, department=department,
                   filter_query=_faculty_filters(request))


def _meeting_list(request):
    query = request.GET.get('q', '').strip()
    department = request.GET.get('department', '')
    faculty = request.GET.get('faculty', '')
    day = request.GET.get('day', '')
    meetings = Allocation.objects.select_related('course', 'faculty', 'room')
    if query:
        meetings = meetings.filter(Q(course__code__icontains=query) | Q(course__title__icontains=query)
                                   | Q(faculty__name__icontains=query) | Q(group__icontains=query)
                                   | Q(room__name__icontains=query))
    if department:
        meetings = meetings.filter(course__department=department)
    if faculty.isascii() and faculty.isdigit() and len(faculty) <= 18:
        meetings = meetings.filter(faculty_id=int(faculty))
    else:
        faculty = ''
    if day in ('0', '1', '2', '3', '4'):
        meetings = meetings.filter(weekday=int(day))
    else:
        day = ''
    return meetings.order_by('weekday', 'start_time', 'course__code', 'group', 'pk'), {
        'query': query, 'department': department, 'selected_faculty': faculty,
        'selected_day': day, 'weekdays': WEEKDAYS, 'departments': _departments(Course),
        'faculty_choices': Faculty.objects.order_by('name'),
        'filtered': bool(query or department or faculty or day),
    }


@require_GET
def allocations(request):
    meetings, context = _meeting_list(request)
    page = Paginator(meetings, 12).get_page(request.GET.get('page'))
    return _render(request, 'allocations.html', 'allocations', 'Allocations',
                   page=page, page_query=_query_string(request, page=None), **context)


def _assign_columns(entries):
    """Give simultaneous classes distinct columns within each overlapping group."""
    cluster = []
    ends = []
    def size_cluster():
        for previous in cluster:
            previous['width'] = 100 / len(ends)
            previous['left'] = previous['lane'] * previous['width']

    for entry in entries:
        start = entry['start']
        if ends and max(ends) <= start:
            size_cluster()
            cluster, ends = [], []
        lane = next((i for i, end in enumerate(ends) if end <= start), len(ends))
        if lane == len(ends):
            ends.append(entry['end'])
        else:
            ends[lane] = entry['end']
        entry['lane'] = lane
        cluster.append(entry)
    size_cluster()


@require_GET
def timetable(request):
    results, context = _meeting_list(request)
    days = [{'name': name, 'entries': []} for _, name in WEEKDAYS]
    meetings = list(results)
    for meeting in meetings:
        start, end = minutes(meeting.start_time), minutes(meeting.end_time)
        days[meeting.weekday]['entries'].append({
            'meeting': meeting, 'start': start, 'end': end,
            'top': (start - 480) / 6, 'height': (end - start) / 6,
            'compact': end - start < 60, 'short': end - start < 35,
        })
    for day in days:
        _assign_columns(day['entries'])
    return _render(
        request, 'timetable.html', 'timetable', 'Timetable', days=days,
        hours=[time(hour) for hour in range(8, 19)], meeting_count=len(meetings),
        agenda=request.GET.get('view') == 'agenda',
        grid_query=_query_string(request, view=None), agenda_query=_query_string(request, view='agenda'),
        export_query=_query_string(request, view=None, page=None), **context,
    )


def _csv_text(value):
    value = str(value)
    if value.lstrip().startswith(('=', '+', '-', '@')) or value.startswith(('\t', '\r', '\n')):
        return "'" + value
    return value


@require_GET
def timetable_csv(request):
    meetings, _ = _meeting_list(request)
    response = HttpResponse(content_type='text/csv; charset=utf-8')
    response['Content-Disposition'] = 'attachment; filename="weekly-timetable.csv"'
    response.write('\ufeff')
    writer = csv.writer(response)
    writer.writerow(['Weekday', 'Start', 'End', 'Code', 'Course', 'Faculty', 'Cohort', 'Room', 'Department'])
    for m in meetings:
        writer.writerow([_csv_text(value) for value in (
            m.get_weekday_display(), m.start_time.strftime('%H:%M'), m.end_time.strftime('%H:%M'),
            m.course.code, m.course.title, m.faculty.name, m.group, m.room.name, m.course.department,
        )])
    return response


def _suggest(request, instance):
    data = request.POST.copy()
    form = AllocationForm(data, instance=instance)
    inputs = {}
    for name in ('course', 'faculty', 'room', 'group'):
        try:
            inputs[name] = form.fields[name].clean(data.get(name))
        except ValidationError:
            return form, 'Choose a course, faculty member, room, and cohort to find a time.'
    duration = 60
    try:
        start = form.fields['start_time'].clean(data.get('start_time'))
        end = form.fields['end_time'].clean(data.get('end_time'))
        if 0 < minutes(end) - minutes(start) <= 600:
            duration = minutes(end) - minutes(start)
    except (ValidationError, AttributeError):
        pass
    preferred = data.get('weekday', '')
    weekdays = [int(preferred), None] if preferred in ('0', '1', '2', '3', '4') else [None]
    for day in weekdays:
        slot = suggest_slot(**inputs, duration_minutes=duration, weekday=day,
                            exclude_pk=instance.pk if instance else None)
        if slot:
            weekday, start, end = slot
            data.update({'weekday': weekday, 'start_time': start.strftime('%H:%M'),
                         'end_time': end.strftime('%H:%M')})
            suggestion = f'{WEEKDAYS[weekday][1]}, {start:%H:%M}–{end:%H:%M} is available. Save to assign this time.'
            return AllocationForm(data, instance=instance), suggestion
    return form, 'No shared time is available for this duration. Try a shorter class or a different room.'


@require_http_methods(['GET', 'POST'])
def allocation_form(request, pk=None):
    title = 'Edit allocation' if pk else 'New allocation'
    suggestion = ''
    if request.method == 'POST' and request.POST.get('action') != 'suggest':
        with transaction.atomic():
            instance = get_object_or_404(Allocation.objects.select_for_update(), pk=pk) if pk else None
            form = AllocationForm(request.POST, instance=instance)
            if form.is_valid():
                try:
                    meeting = form.save()
                except ValidationError as exc:
                    form.add_error(None, exc)
                else:
                    messages.success(request, f'{meeting.course.code} allocation saved for {meeting.get_weekday_display()}.')
                    return redirect('allocations')
    else:
        instance = get_object_or_404(Allocation.objects.select_related('course'), pk=pk) if pk else None
        if request.method == 'POST':
            form, suggestion = _suggest(request, instance)
        else:
            initial = {}
            if not instance:
                initial = {'weekday': 0, 'start_time': '09:00', 'end_time': '10:00'}
                for name in ('course', 'faculty', 'room'):
                    value = request.GET.get(name, '')
                    if value.isascii() and value.isdigit() and len(value) <= 18:
                        initial[name] = value
            form = AllocationForm(instance=instance, initial=initial)
    return _render(request, 'allocation_form.html', 'allocations', title, form=form,
                   meeting=instance, suggestion=suggestion)


@require_http_methods(['GET', 'POST'])
def allocation_delete(request, pk):
    meeting = get_object_or_404(Allocation.objects.select_related('course', 'faculty', 'room'), pk=pk)
    if request.method == 'POST':
        code = meeting.course.code
        meeting.delete()
        messages.success(request, f'{code} allocation removed from the timetable.')
        return redirect('allocations')
    return _render(request, 'delete.html', 'allocations', 'Remove allocation', meeting=meeting)


@require_http_methods(['GET', 'POST'])
def resource_create(request, kind):
    forms = {'faculty': FacultyForm, 'course': CourseForm, 'room': RoomForm}
    labels = {'faculty': 'faculty member', 'course': 'course', 'room': 'room'}
    form = forms[kind](request.POST if request.method == 'POST' else None)
    if request.method == 'POST' and form.is_valid():
        try:
            with transaction.atomic():
                resource = form.save()
        except IntegrityError:
            form.add_error(None, 'Another record already uses these details. Check the existing entries.')
        else:
            messages.success(request, f'{resource} added.')
            if kind == 'faculty':
                return redirect('faculty')
            return redirect(reverse('allocation_add') + '?' + urlencode({kind: resource.pk}))
    title = 'Add ' + labels[kind]
    return _render(request, 'resource_form.html', 'faculty' if kind == 'faculty' else 'allocations',
                   title, form=form, kind=kind, label=labels[kind])


@require_http_methods(['GET', 'POST'])
def faculty_edit(request, pk):
    faculty = get_object_or_404(Faculty, pk=pk)
    form = FacultyForm(request.POST if request.method == 'POST' else None, instance=faculty)
    filters = _faculty_filters(request)
    back = reverse('faculty') + ('?' + filters if filters else '')
    if request.method == 'POST' and form.is_valid():
        form.save()
        messages.success(request, f'{faculty.name} updated.')
        return redirect(back)
    return _render(request, 'resource_form.html', 'faculty', 'Edit faculty member', form=form,
                   kind='faculty', label='faculty member', back_url=back)
