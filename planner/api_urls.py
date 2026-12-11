from django.urls import path

from . import api

urlpatterns = [
    path("", api.index, name="api_index"),
    *[path(kind + "/", api.resource, {"kind": kind}, name="api_" + kind) for kind in api.CATALOG],
    path("allocations/", api.allocations, name="api_allocations"),
    path("allocations/<int:pk>/", api.allocation, name="api_allocation"),
    path("timetable/", api.timetable, name="api_timetable"),
    path("workloads/", api.workloads, name="api_workloads"),
]
