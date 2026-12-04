from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group, Permission
from django.test import TestCase
from django.urls import reverse

from apps.resources.models import Resource
from apps.tickets.models import Ticket

User = get_user_model()


class TicketViewTest(TestCase):

    @classmethod
    def setUpTestData(cls):
        cls.user = User.objects.create_user(
            username="usuario-teste",
            password="senha-segura",
        )
        cls.user.user_permissions.add(
            Permission.objects.get(
                content_type__app_label="tickets",
                codename="change_ticket",
            ),
            Permission.objects.get(
                content_type__app_label="tickets",
                codename="delete_ticket",
            ),
        )
        cls.user_without_ticket_permissions = User.objects.create_user(
            username="usuario-sem-permissao",
            password="senha-segura",
        )
        cls.other_user = User.objects.create_user(
            username="outro-usuario",
            password="senha-segura",
        )
        cls.other_user.user_permissions.add(
            Permission.objects.get(
                content_type__app_label="tickets",
                codename="change_ticket",
            ),
            Permission.objects.get(
                content_type__app_label="tickets",
                codename="delete_ticket",
            ),
        )
        cls.resource = Resource.objects.create(
            nome="Projetor",
            observacoes="Projetor disponível para empréstimo.",
        )
        cls.ticket = Ticket.objects.create(
            titulo="Projetor não liga",
            descricao="O projetor não liga ao pressionar o botão.",
            usuario=cls.user,
            resource=cls.resource,
        )

    def setUp(self):
        self.client.force_login(self.user)

    def test_list_view_returns_tickets(self):
        response = self.client.get(reverse("tickets:ticket_list"))

        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, "tickets/ticket_list.html")
        self.assertIn(self.ticket, response.context["object_list"])

    def test_create_view_get_displays_form(self):
        response = self.client.get(reverse("tickets:ticket_create"))

        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, "tickets/ticket_form.html")
        self.assertIsInstance(response.context["form"].instance, Ticket)
        self.assertIsNone(response.context["form"].instance.pk)
        self.assertIsNone(response.context["form"]["resource"].value())

    def test_create_view_preselects_resource_from_query_parameter(self):
        response = self.client.get(
            reverse("tickets:ticket_create"),
            data={"resource": self.resource.pk},
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            response.context["form"]["resource"].value(),
            str(self.resource.pk),
        )

    def test_create_view_post_with_invalid_data_does_not_create_ticket(self):
        response = self.client.post(
            reverse("tickets:ticket_create"),
            data={"titulo": "", "descricao": ""},
        )

        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, "tickets/ticket_form.html")
        self.assertTrue(response.context["form"].errors)
        self.assertEqual(Ticket.objects.count(), 1)

    def test_detail_view_returns_requested_ticket(self):
        response = self.client.get(
            reverse(
                "tickets:ticket_detail",
                kwargs={"titulo": self.ticket.titulo},
            )
        )

        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, "tickets/ticket_detail.html")
        self.assertEqual(response.context["object"], self.ticket)

    def test_views_require_authentication(self):
        self.client.logout()
        login_url = reverse("accounts:accounts_login")
        ticket_urls = (
            ("tickets:ticket_list", {}),
            ("tickets:ticket_create", {}),
            ("tickets:ticket_detail", {"titulo": "Chamado-inexistente"}),
            ("tickets:ticket_update", {"titulo": "Chamado-inexistente"}),
            ("tickets:ticket_delete", {"titulo": "Chamado-inexistente"}),
        )

        for url_name, kwargs in ticket_urls:
            with self.subTest(url_name=url_name):
                requested_url = reverse(url_name, kwargs=kwargs)
                response = self.client.get(requested_url)

                self.assertRedirects(
                    response,
                    f"{login_url}?next={requested_url}",
                    fetch_redirect_response=False,
                )

    def test_update_and_delete_views_require_permissions(self):
        self.client.force_login(self.user_without_ticket_permissions)
        protected_urls = (
            ("tickets:ticket_update", {"titulo": self.ticket.titulo}),
            ("tickets:ticket_delete", {"titulo": self.ticket.titulo}),
        )

        for url_name, kwargs in protected_urls:
            with self.subTest(url_name=url_name):
                response = self.client.get(reverse(url_name, kwargs=kwargs))

                self.assertEqual(response.status_code, 403)

    def test_update_view_get_displays_ticket_form(self):
        response = self.client.get(
            reverse(
                "tickets:ticket_update",
                kwargs={"titulo": self.ticket.titulo},
            )
        )

        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, "tickets/ticket_form.html")
        self.assertEqual(response.context["form"].instance, self.ticket)
        self.assertNotIn("status", response.context["form"].fields)

    def test_technician_can_update_another_users_ticket(self):
        technician = User.objects.create_user(
            username="tecnico-teste",
            password="senha-segura",
        )
        technician.groups.add(Group.objects.get(name="tecnico"))
        self.client.force_login(technician)

        response = self.client.get(
            reverse(
                "tickets:ticket_update",
                kwargs={"titulo": self.ticket.titulo},
            )
        )

        self.assertEqual(response.status_code, 200)

    def test_update_view_post_updates_ticket_and_redirects(self):
        response = self.client.post(
            reverse(
                "tickets:ticket_update",
                kwargs={"titulo": self.ticket.titulo},
            ),
            data={
                "titulo": "Projetor revisado",
                "descricao": "O projetor foi revisado pela equipe.",
                "resource": self.resource.pk,
                "status": Ticket.StatusChoices.FINALIZADO,
            },
        )

        self.ticket.refresh_from_db()

        self.assertRedirects(response, reverse("tickets:ticket_list"))
        self.assertEqual(self.ticket.titulo, "Projetor revisado")
        self.assertEqual(
            self.ticket.descricao,
            "O projetor foi revisado pela equipe.",
        )
        self.assertEqual(self.ticket.usuario, self.user)
        self.assertEqual(self.ticket.resource, self.resource)
        self.assertEqual(self.ticket.status, Ticket.StatusChoices.ABERTO)

    def test_user_with_status_permission_can_finalize_ticket(self):
        self.user.user_permissions.add(
            Permission.objects.get(
                content_type__app_label="tickets",
                codename="change_ticket_status",
            )
        )
        response = self.client.post(
            reverse(
                "tickets:ticket_update",
                kwargs={"titulo": self.ticket.titulo},
            ),
            data={
                "titulo": self.ticket.titulo,
                "descricao": self.ticket.descricao,
                "resource": self.resource.pk,
                "status": Ticket.StatusChoices.FINALIZADO,
            },
        )

        self.ticket.refresh_from_db()
        self.resource.refresh_from_db()

        self.assertRedirects(response, reverse("tickets:ticket_list"))
        self.assertEqual(self.ticket.status, Ticket.StatusChoices.FINALIZADO)
        self.assertEqual(
            self.resource.status,
            Resource.StatusChoices.DISPONIVEL,
        )

    def test_owner_from_another_user_cannot_update_or_delete_ticket(self):
        self.client.force_login(self.other_user)
        protected_urls = (
            ("tickets:ticket_update", {"titulo": self.ticket.titulo}),
            ("tickets:ticket_delete", {"titulo": self.ticket.titulo}),
        )

        for url_name, kwargs in protected_urls:
            with self.subTest(url_name=url_name):
                response = self.client.get(
                    reverse(url_name, kwargs=kwargs),
                )
                self.assertEqual(response.status_code, 403)

    def test_delete_view_get_displays_confirmation_page(self):
        response = self.client.get(
            reverse(
                "tickets:ticket_delete",
                kwargs={"titulo": self.ticket.titulo},
            )
        )

        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(
            response,
            "tickets/ticket_confirm_delete.html",
        )
        self.assertEqual(response.context["object"], self.ticket)

    def test_delete_view_post_deletes_ticket_and_redirects(self):
        response = self.client.post(
            reverse(
                "tickets:ticket_delete",
                kwargs={"titulo": self.ticket.titulo},
            )
        )

        self.assertRedirects(response, reverse("tickets:ticket_list"))
        self.assertFalse(
            Ticket.objects.filter(pk=self.ticket.pk).exists()
        )

    def test_object_views_return_not_found_for_unknown_ticket(self):
        ticket_urls = (
            "tickets:ticket_detail",
            "tickets:ticket_update",
            "tickets:ticket_delete",
        )

        for url_name in ticket_urls:
            with self.subTest(url_name=url_name):
                response = self.client.get(
                    reverse(
                        url_name,
                        kwargs={"titulo": "Chamado inexistente"},
                    )
                )

                self.assertEqual(response.status_code, 404)
