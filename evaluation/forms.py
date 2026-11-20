from django import forms


class EvalRunSearchForm(forms.Form):
    query = forms.CharField(label='Search:',
                            required=False,
                            widget=forms.TextInput(attrs={'placeholder': 'Search...'},
                            ))
    field = forms.ChoiceField(label="Search in:",
                              required=True,
                              widget=forms.Select(),
                              choices=[('mode', 'Mode'), ('classifier_version', 'Classifier Version'),],
                              )
