from django import forms
from django.contrib.auth.forms import UserCreationForm
from django.contrib.auth.models import User
from .models import Project


class RegisterForm(UserCreationForm):
    email = forms.EmailField(required=True, widget=forms.EmailInput(attrs={"class": "form-control", "placeholder": "you@example.com"}))

    class Meta:
        model = User
        fields = ("username", "email", "password1", "password2")
        widgets = {"username": forms.TextInput(attrs={"class": "form-control", "placeholder": "Choose a username"})}


class ProjectForm(forms.ModelForm):
    class Meta:
        model = Project
        fields = ("title", "description", "priority", "due_date")
        widgets = {
            "title": forms.TextInput(attrs={"class": "form-control", "placeholder": "e.g. Website redesign"}),
            "description": forms.Textarea(attrs={"class": "form-control", "rows": 3, "placeholder": "What are you working on?"}),
            "priority": forms.Select(attrs={"class": "form-select"}),
            "due_date": forms.DateInput(attrs={"class": "form-control", "type": "date"}),
        }
