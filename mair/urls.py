from django.urls import path, re_path

from gazda import views

urlpatterns = [
    path("", views.home, name="home"),
    path("regisztracio/", views.setup, name="setup"),
    path("belepes/", views.sign_in, name="login"),
    path("belepes/regisztracio/", views.register_user, name="register_user"),
    path("kilepes/", views.sign_out, name="logout"),
    path("felhasznalok/uj/", views.new_user, name="new_user"),
    path("adminisztracio/konfiguracio/", views.configuration, name="configuration"),
    path("meghivas/<str:token>/", views.redeem_invitation, name="redeem_invitation"),
    re_path(r"^meghivas/.*$", views.redeem_invitation, {"token": ""}),
    path("profil/", views.profile, name="profile"),
]

handler400 = "gazda.views.bad_request"
handler403 = "gazda.views.forbidden"
handler404 = "gazda.views.not_found"
handler500 = "gazda.views.server_error"
