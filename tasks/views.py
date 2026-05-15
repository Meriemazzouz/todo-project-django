from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth import login, logout
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.contrib.auth.forms import AuthenticationForm
from django.contrib.auth.models import User
from django.utils import timezone
from django.db.models import Q
from datetime import timedelta
from .models import Task, Profile, Conge, CessionTache, Notification
from .forms import CongeForm, TaskForm, RegisterForm, CessionForm, DecalerDateForm


def get_profile(user):
    profile, created = Profile.objects.get_or_create(user=user)
    return profile

def get_visible_tasks(user, profile):
    if profile.is_directeur():
        return Task.objects.all()
    elif profile.is_secretaire():
        return Task.objects.all()
    else:
        return Task.objects.filter(assigne_a=user)

def creer_notification(destinataire, type_notif, message, expediteur=None, lien=None):
    Notification.objects.create(
        destinataire=destinataire,
        expediteur=expediteur,
        type_notif=type_notif,
        message=message,
        lien=lien,
    )

# ─── Authentification ───────────────────────────────────────────

def register_view(request):
    if request.method == 'POST':
        form = RegisterForm(request.POST)
        if form.is_valid():
            user = form.save()
            role = form.cleaned_data.get('role')
            Profile.objects.create(user=user, role=role)
            login(request, user)
            messages.success(request, f'Compte créé ! Bienvenue {user.username} 🎉')
            return redirect('task_list')
    else:
        form = RegisterForm()
    return render(request, 'tasks/register.html', {'form': form})

def login_view(request):
    if request.method == 'POST':
        form = AuthenticationForm(data=request.POST)
        if form.is_valid():
            login(request, form.get_user())
            return redirect('task_list')
        else:
            messages.error(request, 'Identifiants incorrects.')
    else:
        form = AuthenticationForm()
    return render(request, 'tasks/login.html', {'form': form})

def logout_view(request):
    logout(request)
    return redirect('login')

# ─── Notifications ──────────────────────────────────────────────

@login_required
def notifications_list(request):
    notifs = Notification.objects.filter(destinataire=request.user)
    notifs.filter(lue=False).update(lue=True)
    return render(request, 'tasks/notifications.html', {'notifications': notifs})

@login_required
def notification_lire(request, pk):
    notif = get_object_or_404(Notification, pk=pk, destinataire=request.user)
    notif.lue = True
    notif.save()
    if notif.lien:
        return redirect(notif.lien)
    return redirect('notifications_list')

# ─── Tâches ─────────────────────────────────────────────────────

