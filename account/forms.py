from django import forms
from django.contrib.auth.password_validation import password_validators_help_text_html, validate_password
from django.core.exceptions import ValidationError

from account.models import User


class UserForm(forms.ModelForm):
    class Meta:
        model = User
        fields = ('username', 'first_name', 'last_name', 'email')

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["email"].required = True

class RegisterForm(forms.Form):
    username = forms.CharField(label='Felhasználónév', max_length=100)
    last_name = forms.CharField(label='Vezetéknév', max_length=100, required=False)
    first_name = forms.CharField(label='Keresztnév', max_length=100, required=False)
    email = forms.EmailField(label='Email')
    password = forms.CharField(widget=forms.PasswordInput, label='Jelszó', help_text=password_validators_help_text_html)
    password_confirmation = forms.CharField(widget=forms.PasswordInput, label='Jelszó megerősítése', help_text="Kérjük, adja meg a jelszót még egyszer.")

    def clean_username(self):
        username = self.cleaned_data["username"]
        if User.objects.filter(username__iexact=username).exists():
            raise forms.ValidationError("Ez a felhasználónév már foglalt.")
        return username

    def clean_email(self):
        email = self.cleaned_data["email"]
        if User.objects.filter(email__iexact=email).exists():
            raise forms.ValidationError("Ezzel az e-mail-címmel már létezik fiók.")
        return email

    def clean(self):
        cleaned_data = super().clean()
        password = cleaned_data.get("password")
        password_confirmation = cleaned_data.get("password_confirmation")

        if password and password_confirmation and password != password_confirmation:
            self.add_error("password_confirmation", "A két jelszó nem egyezik.")

        if password:
            user = User(
                username = cleaned_data.get("username", ""),
                email = cleaned_data.get("email", ""),
                first_name = cleaned_data.get("first_name", ""),
                last_name = cleaned_data.get("last_name", ""),
            )
            try:
                validate_password(password, user = user)
            except ValidationError as e:
                self.add_error("password", e)

        return cleaned_data

class LoginForm(forms.Form):
    username = forms.CharField(label='Felhasználónév', max_length=100)
    password = forms.CharField(widget=forms.PasswordInput, label='Jelszó')

    def clean_username(self):
        username = self.cleaned_data["username"]
        return username

    def clean_password(self):
        password = self.cleaned_data["password"]
        return password

class LawyerSearchForm(forms.Form):
    query = forms.CharField(label='',
                            required=False,
                            widget=forms.TextInput(attrs={'placeholder': 'Keresett kifejezés'},
                            ))
    field = forms.ChoiceField(label="Keresés ebben:",
                              required=True,
                              widget=forms.Select(),
                              choices=[('name', 'Név'), ('specialty', 'Szakterület'), ('city', 'Város'), ('language', 'Nyelv'), ('max_price', 'Maximális ár')],
                              )
