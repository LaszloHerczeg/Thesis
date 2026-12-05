from django import forms


class EvalRunSearchForm(forms.Form):
    query = forms.CharField(label='',
                            required=False,
                            widget=forms.TextInput(attrs={'placeholder': 'Keresett kifejezés'},
                            ))
    field = forms.ChoiceField(label="Keresés ebben:",
                              required=True,
                              widget=forms.Select(),
                              choices=[('mode', 'Mód'), ('classifier_version', 'Besoroló verziója'),],
                              )