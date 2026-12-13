import json
from decimal import Decimal
from unittest.mock import patch

from django.test import TestCase
from django.urls import reverse

from . import models
from .services import compute_sale_totals, create_sale_from_cart


class BaseDukaTestCase(TestCase):
    def setUp(self):
        self.admin = models.User.objects.create_user(
            username="owner",
            password="pass12345",
            role=models.User.ROLE_ADMIN,
            is_staff=True,
        )
        self.cashier = models.User.objects.create_user(
            username="cashier1",
            password="pass12345",
            role=models.User.ROLE_CASHIER,
        )
        self.stock_user = models.User.objects.create_user(
            username="stock1",
            password="pass12345",
            role=models.User.ROLE_STOCK_MANAGER,
        )
        self.category = models.Category.objects.create(name="Drinks")
        self.product = models.Product.objects.create(
            barcode="5901234123457",
            name="Soda 500ml",
            category=self.category,
            buying_price=Decimal("40.00"),
            selling_price=Decimal("50.00"),
            reorder_level=5,
        )
        models.StockEntry.objects.create(product=self.product, quantity=20, received_by=self.admin)
        models.ShopSettings.get_solo()


class RoleAccessTests(BaseDukaTestCase):
    def test_cashier_cannot_access_dashboard(self):
        self.client.login(username="cashier1", password="pass12345")
        res = self.client.get(reverse("dashboard"))
        self.assertEqual(res.status_code, 403)

    def test_stock_manager_home_redirects_to_stock(self):
        self.client.login(username="stock1", password="pass12345")
        res = self.client.get(reverse("home"))
        self.assertRedirects(res, reverse("stock_home"))

    def test_cashier_can_open_pos(self):
        self.client.login(username="cashier1", password="pass12345")
        res = self.client.get(reverse("pos"))
        self.assertEqual(res.status_code, 200)


