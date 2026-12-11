from django import forms

from .models import Allocation, Course, Faculty, Room


class AllocationForm(forms.ModelForm):
    class Meta:
        model = Allocation
        fields = ["course", "faculty", "room", "group", "weekday", "start_time", "end_time"]
        widgets = {
            "start_time": forms.TimeInput(format="%H:%M", attrs={"type": "time", "min": "08:00", "max": "18:00"}),
            "end_time": forms.TimeInput(format="%H:%M", attrs={"type": "time", "min": "08:00", "max": "18:00"}),
            "group": forms.TextInput(attrs={"placeholder": "e.g. CS Year 2 A"}),
        }


class FacultyForm(forms.ModelForm):
    class Meta:
        model = Faculty
        fields = ["name", "department", "weekly_capacity"]


class CourseForm(forms.ModelForm):
    class Meta:
        model = Course
        fields = ["code", "title", "department", "color"]

    def clean_code(self):
        return self.cleaned_data["code"].strip().upper()


class RoomForm(forms.ModelForm):
    class Meta:
        model = Room
        fields = ["name", "seats"]
