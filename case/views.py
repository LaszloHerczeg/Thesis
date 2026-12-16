from django.contrib.auth.decorators import login_required
from django.contrib.auth.mixins import LoginRequiredMixin
from django.db import transaction
from django.shortcuts import render, redirect, get_object_or_404
from django.views import generic
from django.views.decorators.http import require_POST

from case.forms import CaseSearchForm, CaseForm, ClarifyForm, NONE
from case.models import Case
from classification.services import AMBIGUOUS, process_case
from classification.models import ClassificationMode, Classification, FollowUp
from matching.models import Recommendation
from matching.services import matching

FALLBACK_TEXTS: dict[str, dict] = {
    Case.FailureReason.LOW_SCORE: {
        'title': 'Nem sikerült besorolni az ügyet',
        'reason': 'A leírásban kevés olyan kifejezést találtunk, amely egy adott jogi területre utalna vagy nem támogatott a kategória. Kérjük bővítse a leírást!',
        'tips': ["Mi történt pontosan az érintettel?",
                 "Kik az ügy érintettei (pl. munkáltató, bérbeadó, házastárs)?",
                 "Mit szeretne elérni?"],
        'can_retry': False
    },
    Case.FailureReason.NO_CLEAR_WINNER: {
    'title': 'Nem sikerült besorolni az ügyet',
    'reason': 'A leírásban több jogi területre jellemző elemeket is találtunk. Kérjük pontosítsa, hogy mi az ügy fő kérdése!',
    'tips': ['Kérjük, a fő problémát részletesen fejtse ki!',
             'Ha több különböző ügyben is keres segítséget, azokat külön-külön adja be!'],
    'can_retry': False
    },
    Case.FailureReason.DONT_KNOW: {
        'title': 'Nem sikerült besorolni az ügyet',
        'reason': 'A leírásban olyan kifejezés található, mely több jogi kategóriához is tartozhat.',
        'tips': ['Használjon pontosabb kifejezéseket (pl. tartozás helyett munkabértartozás)!'],
        'can_retry': False
    },
    Case.FailureReason.LLM_NOT_SUPPORTED: {
        'title': 'Nem támogatott kategória',
        'reason': 'A leírás alapján az ügy nem tartozik semelyik általunk kezelt jogi kategóriába sem.',
        'tips': ['Kérjük keressen fel egy jogi szakembert. Ebben segítségére lehet ingyenesen elérhető ügyvédkatalógusunk.'],
        'can_retry': False
    },
    Case.FailureReason.TEMPORARY: {
        'title': 'Nem sikerült besorolni az ügyet',
        'reason': 'A kategorizálás átmeneti technikai hiba miatt nem sikerült',
        'tips': ['Kérjük próbálja meg pár perc múlva újra!',
                 'Ha a hiba továbbra is fennáll, válassza a szabályalapú besorolást vagy vegye fel a kapcsolatot velünk!'],
        'can_retry': True,
    },
    Case.FailureReason.INTERNAL: {
        'title': 'Hiba történt',
        'reason': 'A besorolás során váratlan hiba történt.',
        'tips': ['Kérjük, próbálja meg pár perc múlva újra!',
                 'Ha a hiba továbbra is fennáll, vegye fel a kapcsolatot velünk!'],
        'can_retry': True,
    }
}

def redirect_after_processing(request, case, status, classification, unresolved):
    if status in (Case.Status.NOT_SUPPORTED, Case.Status.FAILED):
        return redirect("case:classification_fallback", case_pk=case.pk)

    if status == Case.Status.MORE_INFORMATION_NEEDED:
        if case.mode == ClassificationMode.RULE:
            questions = [
                {"key": kw,
                 "label": f"Mire gondolt a „{kw}” kifejezésnél?",
                 "choices": [[p, p.capitalize()] for p in AMBIGUOUS[kw]] + [[NONE, "Egyik sem"]]}
                for kw in unresolved
            ]
        else:
            followups = FollowUp.objects.in_bulk(unresolved)
            questions = [
                {"key": fid,
                 "label": followups[fid].question,
                 "choices": [[o, o.capitalize()] for o in followups[fid].options]}
                for fid in unresolved if fid in followups
            ]
        request.session["clarify"] = {"case_pk": str(case.pk), "questions": questions}
        return redirect("case:clarify", case_pk=case.pk)

    return redirect("case:classification_result", case_pk=case.pk, classification_pk=classification.pk)

