# -*- coding: utf-8 -*-
from django.conf import settings
from django.contrib.auth.backends import RemoteUserBackend as DjangoRemoteUserBackend
from django.contrib.auth.models import Group


class RemoteUserBackend(DjangoRemoteUserBackend):
    """
    Authentication backend used for remote authentication when
    `REVERSE_PROXY_AUTH` is True.

    Django's `RemoteUserBackend` creates unknown users on their first
    authenticated request but leaves `configure_user` as a no-op. Such users
    have no permissions, no groups and are not superusers, so every view using
    `PermissionRequiredMixin` rejects them and Baby Buddy appears empty until an
    administrator edits the user by hand.

    Apply the same defaults used by `BabyBuddyUserForm` and the `createuser`
    management command so that a remote-provisioned user is equivalent to one
    created through the user interface.

    Note that `is_superuser` and `is_staff` are independent in Baby Buddy. This
    backend never sets `is_staff`, so remote users cannot reach the Django admin
    site or the user management views, which are gated on `is_staff` by
    `StaffOnlyMixin` rather than on permissions. Promoting a user to staff
    remains a manual action for an administrator.
    """

    def configure_user(self, request, user, created=True):
        # `configure_user` runs on every login, not only on user creation.
        # Only configure new users so that administrator changes are kept.
        if not created:
            return user

        if settings.BABY_BUDDY["REVERSE_PROXY_AUTH_READ_ONLY"]:
            user.is_superuser = False
            user.save()
            group = Group.objects.get(name=settings.BABY_BUDDY["READ_ONLY_GROUP_NAME"])
            user.groups.add(group)
        else:
            # All non-read only Baby Buddy users are superusers.
            user.is_superuser = True
            user.save()

        return user
