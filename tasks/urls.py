from django.urls import path
from . import views

urlpatterns = [
    path('login/', views.login_view, name='login'),
    path('register/', views.register_view, name='register'),
    path('logout/', views.logout_view, name='logout'),
    path('tasks/', views.task_list, name='task_list'),
    path('tasks/create/', views.task_create, name='task_create'),
    path('tasks/update/<int:pk>/', views.task_update, name='task_update'),
    path('tasks/delete/<int:pk>/', views.task_delete, name='task_delete'),
    path('tasks/toggle/<int:pk>/', views.task_toggle, name='task_toggle'),
    path('tasks/ceder/<int:pk>/', views.task_ceder, name='task_ceder'),
    path('tasks/decaler/<int:pk>/', views.task_decaler, name='task_decaler'),
    path('tasks/valider/<int:pk>/', views.task_valider, name='task_valider'),
    path('tasks/a-valider/', views.tasks_a_valider, name='tasks_a_valider'),
    path('conges/', views.conge_list, name='conge_list'),
    path('conges/create/', views.conge_create, name='conge_create'),
    path('conges/valider/<int:pk>/', views.conge_valider, name='conge_valider'),
    path('dashboard/', views.dashboard, name='dashboard'),
    path('notifications/', views.notifications_list, name='notifications_list'),
    path('notifications/<int:pk>/lire/', views.notification_lire, name='notification_lire'),
]