@login_required
def task_list(request):
    profile = get_profile(request.user)
    today = timezone.now().date()
    tasks = get_visible_tasks(request.user, profile)

    recherche = request.GET.get('recherche', '')
    if recherche:
        tasks = tasks.filter(
            Q(titre__icontains=recherche) | Q(description__icontains=recherche)
        )

    filtre = request.GET.get('filtre', 'tous')
    if filtre == 'terminees':
        tasks = tasks.filter(terminee=True)
    elif filtre == 'en_cours':
        tasks = tasks.filter(terminee=False)
    elif filtre == 'urgentes':
        tasks = tasks.filter(priorite='urgente')
    elif filtre == 'en_retard':
        tasks = tasks.filter(terminee=False, date_echeance__lt=today)

    date_debut = request.GET.get('date_debut', '')
    date_fin = request.GET.get('date_fin', '')
    if date_debut:
        tasks = tasks.filter(date_echeance__gte=date_debut)
    if date_fin:
        tasks = tasks.filter(date_echeance__lte=date_fin)

    tri = request.GET.get('tri', '-date_creation')
    if tri in ['titre', '-titre', 'date_creation', '-date_creation', 'priorite', 'date_echeance']:
        tasks = tasks.order_by(tri)

    base_tasks = get_visible_tasks(request.user, profile)
    alertes = []
    retard = base_tasks.filter(terminee=False, date_echeance__lt=today)
    urgentes = base_tasks.filter(terminee=False, priorite='urgente')
    conges_attente = Conge.objects.filter(statut='en_attente')
    tasks_a_valider = base_tasks.filter(terminee=True, statut_validation='en_attente')

    if retard.exists():
        alertes.append({'type': 'danger', 'msg': f'⚠️ {retard.count()} tâche(s) en retard !'})
    if urgentes.exists():
        alertes.append({'type': 'warning', 'msg': f'🔴 {urgentes.count()} tâche(s) urgente(s) !'})
    if profile.is_directeur() and conges_attente.exists():
        alertes.append({'type': 'info', 'msg': f'📋 {conges_attente.count()} demande(s) de congé en attente !'})
    if profile.is_directeur() and tasks_a_valider.exists():
        alertes.append({'type': 'success', 'msg': f'👑 {tasks_a_valider.count()} tâche(s) en attente de validation !'})

    from django.core.paginator import Paginator
    paginator = Paginator(tasks, 10)
    tasks_page = paginator.get_page(request.GET.get('page', 1))

    # ─── Badges cédée et décalée ────────────────────────────────
    for task in tasks_page.object_list:
        derniere_cession = task.cessions.first()
        task.cedee_a = derniere_cession.cede_a.username if derniere_cession else None

    notifs_non_lues = Notification.objects.filter(
        destinataire=request.user, lue=False
    ).count()

    context = {
        'tasks': tasks_page,
        'profile': profile,
        'alertes': alertes,
        'total': base_tasks.count(),
        'tasks_terminees': base_tasks.filter(terminee=True).count(),
        'tasks_en_cours': base_tasks.filter(terminee=False).count(),
        'tasks_urgentes': base_tasks.filter(priorite='urgente', terminee=False).count(),
        'tasks_en_retard': retard.count(),
        'recherche': recherche,
        'filtre': filtre,
        'tri': tri,
        'date_debut': date_debut,
        'date_fin': date_fin,
        'notifs_non_lues': notifs_non_lues,
    }
    return render(request, 'tasks/task_list.html', context)

@login_required
def task_create(request):
    profile = get_profile(request.user)
    if not profile.is_secretaire():
        messages.error(request, '⛔ Seule la secrétaire peut créer des tâches.')
        return redirect('task_list')
    if request.method == 'POST':
        form = TaskForm(request.POST, user=request.user)
        if form.is_valid():
            task = form.save(commit=False)
            task.user = request.user
            task.save()
            if task.assigne_a:
                creer_notification(
                    destinataire=task.assigne_a,
                    expediteur=request.user,
                    type_notif='tache_assignee',
                    message=f'📌 La tâche "{task.titre}" vous a été assignée par {request.user.username}.',
                    lien='/tasks/'
                )
                if task.priorite == 'urgente':
                    creer_notification(
                        destinataire=task.assigne_a,
                        expediteur=request.user,
                        type_notif='tache_urgente',
                        message=f'🔴 Attention ! La tâche "{task.titre}" est URGENTE !',
                        lien='/tasks/'
                    )
            messages.success(request, '✅ Tâche ajoutée avec succès !')
            return redirect('task_list')
    else:
        form = TaskForm(user=request.user)
    return render(request, 'tasks/task_form.html', {
        'form': form,
        'titre_page': 'Ajouter une tâche'
    })

@login_required
def task_update(request, pk):
    task = get_object_or_404(Task, pk=pk)
    profile = get_profile(request.user)
    if not profile.is_secretaire():
        return render(request, 'tasks/403.html', status=403)
    ancien_assigne = task.assigne_a
    if request.method == 'POST':
        form = TaskForm(request.POST, instance=task, user=request.user)
        if form.is_valid():
            task = form.save()
            if task.assigne_a and task.assigne_a != ancien_assigne:
                creer_notification(
                    destinataire=task.assigne_a,
                    expediteur=request.user,
                    type_notif='tache_assignee',
                    message=f'📌 La tâche "{task.titre}" vous a été assignée par {request.user.username}.',
                    lien='/tasks/'
                )
            messages.success(request, '✏️ Tâche modifiée avec succès !')
            return redirect('task_list')
    else:
        form = TaskForm(instance=task, user=request.user)
    return render(request, 'tasks/task_form.html', {
        'form': form,
        'titre_page': 'Modifier la tâche'
    })

