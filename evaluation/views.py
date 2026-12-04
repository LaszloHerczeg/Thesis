from django.contrib.auth.mixins import UserPassesTestMixin
from django.db.models import Avg, Count
from django.http import Http404
from django.shortcuts import redirect
from django.views.decorators.http import require_POST
from django.views.generic import ListView, DetailView

from classification.models import ClassificationMode
from evaluation.evaluation import evaluate_cases
from evaluation.forms import EvalRunSearchForm
from evaluation.models import EvalRun


# Create your views here.

@require_POST
def create_erun(request):
    if not request.user.has_perm('evaluation.run_evalrun'):
        raise Http404

    # deletes unfinished eruns
    deleted = EvalRun.objects.filter(pair__isnull=True).delete()
    print(f'deleted: {deleted[0]}')
    for model, count in deleted[1].items():
        print(f'{model}: {count}')

    erun_rule, results_rule, erun_llm, results_llm = evaluate_cases()

    return redirect('evaluation:evalrun_detail', pk=erun_rule.pk)


class EvalRunListView(UserPassesTestMixin, ListView):
    model = EvalRun
    paginate_by = 20
    context_object_name = "eruns"
    template_name = "evaluation/evalrun_list.html"

    def test_func(self):
        return self.request.user.has_perm('evaluation.view_evalrun')

    def handle_no_permission(self):
        raise Http404()

    def get_queryset(self):
        queryset = EvalRun.objects.all()

        form = EvalRunSearchForm(self.request.GET)

        if form.is_valid():
            query = form.cleaned_data.get("query")
            field = form.cleaned_data.get("field")

            if query:
                if field == "mode":
                    q = query.lower()
                    matching_modes = [
                        value for value, label in ClassificationMode.choices
                        if q in str(label).lower() or q in value.lower()
                    ]
                    queryset = queryset.filter(mode__in=matching_modes)

                elif field == "classifier_version":
                    queryset = queryset.filter(classifier_version__icontains=query)

        return queryset.order_by("-created_at")

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["form"] = EvalRunSearchForm(self.request.GET)
        return context

class EvalRunDetailView(UserPassesTestMixin, DetailView):
    model = EvalRun
    template_name = "evaluation/evalrun_detail.html"
    context_object_name = "erun"

    def test_func(self):
        return self.request.user.has_perm('evaluation.view_evalrun')

    def handle_no_permission(self):
        raise Http404()

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        erun = self.object
        if erun.mode == ClassificationMode.RULE:
            context['erun_rule'] = erun
            context['erun_llm'] = erun.pair
        elif erun.mode == ClassificationMode.LLM:
            context['erun_rule'] = erun.pair
            context['erun_llm'] = erun
        context["avg"] = {row['mode']: row for row in EvalRun.objects.filter(pair__isnull=False).values('mode').annotate(
            avg_accuracy=Avg('accuracy') * 100,
            avg_duration=Avg('duration'),
            count=Count('id'),
        )}
        # [{'mode': 'rule', 'avg_accuracy': 0.91, 'avg_duration': 0.8, 'count': 5},
        #  {'mode': 'llm',  'avg_accuracy': 0.78, 'avg_duration': 42.1, 'count': 5}]
        return context
