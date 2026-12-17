from django.test import Client, TestCase
from django.contrib.auth import get_user_model
from django.urls import reverse

from .models import Post


class PostCreateTests(TestCase):
    def setUp(self):
        self.user = get_user_model().objects.create_user(username='author')
        self.client.force_login(self.user)
        self.url = reverse('blog:post_create')
        self.data = {'title': 'Запись из формы', 'content': 'Текст учебной записи.'}

    def test_get_shows_only_editable_fields(self):
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(list(response.context['form'].fields), ['title', 'content'])
        self.assertContains(response, 'csrfmiddlewaretoken')

    def test_required_fields_do_not_create_post(self):
        response = self.client.post(self.url, {})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(set(response.context['form'].errors), {'title', 'content'})
        self.assertEqual(Post.objects.count(), 0)

    def test_short_title_keeps_content(self):
        response = self.client.post(self.url, {'title': 'Тест', 'content': 'Сохранённый текст'})
        self.assertIn('title', response.context['form'].errors)
        self.assertContains(response, 'Сохранённый текст')
        self.assertEqual(Post.objects.count(), 0)

    def test_valid_post_redirects_and_stays_draft(self):
        data = {**self.data, 'is_published': 'True', 'slug': 'forged-slug'}
        response = self.client.post(self.url, data, follow=True)
        self.assertEqual(response.redirect_chain, [(reverse('blog:my_posts'), 302)])
        post = Post.objects.get()
        self.assertFalse(post.is_published)
        self.assertEqual(post.author, self.user)
        self.assertEqual(post.slug, 'post')
        self.assertContains(response, 'Черновик сохранён.')
        self.assertNotContains(self.client.get(reverse('blog:post_list')), post.title)
        self.assertEqual(self.client.get(reverse('blog:post_detail', args=[post.slug])).status_code, 404)
        self.client.get(reverse('blog:post_list'))
        self.assertEqual(Post.objects.count(), 1)

    def test_duplicate_cyrillic_titles_get_distinct_slugs(self):
        self.client.post(self.url, self.data)
        self.client.post(self.url, self.data)
        self.assertEqual(set(Post.objects.values_list('slug', flat=True)), {'post', 'post-2'})

    def test_missing_csrf_token_is_rejected(self):
        client = Client(enforce_csrf_checks=True)
        client.force_login(self.user)
        client.get(self.url)
        self.assertEqual(client.post(self.url, self.data).status_code, 403)
        self.assertEqual(Post.objects.count(), 0)

    def test_valid_csrf_token_allows_post(self):
        client = Client(enforce_csrf_checks=True)
        client.force_login(self.user)
        client.get(self.url)
        data = {**self.data, 'csrfmiddlewaretoken': client.cookies['csrftoken'].value}
        self.assertEqual(client.post(self.url, data).status_code, 302)
        self.assertEqual(Post.objects.count(), 1)


class PostAccessTests(TestCase):
    def setUp(self):
        self.owner = get_user_model().objects.create_user(username='owner', password='StudyTest!2026')
        self.other = get_user_model().objects.create_user(username='other')
        self.post = Post.objects.create(title='Черновик автора', slug='draft', content='Текст', author=self.owner, is_published=False)
        self.edit_url = reverse('blog:post_edit', args=[self.post.pk])

    def test_guest_is_redirected_to_login(self):
        for url in [reverse('blog:post_create'), reverse('blog:my_posts'), self.edit_url]:
            self.assertRedirects(self.client.get(url), reverse('login') + '?next=' + url)

    def test_other_user_cannot_read_or_change_draft(self):
        self.client.force_login(self.other)
        self.assertEqual(self.client.get(self.edit_url).status_code, 404)
        self.assertEqual(self.client.post(self.edit_url, {'title': 'Чужая правка', 'content': 'Текст'}).status_code, 404)
        self.post.refresh_from_db()
        self.assertEqual(self.post.title, 'Черновик автора')
        self.assertNotContains(self.client.get(reverse('blog:my_posts')), self.post.title)

    def test_owner_can_edit_draft_without_changing_slug_or_author(self):
        self.client.force_login(self.owner)
        response = self.client.post(self.edit_url, {'title': 'Новый заголовок', 'content': 'Правка', 'author': self.other.pk, 'is_published': True})
        self.assertRedirects(response, reverse('blog:my_posts'))
        self.post.refresh_from_db()
        self.assertEqual(self.post.title, 'Новый заголовок')
        self.assertEqual(self.post.slug, 'draft')
        self.assertEqual(self.post.author, self.owner)
        self.assertFalse(self.post.is_published)

    def test_published_post_cannot_be_edited_from_site(self):
        self.post.is_published = True
        self.post.save()
        self.client.force_login(self.owner)
        self.assertEqual(self.client.get(self.edit_url).status_code, 404)
        self.assertEqual(self.client.post(self.edit_url, {'title': 'Правка', 'content': 'Текст'}).status_code, 404)

    def test_login_preserves_next_and_rejects_external_redirect(self):
        url = reverse('blog:post_create')
        response = self.client.post(reverse('login'), {'username': 'owner', 'password': 'StudyTest!2026', 'next': url})
        self.assertRedirects(response, url)
        response = self.client.post(reverse('login'), {'username': 'owner', 'password': 'StudyTest!2026', 'next': 'https://example.org/'})
        self.assertRedirects(response, reverse('blog:post_list'))

    def test_logout_requires_post(self):
        self.client.force_login(self.owner)
        self.assertEqual(self.client.get(reverse('logout')).status_code, 405)
        self.assertRedirects(self.client.post(reverse('logout')), reverse('index'))
        self.assertNotIn('_auth_user_id', self.client.session)

    def test_signup_logs_in_regular_user(self):
        response = self.client.post(reverse('signup'), {'username': 'newuser', 'email': '', 'password1': 'StudySignup!2026', 'password2': 'StudySignup!2026'})
        self.assertRedirects(response, reverse('blog:post_list'))
        user = get_user_model().objects.get(username='newuser')
        self.assertFalse(user.is_staff)
        self.assertFalse(user.is_superuser)
        self.assertEqual(int(self.client.session['_auth_user_id']), user.pk)

    def test_signup_rejects_duplicate_username(self):
        response = self.client.post(reverse('signup'), {'username': 'owner', 'password1': 'StudySignup!2026', 'password2': 'StudySignup!2026'})
        self.assertEqual(response.status_code, 200)
        self.assertIn('username', response.context['form'].errors)