@login_required
def task_delete(request, pk):
    task = get_object_or_404(Task, pk=pk)
    profile = get_profile(request.user)
    if not profile.is_secretaire():
        return render(request, 'tasks/403.html', status=403)
    task.delete()
    messages.success(request, '🗑️ Tâche supprimée.')
    return redirect('task_list')

@login_required
def task_toggle(request, pk):
    task = get_object_or_404(Task, pk=pk)
    profile = get_profile(request.user)
    if not profile.is_user() or task.assigne_a != request.user:
        messages.error(request, '⛔ Seul l\'utilisateur assigné peut changer le statut.')
        return redirect('task_list')
    task.terminee = not task.terminee
    task.statut_validation = 'en_attente'
    task.save()
    if task.terminee:
        directeurs = Profile.objects.filter(role='directeur')
        for d in directeurs:
            creer_notification(
                destinataire=d.user,
                expediteur=request.user,
                type_notif='tache_terminee',
                message=f'✅ {request.user.username} a terminé la tâche "{task.titre}". En attente de validation.',
                lien='/tasks/a-valider/'
            )
        if task.user:
            creer_notification(
                destinataire=task.user,
                expediteur=request.user,
                type_notif='tache_terminee',
                message=f'✅ {request.user.username} a marqué la tâche "{task.titre}" comme terminée.',
                lien='/tasks/'
            )
    messages.success(request, '✅ Statut mis à jour !')
    return redirect('task_list')

@login_required
def task_valider(request, pk):
    profile = get_profile(request.user)
    if not profile.is_directeur():
        return render(request, 'tasks/403.html', status=403)
    task = get_object_or_404(Task, pk=pk)
    if request.method == 'POST':
        action = request.POST.get('action')
        commentaire = request.POST.get('commentaire', '')
        if action == 'valider':
            task.statut_validation = 'validee'
            task.valide_par = request.user
            task.commentaire_validation = commentaire
            task.save()
            messages.success(request, f'✅ Tâche "{task.titre}" validée !')
            if task.assigne_a:
                creer_notification(
                    destinataire=task.assigne_a,
                    expediteur=request.user,
                    type_notif='tache_validee',
                    message=f'👑 Votre tâche "{task.titre}" a été validée par le directeur. {commentaire}',
                    lien='/tasks/'
                )
            if task.user:
                creer_notification(
                    destinataire=task.user,
                    expediteur=request.user,
                    type_notif='tache_validee',
                    message=f'👑 La tâche "{task.titre}" a été validée par le directeur.',
                    lien='/tasks/'
                )
        elif action == 'rejeter':
            task.statut_validation = 'rejetee'
            task.terminee = False
            task.valide_par = request.user
            task.commentaire_validation = commentaire
            task.save()
            messages.warning(request, f'❌ Tâche "{task.titre}" rejetée !')
            if task.assigne_a:
                creer_notification(
                    destinataire=task.assigne_a,
                    expediteur=request.user,
                    type_notif='tache_rejetee',
                    message=f'❌ Votre tâche "{task.titre}" a été rejetée. Raison : {commentaire}',
                    lien='/tasks/'
                )
            if task.user:
                creer_notification(
                    destinataire=task.user,
                    expediteur=request.user,
                    type_notif='tache_rejetee',
                    message=f'❌ La tâche "{task.titre}" a été rejetée par le directeur. Raison : {commentaire}',
                    lien='/tasks/'
                )
        return redirect('tasks_a_valider')
    return render(request, 'tasks/task_valider.html', {'task': task})

