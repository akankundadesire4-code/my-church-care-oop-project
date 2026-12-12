from django import forms

from .models import CareCase, CareAction, PersonProfile


class CareCaseForm(forms.ModelForm):
    class Meta:
        model = CareCase
        fields = ["person", "category", "owner", "summary", "notes", "due_date"]
        widgets = {
            "notes": forms.Textarea(attrs={"rows": 4}),
            "due_date": forms.DateInput(attrs={"type": "date"}),
        }


class CareActionForm(forms.ModelForm):
    class Meta:
        model = CareAction
        fields = ["action_type", "outcome", "notes", "next_action_due"]
        widgets = {
            "notes": forms.Textarea(attrs={"rows": 4}),
            "next_action_due": forms.DateInput(attrs={"type": "date"}),
        }
