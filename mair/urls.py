from django.urls import path, re_path

from gazda import account_views, invoice_views, views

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
    path("adozas/szamla-import/", invoice_views.archive_list, name="invoice_archive"),
    path("adozas/szamla-import/feltoltes/", invoice_views.upload, name="invoice_upload"),
    path("adozas/szamla-import/import/", invoice_views.run_import, name="invoice_run"),
    path("adozas/szamla-import/<int:pk>/letoltes/", invoice_views.download, name="invoice_download"),
    path("adozas/szamla-import/<int:pk>/torles/", invoice_views.archive_delete, name="archive_delete"),
    path("adozas/szamlak/", invoice_views.invoice_list, name="invoice_list"),
    path("adozas/szamlak/<int:pk>/", invoice_views.invoice_detail, name="invoice_detail"),
    path("adozas/szamlak/<int:pk>/torles/", invoice_views.invoice_delete, name="invoice_delete"),
    path("adozas/partnerek/", invoice_views.partner_list, name="partner_list"),
    path("adozas/partnerek/uj/", invoice_views.partner_form, name="partner_new"),
    path("adozas/partnerek/<int:pk>/", invoice_views.partner_edit, name="partner_edit"),
    path("adozas/partnerek/<int:pk>/torles/", invoice_views.partner_delete, name="partner_delete"),
    path("profil/", views.profile, name="profile"),
]

handler400 = "gazda.views.bad_request"
handler403 = "gazda.views.forbidden"
handler404 = "gazda.views.not_found"
handler500 = "gazda.views.server_error"
