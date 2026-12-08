import secrets
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.db import OperationalError
from rest_framework.test import APITestCase


def new_id():
    return secrets.token_hex(12)


class StorageFailureTests(APITestCase):
    def setUp(self):
        self.user = get_user_model().objects.create_user(username='writer', email='writer@example.com')
        self.client.force_authenticate(self.user)
        self.post_id = new_id()
        self.comment_id = new_id()

    def test_storage_outages_are_503_for_all_social_operations(self):
        cases = [
            ('get', '/api/posts/', {}),
            ('post', '/api/posts/', {'body': 'Keep my draft'}),
            ('get', f'/api/posts/{self.post_id}/', {}),
            ('patch', f'/api/posts/{self.post_id}/', {'body': 'Edited draft'}),
            ('delete', f'/api/posts/{self.post_id}/', {}),
            ('post', f'/api/posts/{self.post_id}/like/', {}),
            ('post', f'/api/posts/{self.post_id}/save/', {}),
            ('get', f'/api/posts/{self.post_id}/comments/', {}),
            ('post', '/api/comments/', {'post_id': self.post_id, 'body': 'Comment draft'}),
            ('delete', f'/api/comments/{self.comment_id}/', {'post_id': self.post_id}),
        ]
        outage = OperationalError('could not connect to internal host')
        names = ('get_feed', 'count_posts', 'create_post', 'get_post', 'get_comment', 'get_comments')
        patches = [patch(f'apps.social.storage.{name}', side_effect=outage) for name in names]
        for p in patches:
            p.start()
        self.addCleanup(lambda: [p.stop() for p in patches])
        for method, url, data in cases:
            with self.subTest(method=method, url=url):
                response = getattr(self.client, method)(url, data, format='json')
                self.assertEqual(response.status_code, 503)
                self.assertEqual(response.data['code'], 'storage_unavailable')
                self.assertNotIn('internal host', str(response.data))

    def test_count_failure_is_not_an_empty_feed(self):
        with patch('apps.social.storage.count_posts', side_effect=OperationalError('down')):
            response = self.client.get('/api/posts/')
        self.assertEqual(response.status_code, 503)

    def test_empty_feed_remains_a_success(self):
        response = self.client.get('/api/posts/')
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data['count'], 0)
        self.assertEqual(response.data['results'], [])


class PostResponsePrivacyTests(APITestCase):
    def setUp(self):
        User = get_user_model()
        self.owner = User.objects.create_user(username='owner', email='owner@example.com')
        self.other = User.objects.create_user(username='other', email='other@example.com')
        self.post = {
            'id': new_id(), 'author_id': self.owner.pk,
            'body': 'Public content', 'group_id': None,
            'saved_by': [self.owner.pk], 'likes': [self.other.pk],
            'likes_count': 1, 'comments_count': 0,
            'internal_metadata': {'private': 'must not escape'},
        }

    def assert_private_response(self, data, *, saved, liked):
        self.assertNotIn('saved_by', data)
        self.assertNotIn('likes', data)
        self.assertNotIn('internal_metadata', data)
        self.assertEqual(data['is_saved'], saved)
        self.assertEqual(data['is_liked'], liked)
        self.assertEqual(data['likes_count'], 1)
        self.assertEqual(data['body'], 'Public content')

    def test_list_and_detail_only_expose_current_viewer_state(self):
        for viewer, saved, liked in ((None, False, False), (self.owner, True, False), (self.other, False, True)):
            with self.subTest(viewer=viewer):
                self.client.force_authenticate(viewer)
                with patch('apps.social.storage.get_feed', return_value=[self.post]), patch('apps.social.storage.count_posts', return_value=1), patch('apps.social.storage.get_post', return_value=self.post):
                    listing = self.client.get('/api/posts/')
                    detail = self.client.get(f"/api/posts/{self.post['id']}/")
                self.assertEqual(listing.status_code, 200)
                self.assertEqual(detail.status_code, 200)
                self.assert_private_response(listing.data['results'][0], saved=saved, liked=liked)
                self.assert_private_response(detail.data, saved=saved, liked=liked)
        self.assertEqual(self.post['saved_by'], [self.owner.pk])

    def test_create_and_update_responses_use_same_privacy_schema(self):
        self.client.force_authenticate(self.owner)
        with patch('apps.social.storage.create_post', return_value=self.post), patch('apps.social.storage.get_post', return_value=self.post), patch('apps.social.storage.update_post', return_value=self.post):
            created = self.client.post('/api/posts/', {'body': 'Public content'})
            self.assertEqual(created.status_code, 201)
            self.assert_private_response(created.data, saved=True, liked=False)
            for method in ('put', 'patch'):
                updated = getattr(self.client, method)(f"/api/posts/{self.post['id']}/", {'body': 'Public content'})
                self.assertEqual(updated.status_code, 200)
                self.assert_private_response(updated.data, saved=True, liked=False)

    def test_missing_reaction_arrays_default_to_false(self):
        self.client.force_authenticate(self.owner)
        post = {k: v for k, v in self.post.items() if k not in ('saved_by', 'likes')}
        with patch('apps.social.storage.get_post', return_value=post):
            response = self.client.get(f"/api/posts/{post['id']}/")
        self.assertEqual(response.status_code, 200)
        self.assert_private_response(response.data, saved=False, liked=False)


