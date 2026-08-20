# -*- coding: utf-8 -*-
import importlib
import os

from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.test import Client as HttpClient, TestCase, modify_settings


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
        AUTHENTICATION_BACKENDS={
            "append": "django.contrib.auth.backends.RemoteUserBackend"
        },
    )
    def test_remote_user_authentication_enabled(self):
        call_command("migrate", verbosity=0)
        c = HttpClient()
        response = c.get("/welcome/", HTTP_REMOTE_USER="admin")
        self.assertEqual(response.status_code, 200)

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