class UserAdminGroupSyncTests(BaseDukaTestCase):
    def test_saving_user_restores_group_from_role(self):
        self.admin.is_superuser = True
        self.admin.is_staff = True
        self.admin.role = models.User.ROLE_ADMIN
        self.admin.save()

        self.cashier.role = models.User.ROLE_ADMIN
        self.cashier.is_staff = True
        self.cashier.save()
        self.cashier.groups.clear()

        self.client.login(username="owner", password="pass12345")
        url = reverse("admin:duka_user_change", args=[self.cashier.pk])
        response = self.client.post(
            url,
            {
                "username": self.cashier.username,
                "first_name": "A",
                "last_name": "Cashier",
                "email": "",
                "role": models.User.ROLE_CASHIER,
                "is_active": "on",
                "date_joined_0": "2026-01-01",
                "date_joined_1": "00:00:00",
                # Groups left empty on purpose — Admin used to wipe the role group.
                "groups": [],
            },
        )
        self.assertEqual(response.status_code, 302, response.content[:500] if hasattr(response, "content") else response)
        self.cashier.refresh_from_db()
        self.assertEqual(self.cashier.role, models.User.ROLE_CASHIER)
        self.assertTrue(self.cashier.groups.filter(name="Cashier").exists())
        self.assertFalse(self.cashier.groups.filter(name="Owner").exists())

    def test_owner_group_includes_newer_models(self):
        from django.contrib.auth.models import Group

        from .auth import ensure_groups_and_permissions

        ensure_groups_and_permissions()
        owner = Group.objects.get(name="Owner")
        codenames = set(owner.permissions.values_list("codename", flat=True))
        self.assertIn("view_shopsettings", codenames)
        self.assertIn("view_mpesapayment", codenames)
        self.assertIn("view_stockadjustment", codenames)

    def test_last_superuser_cannot_demote_self(self):
        self.admin.is_superuser = True
        self.admin.is_staff = True
        self.admin.role = models.User.ROLE_ADMIN
        self.admin.save()
        self.client.login(username="owner", password="pass12345")
        url = reverse("admin:duka_user_change", args=[self.admin.pk])
        response = self.client.post(
            url,
            {
                "username": self.admin.username,
                "email": "",
                "role": models.User.ROLE_CASHIER,
                "date_joined_0": "2026-01-01",
                "date_joined_1": "00:00:00",
                "is_active": "on",
            },
        )
        self.assertEqual(response.status_code, 302)
        self.admin.refresh_from_db()
        self.assertTrue(self.admin.is_superuser)
        self.assertTrue(self.admin.is_staff)
        self.assertEqual(self.admin.role, models.User.ROLE_ADMIN)
        self.assertTrue(self.admin.groups.filter(name="Owner").exists())

    def test_stock_manager_superuser_cannot_edit_owner(self):
        self.admin.is_superuser = True
        self.admin.is_staff = True
        self.admin.role = models.User.ROLE_ADMIN
        self.admin.save()

        self.stock_user.is_staff = True
        self.stock_user.is_superuser = True
        self.stock_user.role = models.User.ROLE_STOCK_MANAGER
        self.stock_user.save()

        self.assertFalse(self.stock_user.has_perm("duka.change_user"))
        self.assertTrue(self.stock_user.has_perm("duka.view_product"))

        self.client.login(username="stock1", password="pass12345")
        res = self.client.get(reverse("admin:duka_user_change", args=[self.admin.pk]))
        self.assertEqual(res.status_code, 403)
        res = self.client.post(
            reverse("admin:duka_user_change", args=[self.admin.pk]),
            {
                "username": self.admin.username,
                "email": "",
                "role": models.User.ROLE_ADMIN,
                "is_active": "on",
                "is_staff": "on",
                "date_joined_0": "2026-01-01",
                "date_joined_1": "00:00:00",
            },
        )
        self.assertEqual(res.status_code, 403)
        self.admin.refresh_from_db()
        self.assertTrue(self.admin.is_superuser)

    def test_saving_stock_manager_clears_superuser(self):
        self.admin.is_superuser = True
        self.admin.is_staff = True
        self.admin.save()
        self.stock_user.is_staff = True
        self.stock_user.role = models.User.ROLE_STOCK_MANAGER
        self.stock_user.save()

        self.client.login(username="owner", password="pass12345")
        response = self.client.post(
            reverse("admin:duka_user_change", args=[self.stock_user.pk]),
            {
                "username": self.stock_user.username,
                "email": "",
                "role": models.User.ROLE_STOCK_MANAGER,
                "is_active": "on",
                "is_staff": "on",
                "is_superuser": "on",
                "date_joined_0": "2026-01-01",
                "date_joined_1": "00:00:00",
            },
        )
        self.assertEqual(response.status_code, 302)
        self.stock_user.refresh_from_db()
        self.assertFalse(self.stock_user.is_superuser)
        self.assertEqual(self.stock_user.role, models.User.ROLE_STOCK_MANAGER)


class ProductApiTests(BaseDukaTestCase):
    def test_lookup_by_barcode(self):
        self.client.login(username="cashier1", password="pass12345")
        res = self.client.get(reverse("api_product_lookup"), {"barcode": "5901234123457"})
        self.assertEqual(res.status_code, 200)
        data = res.json()
        self.assertTrue(data["ok"])
        self.assertEqual(data["product"]["name"], "Soda 500ml")
        self.assertEqual(data["product"]["available_stock"], 20)

    def test_lookup_missing(self):
        self.client.login(username="cashier1", password="pass12345")
        res = self.client.get(reverse("api_product_lookup"), {"barcode": "000"})
        self.assertEqual(res.status_code, 404)

    def test_search(self):
        self.client.login(username="cashier1", password="pass12345")
        res = self.client.get(reverse("api_product_search"), {"q": "Soda"})
        self.assertEqual(res.status_code, 200)
        self.assertEqual(len(res.json()["products"]), 1)