@login_required
def tasks_a_valider(request):
    profile = get_profile(request.user)
    if not profile.is_directeur():
        return render(request, 'tasks/403.html', status=403)
    tasks = Task.objects.filter(terminee=True, statut_validation='en_attente')
    return render(request, 'tasks/tasks_a_valider.html', {'tasks': tasks})

@login_required
def task_ceder(request, pk):
    task = get_object_or_404(Task, pk=pk)
    profile = get_profile(request.user)
    if not profile.is_secretaire():
        return render(request, 'tasks/403.html', status=403)
    if request.method == 'POST':
        form = CessionForm(request.POST)
        if form.is_valid():
            cession = form.save(commit=False)
            cession.tache = task
            cession.cede_par = request.user
            cession.save()
            ancien_assigne = task.assigne_a
            task.assigne_a = cession.cede_a
            task.save()
            creer_notification(
                destinataire=cession.cede_a,
                expediteur=request.user,
                type_notif='tache_cedee',
                message=f'🔄 La tâche "{task.titre}" vous a été cédée par {request.user.username}. Motif : {cession.motif}',
                lien='/tasks/'
            )
            if ancien_assigne and ancien_assigne != cession.cede_a:
                creer_notification(
                    destinataire=ancien_assigne,
                    expediteur=request.user,
                    type_notif='tache_cedee',
                    message=f'🔄 La tâche "{task.titre}" a été cédée à {cession.cede_a.username}.',
                    lien='/tasks/'
                )
            messages.success(request, f'✅ Tâche cédée à {cession.cede_a.username} !')
            return redirect('task_list')
    else:
        form = CessionForm()
    return render(request, 'tasks/task_ceder.html', {'form': form, 'task': task})

@login_required
def task_decaler(request, pk):
    task = get_object_or_404(Task, pk=pk)
    profile = get_profile(request.user)
    if not profile.is_secretaire():
        return render(request, 'tasks/403.html', status=403)
    if request.method == 'POST':
        form = DecalerDateForm(request.POST, instance=task)
        if form.is_valid():
            form.save()
            if task.assigne_a:
                creer_notification(
                    destinataire=task.assigne_a,
                    expediteur=request.user,
                    type_notif='tache_assignee',
                    message=f'📅 La date limite de la tâche "{task.titre}" a été modifiée au {task.date_echeance}.',
                    lien='/tasks/'
                )
            messages.success(request, '📅 Date limite mise à jour !')
            return redirect('task_list')
    else:
        form = DecalerDateForm(instance=task)
    return render(request, 'tasks/task_decaler.html', {'form': form, 'task': task})

# ─── Congés ─────────────────────────────────────────────────────

@login_required
def conge_list(request):
    profile = get_profile(request.user)
    if profile.is_directeur() or profile.is_secretaire():
        conges = Conge.objects.all()
        conges_attente = conges.filter(statut='en_attente').count()
    else:
        conges = Conge.objects.filter(user=request.user)
        conges_attente = 0
    return render(request, 'tasks/conge_list.html', {
        'conges': conges,
        'profile': profile,
        'conges_attente': conges_attente,
    })

@login_required
def conge_create(request):
    profile = get_profile(request.user)
    if profile.is_directeur():
        messages.error(request, '⛔ Le directeur ne peut pas demander un congé.')
        return redirect('conge_list')
    if request.method == 'POST':
        form = CongeForm(request.POST)
        if form.is_valid():
            conge = form.save(commit=False)
            conge.user = request.user
            conge.save()
            directeurs = Profile.objects.filter(role='directeur')
            for d in directeurs:
                creer_notification(
                    destinataire=d.user,
                    expediteur=request.user,
                    type_notif='conge_demande',
                    message=f'🏖️ {request.user.username} a demandé un congé du {conge.date_debut} au {conge.date_fin}.',
                    lien='/conges/'
                )
            messages.success(request, '📋 Demande de congé envoyée avec succès !')
            return redirect('conge_list')
    else:
        form = CongeForm()
    return render(request, 'tasks/conge_form.html', {'form': form})

