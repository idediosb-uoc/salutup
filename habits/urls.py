from django.urls import path
from . import views
from django.conf import settings
from django.conf.urls.static import static


urlpatterns = [
    path('', views.home, name='home'),
    path('dashboard/', views.dashboard, name='dashboard'),
    path('register/', views.register_view, name='register'),
    path('login/', views.login_view, name='login'),
    path('logout/', views.logout_view, name='logout'),
    path('habit/update/<int:tracking_id>/<str:action>/', views.update_habit, name='update_habit'),
    path('habit/progress/<int:tracking_id>/',views.set_habit_progress,name='set_habit_progress'),
    #utilitza la id del tracking per generar el detall
    path('habit/<int:tracking_id>/', views.habit_detail, name='habit_detail'),
    path('edit-habits/', views.edit_habits, name='edit_habits'),
    path('estadistiques/', views.estadistiques, name='estadistiques'),
    path('contacte/', views.contacte, name='contacte'),
    path('habit/delete/<int:habit_id>/',views.delete_habit,name='delete_habit'),
    path('habit/edit/<int:tracking_id>/', views.edit_habit, name='edit_habit'),
    
]

#arxius estatics
urlpatterns += static(settings.STATIC_URL, document_root=settings.STATIC_ROOT)