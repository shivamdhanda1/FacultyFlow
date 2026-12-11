from django.urls import path

from . import page_views as views


urlpatterns = [
    path('faculty/', views.faculty_directory, name='faculty'),
    path('faculty/new/', views.resource_create, {'kind': 'faculty'}, name='faculty_add'),
    path('faculty/<int:pk>/edit/', views.faculty_edit, name='faculty_edit'),
    path('allocations/', views.allocations, name='allocations'),
    path('allocations/new/', views.allocation_form, name='allocation_add'),
    path('allocations/<int:pk>/edit/', views.allocation_form, name='allocation_edit'),
    path('allocations/<int:pk>/delete/', views.allocation_delete, name='allocation_delete'),
    path('courses/new/', views.resource_create, {'kind': 'course'}, name='course_add'),
    path('rooms/new/', views.resource_create, {'kind': 'room'}, name='room_add'),
    path('timetable/', views.timetable, name='timetable'),
    path('timetable/export/', views.timetable_csv, name='timetable_csv'),
]