@login_required
def conge_valider(request, pk):
    profile = get_profile(request.user)
    if not profile.is_directeur():
        return render(request, 'tasks/403.html', status=403)
    conge = get_object_or_404(Conge, pk=pk)
    if request.method == 'POST':
        action = request.POST.get('action')
        commentaire = request.POST.get('commentaire', '')

        if action == 'accepter':
            conge.statut = 'accepte'
            conge.commentaire = commentaire
            conge.valide_par = request.user
            conge.save()

            creer_notification(
                destinataire=conge.user,
                expediteur=request.user,
                type_notif='conge_accepte',
                message=f'✅ Votre demande de congé du {conge.date_debut} au {conge.date_fin} a été acceptée ! {commentaire}',
                lien='/conges/'
            )

            taches_concernees = Task.objects.filter(
                assigne_a=conge.user,
                terminee=False,
                date_echeance__gte=conge.date_debut,
                date_echeance__lte=conge.date_fin,
            )

            nb_jours = conge.nombre_jours()
            taches_decalees = []

            for tache in taches_concernees:
                ancienne_date = tache.date_echeance
                tache.date_echeance = tache.date_echeance + timedelta(days=nb_jours)
                tache.decalee = True
                tache.save()
                taches_decalees.append(f'"{tache.titre}" : {ancienne_date} → {tache.date_echeance}')
                creer_notification(
                    destinataire=conge.user,
                    expediteur=request.user,
                    type_notif='tache_assignee',
                    message=f'📅 La date limite de votre tâche "{tache.titre}" a été automatiquement décalée au {tache.date_echeance} suite à votre congé.',
                    lien='/tasks/'
                )

            secretaires = Profile.objects.filter(role='secretaire')
            for s in secretaires:
                if taches_decalees:
                    detail = ' | '.join(taches_decalees)
                    creer_notification(
                        destinataire=s.user,
                        expediteur=request.user,
                        type_notif='tache_assignee',
                        message=f'📅 Congé de {conge.user.username} accepté ({conge.date_debut} → {conge.date_fin}). {len(taches_decalees)} tâche(s) décalée(s) : {detail}',
                        lien='/tasks/'
                    )
                else:
                    creer_notification(
                        destinataire=s.user,
                        expediteur=request.user,
                        type_notif='conge_accepte',
                        message=f'✅ Congé de {conge.user.username} accepté ({conge.date_debut} → {conge.date_fin}). Aucune tâche à décaler.',
                        lien='/conges/'
                    )

            taches_urgentes = Task.objects.filter(
                assigne_a=conge.user,
                terminee=False,
                priorite='urgente',
                date_echeance__gte=conge.date_debut,
            )

            if taches_urgentes.exists():
                users_en_conge = Conge.objects.filter(
                    statut='accepte',
                    date_debut__lte=conge.date_fin,
                    date_fin__gte=conge.date_debut,
                ).values_list('user_id', flat=True)

                users_disponibles = Profile.objects.filter(
                    role='user'
                ).exclude(
                    user=conge.user
                ).exclude(
                    user_id__in=users_en_conge
                )

                meilleur_user = None
                min_urgentes = float('inf')
                for p in users_disponibles:
                    nb = Task.objects.filter(
                        assigne_a=p.user,
                        terminee=False,
                        priorite='urgente'
                    ).count()
                    if nb < min_urgentes:
                        min_urgentes = nb
                        meilleur_user = p.user

                for s in secretaires:
                    if meilleur_user:
                        creer_notification(
                            destinataire=s.user,
                            expediteur=request.user,
                            type_notif='tache_urgente',
                            message=(
                                f'⚠️ {conge.user.username} est en congé du {conge.date_debut} au {conge.date_fin} '
                                f'et a {taches_urgentes.count()} tâche(s) urgente(s) non terminée(s). '
                                f'💡 Suggestion : céder à {meilleur_user.username} '
                                f'({min_urgentes} tâche(s) urgente(s) en cours). '
                                f'Allez sur la liste des tâches pour céder.'
                            ),
                            lien='/tasks/'
                        )
                    else:
                        creer_notification(
                            destinataire=s.user,
                            expediteur=request.user,
                            type_notif='tache_urgente',
                            message=(
                                f'⚠️ {conge.user.username} est en congé du {conge.date_debut} au {conge.date_fin} '
                                f'et a {taches_urgentes.count()} tâche(s) urgente(s). '
                                f'❗ Aucun utilisateur disponible trouvé. Veuillez gérer manuellement.'
                            ),
                            lien='/tasks/'
                        )

            messages.success(request, f'✅ Congé accepté ! {len(taches_decalees)} tâche(s) décalée(s).')

        elif action == 'refuser':
            conge.statut = 'refuse'
            conge.commentaire = commentaire
            conge.valide_par = request.user
            conge.save()
            messages.warning(request, f'❌ Congé de {conge.user.username} refusé !')
            creer_notification(
                destinataire=conge.user,
                expediteur=request.user,
                type_notif='conge_refuse',
                message=f'❌ Votre demande de congé du {conge.date_debut} au {conge.date_fin} a été refusée. Raison : {commentaire}',
                lien='/conges/'
            )

        return redirect('conge_list')
    return render(request, 'tasks/conge_valider.html', {'conge': conge})

