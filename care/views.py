from django.contrib.auth.decorators import login_required
from django.shortcuts import get_object_or_404, redirect, render

from .forms import CareActionForm, CareCaseForm, CaseStatusForm, ReportFilterForm
from .models import CareCase, NotificationLog, OrganisationalUnit, PersonProfile
from .services import (
    CaseService,
    InvalidCaseTransition,
    ReportingService,
    can_manage_cases,
    descendant_unit_ids,
    visible_cases_for,
    visible_unit_ids,
)


def _forbidden(request):
    return render(request, "403.html", status=403)


@login_required
def dashboard(request):
    cases = visible_cases_for(request.user).select_related(
        "person__user", "owner__user"
    ).order_by("due_date")
    stats = ReportingService().summary(cases, unit_ids=visible_unit_ids(request.user))
    category_counts = {
        label: cases.filter(category=category).count()
        for category, label in CareCase.CATEGORY_CHOICES
    }
    return render(request, "care/dashboard.html", {
        "stats": stats,
        "cases": cases[:12],
        "category_counts": category_counts,
    })


@login_required
def case_list(request):
    status = request.GET.get("status")
    cases = visible_cases_for(request.user).select_related(
        "person__user", "owner__user"
    )
    if not status:
        status_error = ""
    elif status in dict(CareCase.STATUS_CHOICES):
        cases = cases.filter(status=status)
        status_error = ""
    else:
        status_error = "Unknown case status filter."
        cases = cases.none()
    return render(request, "care/case_list.html", {
        "cases": cases.order_by("due_date"),
        "status": status,
        "status_error": status_error,
        "status_choices": CareCase.STATUS_CHOICES,
    })


@login_required
def case_detail(request, pk):
    case = get_object_or_404(
        CareCase.objects.select_related("person__user", "owner__user", "owner__unit"),
        pk=pk,
    )
    if not visible_cases_for(request.user).filter(pk=case.pk).exists():
        return _forbidden(request)
    profile = PersonProfile.objects.filter(user=request.user).first()
    if not can_manage_cases(request.user) and case.owner_id != getattr(profile, "pk", None):
        return _forbidden(request)

    action_form = CareActionForm()
    status_form = CaseStatusForm(initial={"status": case.status})
    if request.method == "POST":
        if request.POST.get("form_type") == "status":
            status_form = CaseStatusForm(request.POST)
            if status_form.is_valid():
                try:
                    CaseService().transition_case(
                        case=case,
                        to_status=status_form.cleaned_data["status"],
                        actor=request.user,
                        note=status_form.cleaned_data["note"],
                    )
                except InvalidCaseTransition as error:
                    status_form.add_error("status", str(error))
                else:
                    return redirect("care:case_detail", pk=case.pk)
        else:
            action_form = CareActionForm(request.POST)
            if action_form.is_valid() and profile:
                try:
                    CaseService().record_action(
                        case=case,
                        action_type=action_form.cleaned_data["action_type"],
                        outcome=action_form.cleaned_data["outcome"],
                        notes=action_form.cleaned_data["notes"],
                        next_action_due=action_form.cleaned_data["next_action_due"],
                        actor_profile=profile,
                    )
                except InvalidCaseTransition as error:
                    action_form.add_error(None, str(error))
                else:
                    return redirect("care:case_detail", pk=case.pk)
            elif action_form.is_valid():
                action_form.add_error(None, "A person profile is required to record an action.")

    return render(request, "care/case_detail.html", {
        "case": case,
        "form": action_form,
        "status_form": status_form,
    })


@login_required
def case_create(request):
    if not can_manage_cases(request.user):
        return _forbidden(request)
    if request.method == "POST":
        form = CareCaseForm(request.POST, user=request.user)
        if form.is_valid():
            case = CaseService().create_case(
                person=form.cleaned_data["person"],
                owner=form.cleaned_data["owner"],
                category=form.cleaned_data["category"],
                summary=form.cleaned_data["summary"],
                notes=form.cleaned_data["notes"],
                assignment_reason=form.cleaned_data["assignment_reason"],
                due_date=form.cleaned_data["due_date"],
                actor=request.user,
            )
            return redirect("care:case_detail", pk=case.pk)
    else:
        form = CareCaseForm(user=request.user)
    return render(request, "care/case_form.html", {"form": form})


@login_required
def report(request):
    form = ReportFilterForm(request.GET, user=request.user)
    cases = visible_cases_for(request.user).select_related(
        "person__user", "person__unit", "owner__user"
    )
    report_unit_ids = visible_unit_ids(request.user)
    if form.is_valid():
        start_date = form.cleaned_data["start_date"]
        end_date = form.cleaned_data["end_date"]
        selected_unit = form.cleaned_data["unit"]
        if start_date:
            cases = cases.filter(created_at__date__gte=start_date)
        if end_date:
            cases = cases.filter(created_at__date__lte=end_date)
        if selected_unit:
            report_unit_ids = descendant_unit_ids([selected_unit.pk])
            cases = cases.filter(person__unit_id__in=report_unit_ids)
    else:
        cases = cases.none()

    return render(request, "care/report.html", {
        "form": form,
        "cases": cases.order_by("due_date"),
        "stats": ReportingService().summary(cases, unit_ids=report_unit_ids),
    })


@login_required
def unit_structure(request):
    units = list(OrganisationalUnit.objects.filter(
        pk__in=visible_unit_ids(request.user)
    ).select_related("parent"))
    if not units:
        return _forbidden(request)
    level_order = {
        level: index
        for index, (level, _label) in enumerate(OrganisationalUnit.LEVEL_CHOICES)
    }
    units.sort(key=lambda unit: (level_order[unit.level], unit.name))
    return render(request, "care/unit_structure.html", {"units": units})


@login_required
def notification_log(request):
    notifications = NotificationLog.objects.select_related("recipient")
    if not request.user.is_superuser:
        notifications = notifications.filter(recipient=request.user)
    return render(request, "care/notification_log.html", {
        "notifications": notifications.order_by("-created_at")
    })
