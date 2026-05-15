from django import forms
from django.contrib.auth.models import User
from django.contrib.auth.forms import UserCreationForm
from .models import Task, Profile, Conge, CessionTache

class RegisterForm(UserCreationForm):
    role = forms.ChoiceField(
        choices=[
            ('user', 'Utilisateur'),
            ('secretaire', 'Secrétaire'),
            ('directeur', 'Directeur'),
        ],
        widget=forms.Select(attrs={'class': 'form-select form-select-lg rounded-3'})
    )
    class Meta:
        model = User
        fields = ['username', 'password1', 'password2', 'role']

class TaskForm(forms.ModelForm):
    class Meta:
        model = Task
        fields = ['titre', 'description', 'terminee', 'priorite', 'date_echeance', 'assigne_a']
        widgets = {
            'titre': forms.TextInput(attrs={'class': 'form-control', 'maxlength': '200'}),
            'description': forms.Textarea(attrs={'class': 'form-control', 'rows': 3}),
            'terminee': forms.CheckboxInput(attrs={'class': 'form-check-input'}),
            'priorite': forms.Select(attrs={'class': 'form-select'}),
            'date_echeance': forms.DateInput(attrs={'class': 'form-control', 'type': 'date'}),
            'assigne_a': forms.Select(attrs={'class': 'form-select'}),
        }

    def __init__(self, *args, **kwargs):
        user = kwargs.pop('user', None)
        super().__init__(*args, **kwargs)
        self.fields['assigne_a'].queryset = User.objects.all()
        self.fields['assigne_a'].required = False
        self.fields['assigne_a'].label = 'Assigner à'

class CongeForm(forms.ModelForm):
    class Meta:
        model = Conge
        fields = ['type_conge', 'date_debut', 'date_fin', 'motif']
        widgets = {
            'type_conge': forms.Select(attrs={'class': 'form-select'}),
            'date_debut': forms.DateInput(attrs={'class': 'form-control', 'type': 'date'}),
            'date_fin': forms.DateInput(attrs={'class': 'form-control', 'type': 'date'}),
            'motif': forms.Textarea(attrs={'class': 'form-control', 'rows': 3}),
        }

class CessionForm(forms.ModelForm):
    class Meta:
        model = CessionTache
        fields = ['cede_a', 'motif', 'urgent']
        widgets = {
            'cede_a': forms.Select(attrs={'class': 'form-select'}),
            'motif': forms.Textarea(attrs={'class': 'form-control', 'rows': 3}),
            'urgent': forms.CheckboxInput(attrs={'class': 'form-check-input'}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['cede_a'].queryset = User.objects.all()
        self.fields['cede_a'].label = 'Céder à'

class DecalerDateForm(forms.ModelForm):
    class Meta:
        model = Task
        fields = ['date_echeance']
        widgets = {
            'date_echeance': forms.DateInput(attrs={'class': 'form-control', 'type': 'date'}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['date_echeance'].label = 'Nouvelle date limite'


        