class CaseListView(LoginRequiredMixin, generic.ListView):
    # TODO: implement time filter
    model = Case
    paginate_by = 20
    context_object_name = "case_list"
    template_name = "case/case_list.html"

    def get_queryset(self):
        queryset = Case.objects.all()

        # If cilent, they can only see their cases
        if not self.request.user.has_perm("case.view_all_cases"):
            queryset = queryset.filter(user=self.request.user)
        form = CaseSearchForm(self.request.GET)

        if form.is_valid():
            query = form.cleaned_data.get("query")
            field = form.cleaned_data.get("field")

            if query:
                if field == "description":
                    queryset = queryset.filter(description__icontains=query)

                elif field == "category":
                    queryset = queryset.filter(predicted_category__name__icontains=query)

        return queryset.order_by("-created_at")

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["form"] = CaseSearchForm(self.request.GET)
        return context


class CaseDetailView(LoginRequiredMixin, generic.DetailView):
    model = Case
    template_name = "case/case_detail.html"
    context_object_name = "case"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        case = self.object
        if case.status == Case.Status.DONE:
            classification = case.classifications.filter(mode=ClassificationMode.RULE).order_by("-created_at").first()
            if classification:
                context["classification"] = classification
                chart_data = classification.get_chart_data()
                context["chart_data"] = chart_data

        return context

    def get_queryset(self):
        """
            If user has no permission to view the case, raises Http404 exception.
        """
        queryset = Case.objects.all()
        user = self.request.user
        if user.has_perm("case.view_all_cases"):
            return queryset
        return queryset.filter(user=user)


@login_required
def create_case(request):
    if request.method == "POST":
        form = CaseForm(request.POST)
        if form.is_valid():
            with transaction.atomic():
                case = form.save(commit=False)
                case.user = request.user
                # status has a default value set in the model: in_progress
                # category is set to None based on the model
                case.save()
                form.save_m2m()

            status, classification, unresolved = process_case(case)

            return redirect_after_processing(request, case, status, classification, unresolved)

    else:
        form = CaseForm()
    return render(request, "case/create_case.html", {"form": form})


@login_required
def classification_result(request, case_pk, classification_pk, ):
    case = get_object_or_404(Case, pk=case_pk, user=request.user)
    classification = get_object_or_404(Classification, pk=classification_pk, case=case)

    chart_data = classification.get_chart_data()

    recommendation_pk_list = matching(case, classification)
    recommendation_list = Recommendation.objects.in_bulk(recommendation_pk_list)
    recommendation_list = [recommendation_list[pk] for pk in recommendation_pk_list if pk in recommendation_pk_list]
    return render(request, 'case/classification_result.html',
                  {'case': case,
                   'classification': classification,
                   'recommendation_list': recommendation_list,
                   "chart_data": chart_data})

@login_required
def clarify(request, case_pk):
    data = request.session.get("clarify")
    if not data or data["case_pk"] != str(case_pk):
        return redirect("index")

    case = get_object_or_404(Case, pk=case_pk, user=request.user)
    is_rule = case.mode == ClassificationMode.RULE
    form = ClarifyForm(request.POST or None, questions=data["questions"])

    if request.method == "POST" and form.is_valid():
        answers = form.answers()
        del request.session["clarify"]

        if is_rule:
            chosen = [v for v in answers.values() if v != NONE]
            answered_none = len(chosen) < len(answers)
            extra = {"extra_phrases": chosen}
        else:
            answered_none = any(v == "Nem tudom" for v in answers.values())
            extra = {"follow_up_answers": answers}

        status, classification, _ = process_case(case, allow_questions=False, **extra)

        if status == Case.Status.NOT_SUPPORTED and answered_none:
            case.failure_reason = Case.FailureReason.DONT_KNOW
            case.save(update_fields=["failure_reason"])

        return redirect_after_processing(request, case, status, classification, [])

    return render(request, "case/clarify.html", {"form": form, "is_rule": is_rule})

@login_required()
def classification_fallback(request, case_pk):
    case = get_object_or_404(Case, pk=case_pk, user=request.user)
    fallback_text = FALLBACK_TEXTS.get(case.failure_reason, FALLBACK_TEXTS[Case.FailureReason.INTERNAL])
    return render(request, "case/classification_fallback.html", {"case": case, **fallback_text})

@login_required
@require_POST
def retry_case(request, case_pk):
    case = get_object_or_404(Case, pk=case_pk, user=request.user)
    status, classification, unresolved = process_case(case)
    return redirect_after_processing(request, case, status, classification, unresolved)

@login_required
def edit_case(request, case_pk):
    case = get_object_or_404(Case, pk=case_pk, user=request.user)

    if request.method == "POST":
        form = CaseForm(request.POST, instance=case)
        if form.is_valid():
            with transaction.atomic():
                case = form.save(commit=False)
                case.status = Case.Status.IN_PROGRESS
                case.predicted_category = None
                case.save()
                form.save_m2m()

            status, classification, unresolved = process_case(case)
            return redirect_after_processing(request, case, status, classification, unresolved)
    else:
        form = CaseForm(instance=case)

    return render(request, "case/create_case.html", {"form": form, "is_edit": True})
