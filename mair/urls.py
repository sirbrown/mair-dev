from django.urls import path

from gazda import views

urlpatterns = [
    path("", views.home, name="home"),
    path("regisztracio/", views.setup, name="setup"),
    path("belepes/", views.sign_in, name="login"),
    path("kilepes/", views.sign_out, name="logout"),
    path("felhasznalok/uj/", views.new_user, name="new_user"),
    path("profil/", views.profile, name="profile"),
]

handler400 = "gazda.views.bad_request"
handler403 = "gazda.views.forbidden"
handler404 = "gazda.views.not_found"
handler500 = "gazda.views.server_error"