# ─── Dashboard ──────────────────────────────────────────────────

@login_required
def dashboard(request):
    profile = get_profile(request.user)
    today = timezone.now().date()
    tasks = get_visible_tasks(request.user, profile)
    total = tasks.count()
    terminees = tasks.filter(terminee=True).count()
    en_cours = tasks.filter(terminee=False).count()
    urgentes = tasks.filter(priorite='urgente', terminee=False).count()
    en_retard = tasks.filter(terminee=False, date_echeance__lt=today).count()
    taux = round((terminees / total * 100), 1) if total > 0 else 0

    stats_users = []
    if profile.is_directeur():
        for user in User.objects.all():
            ut = tasks.filter(assigne_a=user)
            if ut.exists():
                stats_users.append({
                    'username': user.username,
                    'role': get_profile(user).role,
                    'total': ut.count(),
                    'terminees': ut.filter(terminee=True).count(),
                    'en_cours': ut.filter(terminee=False).count(),
                    'urgentes': ut.filter(priorite='urgente').count(),
                    'en_retard': ut.filter(terminee=False, date_echeance__lt=today).count(),
                })

    conges_stats = {
        'total': Conge.objects.filter(user=request.user).count() if not profile.is_directeur() else Conge.objects.count(),
        'en_attente': Conge.objects.filter(statut='en_attente').count() if profile.is_directeur() else Conge.objects.filter(user=request.user, statut='en_attente').count(),
        'acceptes': Conge.objects.filter(statut='accepte').count() if profile.is_directeur() else Conge.objects.filter(user=request.user, statut='accepte').count(),
    }

    stats_priorite = {
        'basse': tasks.filter(priorite='basse').count(),
        'normale': tasks.filter(priorite='normale').count(),
        'haute': tasks.filter(priorite='haute').count(),
        'urgente': tasks.filter(priorite='urgente').count(),
    }

    notifs_recentes = Notification.objects.filter(
        destinataire=request.user
    )[:5]

    context = {
        'profile': profile,
        'total': total,
        'terminees': terminees,
        'en_cours': en_cours,
        'urgentes': urgentes,
        'en_retard': en_retard,
        'taux': taux,
        'stats_users': stats_users,
        'stats_priorite': stats_priorite,
        'conges_stats': conges_stats,
        'notifs_recentes': notifs_recentes,
    }
    return render(request, 'tasks/dashboard.html', context)