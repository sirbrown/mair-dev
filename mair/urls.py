from django.urls import path, re_path

from gazda import account_views, views

urlpatterns = [
    path("", views.home, name="home"),
    path("regisztracio/", views.setup, name="setup"),
    path("belepes/", views.sign_in, name="login"),
    path("belepes/regisztracio/", views.register_user, name="register_user"),
    path("kilepes/", views.sign_out, name="logout"),
    path("felhasznalok/", account_views.accounts, name="accounts"),
    path("felhasznalok/<int:pk>/szerep/", account_views.change_account, name="account_role"),
    path("felhasznalok/<int:pk>/jelszo/", account_views.change_account, name="account_password"),
    path("felhasznalok/<int:pk>/inaktivalas/", account_views.change_account, name="account_disable"),
    path("felhasznalok/<int:pk>/reaktivalas/", account_views.change_account, name="account_reactivate"),
    path("felhasznalok/<int:pk>/torles/", account_views.change_account, name="account_delete"),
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
