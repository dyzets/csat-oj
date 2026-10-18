from django.conf import settings
from django.contrib.auth.models import Group, Permission
from django.test import TestCase, override_settings
from django.urls import reverse

from judge.models import Organization
from judge.models.tests.util import create_organization, create_user


@override_settings(GROUP_PERMISSION_FOR_ORG_ADMIN='Test organization administrators', VNOJ_ORGANIZATION_ADMIN_LIMIT=3)
class OrganizationCreationTestCase(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.creator = create_user('org_creator', user_permissions=('add_organization',))
        cls.other_user = create_user('other_user')

    def create_organization(self, user=None, **data):
        self.client.force_login(user or self.creator)
        payload = {'name': 'Classroom', 'slug': 'classroom', 'about': 'Programming practice'}
        payload.update(data)
        return self.client.post(reverse('organization_create'), payload)

    def test_authorized_creator_owns_organization_without_preconfigured_group(self):
        self.assertFalse(Group.objects.filter(name=settings.GROUP_PERMISSION_FOR_ORG_ADMIN).exists())

        response = self.create_organization()

        self.assertEqual(response.status_code, 302)
        organization = Organization.objects.get(slug='classroom')
        self.assertEqual(response.url, organization.get_absolute_url())
        self.assertTrue(organization.admins.filter(pk=self.creator.profile.pk).exists())
        self.assertTrue(organization.members.filter(pk=self.creator.profile.pk).exists())
        group = Group.objects.get(name=settings.GROUP_PERMISSION_FOR_ORG_ADMIN)
        self.assertTrue(self.creator.groups.filter(pk=group.pk).exists())
        self.assertFalse(group.permissions.exists())
        self.assertFalse(self.creator.is_staff)
        self.assertFalse(self.creator.is_superuser)

    def test_ordinary_user_cannot_create_organization(self):
        response = self.create_organization(user=self.other_user)

        self.assertEqual(response.status_code, 403)
        self.assertFalse(Organization.objects.filter(slug='classroom').exists())

    def test_creator_cannot_assign_other_admins_or_credit(self):
        response = self.create_organization(
            admins=[self.other_user.profile.pk], paid_credit='999', monthly_free_credit_limit='999',
        )

        self.assertEqual(response.status_code, 302)
        organization = Organization.objects.get(slug='classroom')
        self.assertQuerySetEqual(organization.admins.all(), [self.creator.profile], ordered=False)
        self.assertEqual(organization.paid_credit, 0)
        self.assertEqual(organization.monthly_free_credit_limit, settings.VNOJ_MONTHLY_FREE_CREDIT)

    def test_existing_group_permissions_are_preserved(self):
        group = Group.objects.create(name=settings.GROUP_PERMISSION_FOR_ORG_ADMIN)
        permission = Permission.objects.get(content_type__app_label='judge', codename='create_organization_problem')
        group.permissions.add(permission)

        response = self.create_organization()

        self.assertEqual(response.status_code, 302)
        self.assertQuerySetEqual(group.permissions.all(), [permission], ordered=False)
        self.assertTrue(self.creator.groups.filter(pk=group.pk).exists())

    def test_creator_limit_is_enforced(self):
        for index in range(settings.VNOJ_ORGANIZATION_ADMIN_LIMIT):
            create_organization('existing_%d' % index, admins=(self.creator.username,))

        response = self.create_organization()

        self.assertEqual(response.status_code, 403)
        self.assertFalse(Organization.objects.filter(slug='classroom').exists())

    def test_explicit_unlimited_permission_bypasses_creator_limit(self):
        permission = Permission.objects.get(content_type__app_label='judge', codename='spam_organization')
        self.creator.user_permissions.add(permission)
        for index in range(settings.VNOJ_ORGANIZATION_ADMIN_LIMIT):
            create_organization('existing_%d' % index, admins=(self.creator.username,))

        response = self.create_organization()

        self.assertEqual(response.status_code, 302)
        self.assertTrue(Organization.objects.get(slug='classroom').admins.filter(pk=self.creator.profile.pk).exists())
