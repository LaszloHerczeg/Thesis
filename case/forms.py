from django import forms
from django.db import models

from account.models import Language
from case.models import Case, MAX_DESCRIPTION_LENGTH, MIN_DESCRIPTION_LENGTH, FormatChoices
from classification.models import ClassificationMode

NONE = "none"

class CaseSearchForm(forms.Form):
    query = forms.CharField(label='',
                            required=False,
                            widget=forms.TextInput(attrs={'placeholder': 'Keresett kifejezés...'},
                            ))
    field = forms.ChoiceField(label="Keresés ebben:",
                              required=True,
                              widget=forms.Select(),
                              choices=[('description', 'Leírás'), ('category', 'Kategória')],
                              )

class CaseForm(forms.ModelForm):
    description = forms.CharField(
        label='Az ügy leírása:',
        required=True,
        min_length=MIN_DESCRIPTION_LENGTH,
        max_length=MAX_DESCRIPTION_LENGTH,
        widget=forms.Textarea(
            attrs={
                'placeholder': 'Például: Albérletből költöztem ki, a lakást rendben adtam át, de a bérbeadó nem fizeti vissza a kauciót.',
                'rows':6
            }
        )
    )

    city = forms.CharField(
        label='Város:',
        required=False,
        max_length=100,
        widget=forms.TextInput(attrs={'placeholder': 'pl. Budapest'}),
    )

    language = forms.ModelMultipleChoiceField(
        label='Nyelv:',
        required=False,
        queryset=Language.objects.all(),
        widget=forms.CheckboxSelectMultiple(),
    )

    format = forms.ChoiceField(
        label='Konzultáció formája:',
        choices=FormatChoices.choices,
        initial=FormatChoices.EITHER,
        widget=forms.RadioSelect(),
    )

    hourly_rate = forms.DecimalField(
        label='Maximális óradíj (Ft):',
        required=False,
        min_value=0,
        max_digits=8,
        decimal_places=2,
        step_size=1000,
        widget=forms.NumberInput(attrs={'placeholder': '60000'}),
    )

    mode = forms.ChoiceField(
        label='Besorolás módja:',
        choices=ClassificationMode.choices,
        initial=ClassificationMode.RULE,
        widget=forms.RadioSelect(),
    )

    class Meta:
        model = Case
        fields = ['description', 'city', 'language', 'format', 'hourly_rate', 'mode']



class ClarifyForm(forms.Form):
    def __init__(self, *args, keywords, **kwargs):
        super().__init__(*args, **kwargs)
        for i, (keyword, phrases) in enumerate(keywords.items()):
            choices = [(p, p.capitalize()) for p in phrases] + [(NONE, "Egyik sem")]
            self.fields[f"q{i}"] = forms.ChoiceField(
                label=f"Mire gondolt a „{keyword}” kifejezésnél?",
                choices=choices,
                widget=forms.RadioSelect,
            )

    def chosen_phrases(self):
        return [v for v in self.cleaned_data.values() if v != NONE]