class GroupContentAccessTests(APITestCase):
    def setUp(self):
        from apps.groups.models import StudyGroup, GroupMember
        User = get_user_model()
        self.member = User.objects.create_user(username='member', email='member@example.com')
        self.outsider = User.objects.create_user(username='outsider', email='outsider@example.com')
        self.private = StudyGroup.objects.create(name='Private', slug='private', category='SSB', created_by=self.member, is_private=True)
        self.public = StudyGroup.objects.create(name='Public', slug='public', category='SSB', created_by=self.member)
        GroupMember.objects.create(group=self.private, user=self.member, role='OWNER')
        GroupMember.objects.create(group=self.public, user=self.member, role='OWNER')
        self.post_id = new_id()

    def test_private_post_direct_routes_deny_outsiders_and_anonymous_reads(self):
        cases = [('get', '', {}), ('get', 'comments/', {}), ('post', 'like/', {}), ('post', 'save/', {}), ('patch', '', {'body': 'edited'}), ('delete', '', {})]
        with patch('apps.social.storage.get_post', return_value={'id': self.post_id, 'group_id': str(self.private.pk)}):
            for viewer in (None, self.outsider):
                self.client.force_authenticate(viewer)
                for method, suffix, data in cases:
                    if viewer is None and method != 'get':
                        continue
                    with self.subTest(viewer=viewer, method=method, suffix=suffix):
                        response = getattr(self.client, method)(f'/api/posts/{self.post_id}/{suffix}', data)
                        self.assertEqual(response.status_code, 404)

    def test_only_members_can_publish_to_existing_groups(self):
        with patch('apps.social.storage.create_post', return_value={'id': self.post_id}) as create:
            self.client.force_authenticate(self.outsider)
            for gid, expected in ((self.private.pk, 404), (self.public.pk, 403), (99999, 404), ('invalid', 404)):
                self.assertEqual(self.client.post('/api/posts/', {'body': 'test', 'group_id': gid}).status_code, expected)
            create.assert_not_called()
            self.client.force_authenticate(self.member)
            self.assertEqual(self.client.post('/api/posts/', {'body': 'test', 'group_id': self.private.pk}).status_code, 201)
            self.assertEqual(create.call_args.kwargs['group_id'], str(self.private.pk))

    def test_private_comments_require_membership(self):
        with patch('apps.social.storage.get_post', return_value={'group_id': self.private.pk}), patch('apps.social.storage.add_comment', return_value={'id': 'comment'}) as add:
            self.client.force_authenticate(self.outsider)
            payload = {'post_id': self.post_id, 'body': 'test'}
            self.assertEqual(self.client.post('/api/comments/', payload).status_code, 404)
            add.assert_not_called()
            self.client.force_authenticate(self.member)
            self.assertEqual(self.client.post('/api/comments/', payload).status_code, 201)

    def test_deleted_group_posts_are_not_public(self):
        with patch('apps.social.storage.get_post', return_value={'group_id': '99999'}):
            self.assertEqual(self.client.get(f'/api/posts/{self.post_id}/').status_code, 404)

    def test_member_can_read_private_post_and_loses_access_after_leaving(self):
        from apps.groups.models import GroupMember
        self.client.force_authenticate(self.member)
        with patch('apps.social.storage.get_post', return_value={'group_id': str(self.private.pk)}):
            self.assertEqual(self.client.get(f'/api/posts/{self.post_id}/').status_code, 200)
            GroupMember.objects.filter(group=self.private, user=self.member).delete()
            self.assertEqual(self.client.get(f'/api/posts/{self.post_id}/').status_code, 404)

    def test_public_and_ungrouped_reads_remain_available(self):
        for gid in (None, '', self.public.pk, str(self.public.pk)):
            with patch('apps.social.storage.get_post', return_value={'group_id': gid}):
                self.assertEqual(self.client.get(f'/api/posts/{self.post_id}/').status_code, 200)

    def test_explicit_private_group_feed_is_denied(self):
        self.client.force_authenticate(self.outsider)
        self.assertEqual(self.client.get('/api/posts/', {'group': self.private.pk}).status_code, 404)

    def test_comment_deletion_checks_actual_parent_not_supplied_post(self):
        self.client.force_authenticate(self.outsider)
        with patch('apps.social.storage.get_comment', return_value={'post_id': self.post_id}), patch('apps.social.storage.get_post', return_value={'group_id': self.private.pk}), patch('apps.social.storage.delete_comment') as delete:
            response = self.client.delete(f'/api/comments/{new_id()}/', {'post_id': new_id()})
            self.assertEqual(response.status_code, 404)
            delete.assert_not_called()

    def test_invalid_pagination_is_rejected_before_storage(self):
        with patch('apps.social.storage.get_feed') as feed:
            for page in ('abc', '0', '-1', '10001'):
                self.assertEqual(self.client.get('/api/posts/', {'page': page}).status_code, 400)
            feed.assert_not_called()

    def test_invalid_post_edits_do_not_write(self):
        self.client.force_authenticate(self.member)
        with patch('apps.social.storage.get_post', return_value={'group_id': None}), patch('apps.social.storage.update_post') as update:
            for payload in ({'body': 'x' * 20001}, {'post_type': 'INVALID'}, {'group_id': self.public.pk}):
                self.assertEqual(self.client.patch(f'/api/posts/{self.post_id}/', payload).status_code, 400)
            update.assert_not_called()

    def test_oversized_comment_is_rejected_before_insert(self):
        self.client.force_authenticate(self.member)
        with patch('apps.social.storage.get_post', return_value={'group_id': None}), patch('apps.social.storage.add_comment') as add:
            self.assertEqual(self.client.post('/api/comments/', {'post_id': self.post_id, 'body': 'x' * 5001}).status_code, 400)
            add.assert_not_called()

    def test_comment_on_missing_post_is_rejected_before_insert(self):
        self.client.force_authenticate(self.member)
        with patch('apps.social.storage.get_post', return_value=None), patch('apps.social.storage.add_comment') as add:
            self.assertEqual(self.client.post('/api/comments/', {'post_id': self.post_id, 'body': 'test'}).status_code, 404)
            add.assert_not_called()