class CheckoutTests(BaseDukaTestCase):
    def test_checkout_happy_path(self):
        self.client.login(username="cashier1", password="pass12345")
        payload = {
            "items": [{"product_id": self.product.id, "qty": 2}],
            "payment_method": "cash",
            "amount_paid": "100.00",
        }
        res = self.client.post(
            reverse("api_pos_checkout"),
            data=json.dumps(payload),
            content_type="application/json",
        )
        self.assertEqual(res.status_code, 200)
        data = res.json()
        self.assertTrue(data["ok"])
        self.assertEqual(data["sale"]["total_amount"], "100.00")
        self.product.refresh_from_db()
        self.assertEqual(self.product.available_stock(), 18)
        sale = models.Sale.objects.get(id=data["sale"]["id"])
        item = sale.items.get()
        self.assertEqual(item.buying_price, Decimal("40.00"))

    def test_checkout_insufficient_stock(self):
        self.client.login(username="cashier1", password="pass12345")
        payload = {
            "items": [{"product_id": self.product.id, "qty": 999}],
            "payment_method": "cash",
            "amount_paid": "50000",
        }
        res = self.client.post(
            reverse("api_pos_checkout"),
            data=json.dumps(payload),
            content_type="application/json",
        )
        self.assertEqual(res.status_code, 400)

    def test_checkout_underpayment(self):
        self.client.login(username="cashier1", password="pass12345")
        payload = {
            "items": [{"product_id": self.product.id, "qty": 1}],
            "payment_method": "cash",
            "amount_paid": "10",
        }
        res = self.client.post(
            reverse("api_pos_checkout"),
            data=json.dumps(payload),
            content_type="application/json",
        )
        self.assertEqual(res.status_code, 400)

    def test_discount_and_vat(self):
        settings = models.ShopSettings.get_solo()
        settings.vat_percent = Decimal("16.00")
        settings.save()
        totals = compute_sale_totals(
            Decimal("100.00"),
            discount_amount=Decimal("10.00"),
            vat_percent=Decimal("16.00"),
        )
        self.assertEqual(totals["discount_amount"], Decimal("10.00"))
        self.assertEqual(totals["subtotal_before_tax"], Decimal("90.00"))
        self.assertEqual(totals["vat_amount"], Decimal("14.40"))
        self.assertEqual(totals["total_amount"], Decimal("104.40"))


class VoidReturnStockTests(BaseDukaTestCase):
    def _make_sale(self):
        return create_sale_from_cart(
            user=self.cashier,
            items=[{"product_id": self.product.id, "qty": 3}],
            payment_method="cash",
            amount_paid=Decimal("150.00"),
        )

    def test_void_restores_stock(self):
        sale = self._make_sale()
        self.assertEqual(self.product.available_stock(), 17)
        self.client.login(username="cashier1", password="pass12345")
        res = self.client.post(reverse("sale_void", args=[sale.id]))
        self.assertEqual(res.status_code, 302)
        sale.refresh_from_db()
        self.assertEqual(sale.status, models.Sale.STATUS_VOIDED)
        self.assertEqual(self.product.available_stock(), 20)

    def test_cashier_void_blocked_when_disabled(self):
        shop = models.ShopSettings.get_solo()
        shop.allow_cashier_void = False
        shop.save()
        sale = self._make_sale()
        self.client.login(username="cashier1", password="pass12345")
        res = self.client.post(reverse("sale_void", args=[sale.id]))
        self.assertEqual(res.status_code, 302)
        sale.refresh_from_db()
        self.assertEqual(sale.status, models.Sale.STATUS_COMPLETED)
        self.assertEqual(self.product.available_stock(), 17)

        self.client.login(username="owner", password="pass12345")
        res = self.client.post(reverse("sale_void", args=[sale.id]))
        self.assertEqual(res.status_code, 302)
        sale.refresh_from_db()
        self.assertEqual(sale.status, models.Sale.STATUS_VOIDED)
        self.assertEqual(self.product.available_stock(), 20)

    def test_partial_return_restores_stock(self):
        sale = self._make_sale()
        item = sale.items.get()
        self.client.login(username="cashier1", password="pass12345")
        res = self.client.post(
            reverse("sale_return", args=[sale.id]),
            {f"qty_{item.id}": "1"},
        )
        self.assertEqual(res.status_code, 302)
        self.assertEqual(self.product.available_stock(), 18)


class DashboardActivityTests(BaseDukaTestCase):
    def test_dashboard_lists_stock_receipt_from_stock_manager(self):
        self.admin.is_staff = True
        self.admin.role = models.User.ROLE_ADMIN
        self.admin.save()
        models.StockEntry.objects.create(
            product=self.product,
            quantity=4,
            received_by=self.stock_user,
        )
        self.client.login(username="owner", password="pass12345")
        res = self.client.get(reverse("dashboard"))
        self.assertEqual(res.status_code, 200)
        self.assertContains(res, "Recent stock receipts")
        self.assertContains(res, self.product.name)
        self.assertContains(res, "stock1")


