from django import forms

from .models import CareCase, CareAction, OrganisationalUnit
from .services import visible_profiles, visible_unit_ids


class CareCaseForm(forms.ModelForm):
    def __init__(self, *args, user=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["assignment_reason"].required = True
        if user and not user.is_superuser:
            profiles = visible_profiles(user)
            self.fields["person"].queryset = profiles
            self.fields["owner"].queryset = profiles.filter(
                roles__active=True
            ).distinct()

    class Meta:
        model = CareCase
        fields = [
            "person", "category", "owner", "assignment_reason", "summary", "notes",
            "due_date",
        ]
        widgets = {
            "notes": forms.Textarea(attrs={"rows": 4}),
            "assignment_reason": forms.Textarea(attrs={"rows": 3}),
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


class CaseStatusForm(forms.Form):
    status = forms.ChoiceField(choices=CareCase.STATUS_CHOICES)
    note = forms.CharField(
        required=False,
        widget=forms.Textarea(attrs={"rows": 2}),
    )


class ReportFilterForm(forms.Form):
    start_date = forms.DateField(
        required=False, widget=forms.DateInput(attrs={"type": "date"})
    )
    end_date = forms.DateField(
        required=False, widget=forms.DateInput(attrs={"type": "date"})
    )
    unit = forms.ModelChoiceField(
        queryset=OrganisationalUnit.objects.none(),
        required=False,
        empty_label="All units I can access",
    )

    def __init__(self, *args, user, **kwargs):
        super().__init__(*args, **kwargs)
        if user.is_superuser:
            self.fields["unit"].queryset = OrganisationalUnit.objects.all().order_by("name")
        else:
            self.fields["unit"].queryset = OrganisationalUnit.objects.filter(
                pk__in=visible_unit_ids(user)
            ).order_by("name")

    def clean(self):
        cleaned_data = super().clean()
        start_date = cleaned_data.get("start_date")
        end_date = cleaned_data.get("end_date")
        if start_date and end_date and start_date > end_date:
            self.add_error("end_date", "End date must be on or after the start date.")
        return cleaned_data
