from django.db import models
from django.contrib.auth.models import User

class Profile(models.Model):
    ROLE_CHOICES = [
        ('directeur', 'Directeur'),
        ('secretaire', 'Secrétaire'),
        ('user', 'Utilisateur'),
    ]
    user = models.OneToOneField(User, on_delete=models.CASCADE)
    role = models.CharField(max_length=20, choices=ROLE_CHOICES, default='user')

    def __str__(self):
        return f"{self.user.username} - {self.role}"

    def is_directeur(self):
        return self.role == 'directeur'

    def is_secretaire(self):
        return self.role == 'secretaire'

    def is_user(self):
        return self.role == 'user'


class Task(models.Model):
    PRIORITE_CHOICES = [
        ('basse', 'Basse'),
        ('normale', 'Normale'),
        ('haute', 'Haute'),
        ('urgente', 'Urgente'),
    ]
    VALIDATION_CHOICES = [
        ('en_attente', 'En attente'),
        ('validee', 'Validée'),
        ('rejetee', 'Rejetée'),
    ]
    user                   = models.ForeignKey(User, on_delete=models.CASCADE, related_name='tasks_creees')
    assigne_a              = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True, related_name='tasks_assignees')
    titre                  = models.CharField(max_length=200)
    description            = models.TextField(blank=True, null=True)
    terminee               = models.BooleanField(default=False)
    statut_validation      = models.CharField(max_length=20, choices=VALIDATION_CHOICES, default='en_attente')
    valide_par             = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True, related_name='tasks_validees')
    commentaire_validation = models.TextField(blank=True, null=True)
    priorite               = models.CharField(max_length=10, choices=PRIORITE_CHOICES, default='normale')
    date_echeance          = models.DateField(blank=True, null=True)
    date_creation          = models.DateTimeField(auto_now_add=True)
    date_modification      = models.DateTimeField(auto_now=True)
    decalee                = models.BooleanField(default=False)  # ← NOUVEAU

    def __str__(self):
        return self.titre

    def is_en_retard(self):
        from django.utils import timezone
        if self.date_echeance and not self.terminee:
            return self.date_echeance < timezone.now().date()
        return False

    def is_urgente(self):
        return self.priorite == 'urgente'

    class Meta:
        ordering = ['-date_creation']


class Conge(models.Model):
    STATUT_CHOICES = [
        ('en_attente', 'En attente'),
        ('accepte', 'Accepté'),
        ('refuse', 'Refusé'),
    ]
    TYPE_CHOICES = [
        ('annuel', 'Congé annuel'),
        ('maladie', 'Congé maladie'),
        ('urgent', 'Congé urgent'),
        ('autre', 'Autre'),
    ]
    user         = models.ForeignKey(User, on_delete=models.CASCADE, related_name='conges')
    type_conge   = models.CharField(max_length=20, choices=TYPE_CHOICES, default='annuel')
    date_debut   = models.DateField()
    date_fin     = models.DateField()
    motif        = models.TextField()
    statut       = models.CharField(max_length=20, choices=STATUT_CHOICES, default='en_attente')
    commentaire  = models.TextField(blank=True, null=True)
    date_demande = models.DateTimeField(auto_now_add=True)
    valide_par   = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True, related_name='conges_valides')

    def __str__(self):
        return f"{self.user.username} - {self.type_conge} ({self.statut})"

    def nombre_jours(self):
        return (self.date_fin - self.date_debut).days + 1

    class Meta:
        ordering = ['-date_demande']


class CessionTache(models.Model):
    tache        = models.ForeignKey(Task, on_delete=models.CASCADE, related_name='cessions')
    cede_par     = models.ForeignKey(User, on_delete=models.CASCADE, related_name='cessions_donnees')
    cede_a       = models.ForeignKey(User, on_delete=models.CASCADE, related_name='cessions_recues')
    motif        = models.TextField()
    date_cession = models.DateTimeField(auto_now_add=True)
    urgent       = models.BooleanField(default=False)

    def __str__(self):
        return f"{self.tache.titre} → {self.cede_a.username}"

    class Meta:
        ordering = ['-date_cession']


class Notification(models.Model):
    TYPE_CHOICES = [
        ('tache_assignee', 'Tâche assignée'),
        ('tache_urgente',  'Tâche urgente'),
        ('tache_terminee', 'Tâche terminée'),
        ('tache_validee',  'Tâche validée'),
        ('tache_rejetee',  'Tâche rejetée'),
        ('tache_cedee',    'Tâche cédée'),
        ('conge_demande',  'Congé demandé'),
        ('conge_accepte',  'Congé accepté'),
        ('conge_refuse',   'Congé refusé'),
    ]
    destinataire  = models.ForeignKey(User, on_delete=models.CASCADE, related_name='notifications')
    expediteur    = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True, related_name='notifications_envoyees')
    type_notif    = models.CharField(max_length=30, choices=TYPE_CHOICES)
    message       = models.TextField()
    lien          = models.CharField(max_length=200, blank=True, null=True)
    lue           = models.BooleanField(default=False)
    date_creation = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"→ {self.destinataire.username}: {self.message[:50]}"

    class Meta:
        ordering = ['-date_creation']