from django.test import RequestFactory, SimpleTestCase, override_settings

from .views import server_error


@override_settings(DEBUG=False, ALLOWED_HOSTS=['testserver'])
class ErrorPageTests(SimpleTestCase):
    def test_unknown_url_uses_custom_404(self):
        response = self.client.get('/missing-course-page/')
        self.assertEqual(response.status_code, 404)
        self.assertTemplateUsed(response, '404.html')
        self.assertContains(response, 'Такой страницы нет или запись недоступна.', status_code=404)
        self.assertNotContains(response, 'URLconf', status_code=404)

    def test_404_has_working_return_links(self):
        response = self.client.get('/missing-course-page/')
        self.assertContains(response, 'href="/"', status_code=404)
        self.assertContains(response, 'href="/posts/"', status_code=404)

    def test_server_error_has_no_technical_details(self):
        request = RequestFactory().get('/')
        response = server_error(request)
        self.assertEqual(response.status_code, 500)
        self.assertContains(response, 'Не удалось обработать запрос.', status_code=500)
        self.assertNotContains(response, 'Traceback', status_code=500)
