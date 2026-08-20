# -*- coding: utf-8 -*-
import importlib
import os

from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.test import (
    Client as HttpClient,
    TestCase,
    modify_settings,
    override_settings,
)


class ReverseProxyAuthTestCase(TestCase):
    """
    Notes:
        - A class method cannot be used to establish the HTTP client because of the
          settings overrides required for these tests.
        - Overriding the `REVERSE_PROXY_AUTH` environment variable directly is not
          possible because environments variables are only evaluated once for the run.
    """

    def test_remote_user_authentication_disabled(self):
        call_command("migrate", verbosity=0)
        c = HttpClient()
        response = c.get("/welcome/", HTTP_REMOTE_USER="admin", follow=True)
        self.assertRedirects(response, "/login/?next=/welcome/")

    @modify_settings(
        MIDDLEWARE={"append": "babybuddy.middleware.CustomRemoteUser"},
        AUTHENTICATION_BACKENDS={"append": "babybuddy.backends.RemoteUserBackend"},
    )
    def test_remote_user_authentication_enabled(self):
        call_command("migrate", verbosity=0)
        c = HttpClient()
        response = c.get("/welcome/", HTTP_REMOTE_USER="admin")
        self.assertEqual(response.status_code, 200)

    @modify_settings(
        MIDDLEWARE={"append": "babybuddy.middleware.CustomRemoteUser"},
        AUTHENTICATION_BACKENDS={"append": "babybuddy.backends.RemoteUserBackend"},
    )
    def test_remote_user_can_access_permission_gated_views(self):
        """
        A user created by remote authentication must be able to use the
        application, not just log in to it.
        """
        call_command("migrate", verbosity=0)
        c = HttpClient()
        response = c.get("/children/", HTTP_REMOTE_USER="rpuser")
        self.assertEqual(response.status_code, 200)

    @modify_settings(
        MIDDLEWARE={"append": "babybuddy.middleware.CustomRemoteUser"},
        AUTHENTICATION_BACKENDS={"append": "babybuddy.backends.RemoteUserBackend"},
    )
    def test_remote_user_created_as_superuser(self):
        call_command("migrate", verbosity=0)
        c = HttpClient()
        c.get("/welcome/", HTTP_REMOTE_USER="rpuser")
        user = get_user_model().objects.get(username="rpuser")
        self.assertTrue(user.is_superuser)
        self.assertFalse(user.is_staff)
        self.assertFalse(
            user.groups.filter(
                name=settings.BABY_BUDDY["READ_ONLY_GROUP_NAME"]
            ).exists()
        )

    @modify_settings(
        MIDDLEWARE={"append": "babybuddy.middleware.CustomRemoteUser"},
        AUTHENTICATION_BACKENDS={"append": "babybuddy.backends.RemoteUserBackend"},
    )
    @override_settings(
        BABY_BUDDY={
            **settings.BABY_BUDDY,
            "REVERSE_PROXY_AUTH_READ_ONLY": True,
        }
    )
    def test_remote_user_created_as_read_only(self):
        call_command("migrate", verbosity=0)
        c = HttpClient()
        c.get("/welcome/", HTTP_REMOTE_USER="rouser")
        user = get_user_model().objects.get(username="rouser")
        self.assertFalse(user.is_superuser)
        self.assertTrue(
            user.groups.filter(
                name=settings.BABY_BUDDY["READ_ONLY_GROUP_NAME"]
            ).exists()
        )

    @modify_settings(
        MIDDLEWARE={"append": "babybuddy.middleware.CustomRemoteUser"},
        AUTHENTICATION_BACKENDS={"append": "babybuddy.backends.RemoteUserBackend"},
    )
    def test_existing_remote_user_is_not_reconfigured(self):
        """
        `configure_user` must only apply to newly created users so that
        administrator changes are not reverted on subsequent logins.
        """
        call_command("migrate", verbosity=0)
        user = get_user_model().objects.create_user(
            username="existing", password="unused"
        )
        c = HttpClient()
        c.get("/welcome/", HTTP_REMOTE_USER="existing")
        user.refresh_from_db()
        self.assertFalse(user.is_superuser)

    def test_remote_user_middleware_runs_before_user_settings_middleware(self):
        """
        `CustomRemoteUser` must authenticate the request before the middleware
        that reads `request.user`, otherwise the user's timezone and language
        are silently ignored under `REVERSE_PROXY_AUTH`.
        """
        from babybuddy.settings import base

        original = os.environ.get("REVERSE_PROXY_AUTH")
        os.environ["REVERSE_PROXY_AUTH"] = "True"
        try:
            importlib.reload(base)
            middleware = base.MIDDLEWARE
            remote_user = middleware.index("babybuddy.middleware.CustomRemoteUser")

            self.assertGreater(
                remote_user,
                middleware.index(
                    "django.contrib.auth.middleware.AuthenticationMiddleware"
                ),
            )
            self.assertLess(
                remote_user,
                middleware.index("babybuddy.middleware.UserTimezoneMiddleware"),
            )
            self.assertLess(
                remote_user,
                middleware.index("babybuddy.middleware.UserLanguageMiddleware"),
            )
        finally:
            if original is None:
                del os.environ["REVERSE_PROXY_AUTH"]
            else:
                os.environ["REVERSE_PROXY_AUTH"] = original
            importlib.reload(base)
