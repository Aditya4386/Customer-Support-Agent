"""Tests for authentication and role-based user endpoints."""
from django.contrib.auth import get_user_model
from django.urls import reverse
from rest_framework import status
from rest_framework.test import APITestCase

User = get_user_model()


class AuthAPITests(APITestCase):
    def test_register_user_returns_tokens_and_profile(self):
        response = self.client.post(
            reverse("auth-register"),
            {
                "name": "Alice Tester",
                "email": "alice@example.com",
                "password": "StrongPassword!123",
                "password_confirm": "StrongPassword!123",
                "role": "user",
            },
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertIn("access", response.data)
        self.assertIn("refresh", response.data)
        self.assertEqual(response.data["user"]["email"], "alice@example.com")
        self.assertEqual(response.data["user"]["first_name"], "Alice")
        self.assertEqual(response.data["user"]["last_name"], "Tester")
        self.assertEqual(response.data["user"]["role"], "user")

    def test_register_cannot_self_promote_to_admin(self):
        response = self.client.post(
            reverse("auth-register"),
            {
                "name": "Sneaky User",
                "email": "sneaky@example.com",
                "password": "StrongPassword!123",
                "role": "admin",
            },
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(response.data["user"]["role"], "user")
        created = User.objects.get(email="sneaky@example.com")
        self.assertEqual(created.role, User.Role.USER)
        self.assertFalse(created.is_admin_role)

    def test_register_duplicate_email_fails(self):
        User.objects.create_user(email="dup@example.com", password="StrongPassword!123")
        response = self.client.post(
            reverse("auth-register"),
            {"email": "DUP@example.com", "password": "StrongPassword!123"},
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_login_and_me_and_refresh(self):
        user = User.objects.create_user(
            email="bob@example.com",
            password="StrongPassword!123",
            first_name="Bob",
            role="admin",
        )
        login_res = self.client.post(
            reverse("auth-login"),
            {"email": "bob@example.com", "password": "StrongPassword!123"},
            format="json",
        )
        self.assertEqual(login_res.status_code, status.HTTP_200_OK)
        access = login_res.data["access"]
        refresh = login_res.data["refresh"]

        # Access /me/
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {access}")
        me_res = self.client.get(reverse("auth-me"))
        self.assertEqual(me_res.status_code, status.HTTP_200_OK)
        self.assertEqual(me_res.data["email"], user.email)
        self.assertEqual(me_res.data["role"], "admin")

        # Update online status
        patch_res = self.client.patch(reverse("auth-me"), {"is_online": True}, format="json")
        self.assertEqual(patch_res.status_code, status.HTTP_200_OK)
        self.assertTrue(patch_res.data["is_online"])

        # Refresh token
        self.client.credentials()
        refresh_res = self.client.post(reverse("auth-refresh"), {"refresh": refresh}, format="json")
        self.assertEqual(refresh_res.status_code, status.HTTP_200_OK)
        self.assertIn("access", refresh_res.data)

    def test_login_invalid_credentials_fails(self):
        User.objects.create_user(email="carol@example.com", password="StrongPassword!123")
        res = self.client.post(
            reverse("auth-login"),
            {"email": "carol@example.com", "password": "wrong-password"},
            format="json",
        )
        self.assertEqual(res.status_code, status.HTTP_400_BAD_REQUEST)

    def test_login_lockout_after_five_failures(self):
        User.objects.create_user(email="lock@example.com", password="StrongPassword!123")
        for _ in range(5):
            r = self.client.post(
                reverse("auth-login"),
                {"email": "lock@example.com", "password": "wrong"},
                format="json",
            )
            self.assertEqual(r.status_code, status.HTTP_400_BAD_REQUEST)

        # Even valid password is blocked during lockout window
        blocked = self.client.post(
            reverse("auth-login"),
            {"email": "lock@example.com", "password": "StrongPassword!123"},
            format="json",
        )
        self.assertEqual(blocked.status_code, status.HTTP_429_TOO_MANY_REQUESTS)

    def test_logout_blacklists_refresh_token(self):
        User.objects.create_user(email="logout@example.com", password="StrongPassword!123")
        login_res = self.client.post(
            reverse("auth-login"),
            {"email": "logout@example.com", "password": "StrongPassword!123"},
            format="json",
        )
        access = login_res.data["access"]
        refresh = login_res.data["refresh"]

        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {access}")
        out_res = self.client.post(reverse("auth-logout"), {"refresh": refresh}, format="json")
        self.assertEqual(out_res.status_code, status.HTTP_200_OK)

        # Reusing the logged-out refresh token must fail
        self.client.credentials()
        ref_res = self.client.post(reverse("auth-refresh"), {"refresh": refresh}, format="json")
        self.assertEqual(ref_res.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_delete_account_requires_password_and_cascades(self):
        user = User.objects.create_user(email="delme@example.com", password="StrongPassword!123")
        self.client.force_authenticate(user=user)

        bad = self.client.delete(reverse("auth-me"), {"password": "wrong"}, format="json")
        self.assertEqual(bad.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertTrue(User.objects.filter(id=user.id).exists())

        ok = self.client.delete(reverse("auth-me"), {"password": "StrongPassword!123"}, format="json")
        self.assertEqual(ok.status_code, status.HTTP_204_NO_CONTENT)
        self.assertFalse(User.objects.filter(id=user.id).exists())

    def test_agents_endpoint_requires_admin_role(self):
        customer = User.objects.create_user(email="cust@example.com", password="StrongPassword!123", role="user")
        agent = User.objects.create_user(
            email="agent@example.com", password="StrongPassword!123", role="admin", is_online=True
        )

        self.client.force_authenticate(user=customer)
        res = self.client.get(reverse("auth-agents"))
        self.assertEqual(res.status_code, status.HTTP_403_FORBIDDEN)

        self.client.force_authenticate(user=agent)
        res = self.client.get(reverse("auth-agents"), {"is_online": "true"})
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        self.assertEqual(res.data["count"], 1)
        self.assertEqual(res.data["results"][0]["email"], "agent@example.com")