class SalesHistoryFilterTests(BaseDukaTestCase):
    def test_date_filter_excludes_older_sale(self):
        from datetime import timedelta

        from django.utils import timezone

        old = create_sale_from_cart(
            user=self.cashier,
            items=[{"product_id": self.product.id, "qty": 1}],
            payment_method="cash",
            amount_paid=Decimal("50.00"),
        )
        recent = create_sale_from_cart(
            user=self.cashier,
            items=[{"product_id": self.product.id, "qty": 1}],
            payment_method="cash",
            amount_paid=Decimal("50.00"),
        )
        models.Sale.objects.filter(pk=old.pk).update(created_at=timezone.now() - timedelta(days=40))
        self.client.login(username="owner", password="pass12345")
        today = timezone.localdate().isoformat()
        res = self.client.get(reverse("sales_history"), {"start": today, "end": today})
        self.assertEqual(res.status_code, 200)
        self.assertNotContains(res, old.receipt_number)
        self.assertContains(res, recent.receipt_number)
        self.assertEqual(res.context["page_obj"].paginator.per_page, 50)


class StockUiTests(BaseDukaTestCase):
    def test_stock_receive(self):
        self.client.login(username="stock1", password="pass12345")
        res = self.client.post(
            reverse("stock_receive"),
            {"product_id": self.product.id, "quantity": "5", "batch_reference": "B1"},
        )
        self.assertEqual(res.status_code, 302)
        self.assertEqual(self.product.available_stock(), 25)

    def test_low_stock_flag_on_lookup(self):
        self.product.reorder_level = 25
        self.product.save()
        self.client.login(username="cashier1", password="pass12345")
        res = self.client.get(reverse("api_product_lookup"), {"barcode": self.product.barcode})
        self.assertTrue(res.json()["product"]["low_stock"])


class MpesaCallbackTests(BaseDukaTestCase):
    @patch("duka.views.initiate_stk_push")
    def test_initiate_and_callback(self, mock_stk):
        mock_stk.return_value = {
            "CheckoutRequestID": "ws_CO_123",
            "MerchantRequestID": "mrc_1",
            "ResponseCode": "0",
            "CustomerMessage": "Success. Request accepted",
        }
        with self.settings(
            MPESA_CONSUMER_KEY="k",
            MPESA_CONSUMER_SECRET="s",
            MPESA_SHORTCODE="174379",
            MPESA_PASSKEY="pass",
            MPESA_CALLBACK_URL="https://example.com/api/mpesa/callback/",
        ):
            self.client.login(username="cashier1", password="pass12345")
            res = self.client.post(
                reverse("api_mpesa_initiate"),
                data=json.dumps(
                    {
                        "items": [{"product_id": self.product.id, "qty": 1}],
                        "phone": "0712345678",
                    }
                ),
                content_type="application/json",
            )
            self.assertEqual(res.status_code, 200)
            payment_id = res.json()["payment_id"]
            payment = models.MpesaPayment.objects.get(id=payment_id)
            self.assertEqual(payment.checkout_request_id, "ws_CO_123")

            callback = {
                "Body": {
                    "stkCallback": {
                        "CheckoutRequestID": "ws_CO_123",
                        "ResultCode": 0,
                        "ResultDesc": "The service request is processed successfully.",
                        "CallbackMetadata": {
                            "Item": [
                                {"Name": "Amount", "Value": 50.0},
                                {"Name": "MpesaReceiptNumber", "Value": "ABC123XYZ"},
                            ]
                        },
                    }
                }
            }
            cb = self.client.post(
                reverse("api_mpesa_callback"),
                data=json.dumps(callback),
                content_type="application/json",
            )
            self.assertEqual(cb.status_code, 200)
            payment.refresh_from_db()
            self.assertEqual(payment.status, models.MpesaPayment.STATUS_SUCCESS)
            self.assertIsNotNone(payment.sale_id)
            self.assertEqual(payment.sale.mpesa_receipt, "ABC123XYZ")
            self.assertEqual(self.product.available_stock(), 19)
