from django.contrib.auth.decorators import login_required
from django.shortcuts import get_object_or_404, redirect, render

from .forms import CareActionForm, CareCaseForm
from .models import CareCase
from .services import CaseService, EscalationService, ReportingService


@login_required
def dashboard(request):
    EscalationService().escalate_overdue()
    stats = ReportingService().summary()
    cases = CareCase.objects.select_related("person__user", "owner__user").order_by("due_date")[:12]
    category_counts = {}
    for category, label in CareCase.CATEGORY_CHOICES:
        category_counts[label] = CareCase.objects.filter(category=category).count()
    return render(request, "care/dashboard.html", {
        "stats": stats, "cases": cases, "category_counts": category_counts,
    })


@login_required
def case_list(request):
    status = request.GET.get("status")
    cases = CareCase.objects.select_related("person__user", "owner__user").all()
    if status:
        cases = cases.filter(status=status)
    return render(request, "care/case_list.html", {"cases": cases.order_by("due_date"), "status": status})


@login_required
def case_detail(request, pk):
    case = get_object_or_404(CareCase.objects.select_related("person__user", "owner__user"), pk=pk)
    if request.method == "POST":
        form = CareActionForm(request.POST)
        if form.is_valid():
            profile = getattr(request.user, "personprofile", None)
            if profile:
                CaseService().record_action(case=case, action_type=form.cleaned_data["action_type"],
                                            outcome=form.cleaned_data["outcome"], notes=form.cleaned_data["notes"],
                                            next_action_due=form.cleaned_data["next_action_due"], actor_profile=profile)
                return redirect("care:case_detail", pk=case.pk)
    else:
        form = CareActionForm()
    return render(request, "care/case_detail.html", {"case": case, "form": form})


@login_required
def case_create(request):
    if request.method == "POST":
        form = CareCaseForm(request.POST)
        if form.is_valid():
            profile = getattr(request.user, "personprofile", None)
            if not profile:
                form.add_error(None, "A person profile is required to create a care case.")
            else:
                case = CaseService().create_case(person=form.cleaned_data["person"], owner=form.cleaned_data["owner"],
                                                 category=form.cleaned_data["category"], summary=form.cleaned_data["summary"],
                                                 notes=form.cleaned_data["notes"], due_date=form.cleaned_data["due_date"],
                                                 actor=request.user)
                return redirect("care:case_detail", pk=case.pk)
    else:
        form = CareCaseForm()
    return render(request, "care/case_form.html", {"form": form})
