from django.conf import settings


def application_version(request):
    return {"mair_version": settings.MAIR_VERSION}
