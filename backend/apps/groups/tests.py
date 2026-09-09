from django.contrib.auth import get_user_model
from rest_framework.test import APITestCase

from .models import GroupJoinRequest, GroupMember, StudyGroup


class MembershipPermissionsTests(APITestCase):
    @classmethod
    def setUpTestData(cls):
        User = get_user_model()
        cls.owner = User.objects.create_user(username='owner', email='owner@example.com')
        cls.member = User.objects.create_user(username='member', email='member@example.com')
        cls.outsider = User.objects.create_user(username='outsider', email='outsider@example.com')
        cls.moderator = User.objects.create_user(username='moderator', email='moderator@example.com')
        cls.group = StudyGroup.objects.create(name='Public', slug='public', category='SSB', created_by=cls.owner)
        cls.private = StudyGroup.objects.create(name='Private', slug='private', category='SSB', created_by=cls.owner, is_private=True)
        cls.owner_membership = GroupMember.objects.create(group=cls.group, user=cls.owner, role='OWNER')
        cls.membership = GroupMember.objects.create(group=cls.group, user=cls.member)
        cls.mod_membership = GroupMember.objects.create(group=cls.group, user=cls.moderator, role='MODERATOR')
        GroupMember.objects.create(group=cls.private, user=cls.owner, role='OWNER')

    def test_member_cannot_self_promote_through_patch_or_put(self):
        self.client.force_authenticate(self.member)
        for method in ('patch', 'put'):
            for role in ('OWNER', 'MODERATOR'):
                with self.subTest(method=method, role=role):
                    response = getattr(self.client, method)(f'/api/group-members/{self.membership.pk}/', {'group': self.group.pk, 'role': role}, format='json')
                    self.assertEqual(response.status_code, 400)
                    self.membership.refresh_from_db()
                    self.assertEqual(self.membership.role, 'MEMBER')

    def test_create_cannot_assign_privileged_role(self):
        self.client.force_authenticate(self.outsider)
        for role in ('OWNER', 'MODERATOR'):
            response = self.client.post('/api/group-members/', {'group': self.group.pk, 'role': role}, format='json')
            self.assertEqual(response.status_code, 400)
        self.assertFalse(GroupMember.objects.filter(user=self.outsider).exists())

    def test_public_join_and_duplicate_create(self):
        self.client.force_authenticate(self.outsider)
        payload = {'group': self.group.pk}
        self.assertEqual(self.client.post('/api/group-members/', payload).status_code, 201)
        self.assertEqual(GroupMember.objects.get(user=self.outsider).role, 'MEMBER')
        self.assertEqual(self.client.post('/api/group-members/', payload).status_code, 400)

    def test_membership_cannot_move_to_private_group(self):
        self.client.force_authenticate(self.member)
        for method in ('patch', 'put'):
            response = getattr(self.client, method)(f'/api/group-members/{self.membership.pk}/', {'group': self.private.pk, 'role': 'MEMBER'}, format='json')
            self.assertEqual(response.status_code, 400)
        self.membership.refresh_from_db()
        self.assertEqual(self.membership.group_id, self.group.pk)

    def test_private_membership_requires_approval(self):
        self.client.force_authenticate(self.outsider)
        self.assertEqual(self.client.post('/api/group-members/', {'group': self.private.pk}).status_code, 403)
        self.assertEqual(self.client.post(f'/api/groups/{self.private.pk}/join/').status_code, 202)
        pending = GroupJoinRequest.objects.get(user=self.outsider, group=self.private)
        self.client.force_authenticate(self.owner)
        response = self.client.post(f'/api/groups/{self.private.pk}/join-requests/{pending.pk}/respond/', {'status': 'APPROVED'})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(GroupMember.objects.get(user=self.outsider, group=self.private).role, 'MEMBER')

    def test_owner_can_promote_and_demote_moderator(self):
        self.client.force_authenticate(self.owner)
        for role in ('MODERATOR', 'MEMBER'):
            response = self.client.patch(f'/api/group-members/{self.membership.pk}/', {'role': role})
            self.assertEqual(response.status_code, 200)
            self.membership.refresh_from_db()
            self.assertEqual(self.membership.role, role)

    def test_moderator_cannot_promote_member_or_remove_owner(self):
        self.client.force_authenticate(self.moderator)
        self.assertEqual(self.client.patch(f'/api/group-members/{self.membership.pk}/', {'role': 'MODERATOR'}).status_code, 400)
        self.assertEqual(self.client.delete(f'/api/group-members/{self.owner_membership.pk}/').status_code, 403)

    def test_owner_cannot_remove_or_demote_own_membership(self):
        self.client.force_authenticate(self.owner)
        url = f'/api/group-members/{self.owner_membership.pk}/'
        self.assertEqual(self.client.patch(url, {'role': 'MEMBER'}).status_code, 400)
        self.assertEqual(self.client.delete(url).status_code, 403)

    def test_member_can_leave_but_not_remove_another_member(self):
        self.client.force_authenticate(self.member)
        self.assertEqual(self.client.delete(f'/api/group-members/{self.mod_membership.pk}/').status_code, 403)
        self.assertEqual(self.client.delete(f'/api/group-members/{self.membership.pk}/').status_code, 204)

    def test_outsider_cannot_edit_membership(self):
        self.client.force_authenticate(self.outsider)
        self.assertEqual(self.client.patch(f'/api/group-members/{self.membership.pk}/', {'role': 'MODERATOR'}).status_code, 404)
