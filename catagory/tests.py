from decimal import Decimal

from django.contrib.auth import get_user_model
from django.test import TestCase
from rest_framework.test import APIClient

from .models import Brand, Category, Order, Payment, Product, Store


class ProductApiTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.category = Category.objects.create(name="Electronics")
        self.brand = Brand.objects.create(name="Example Brand")
        self.product = Product.objects.create(
            name="Wireless Headphones",
            sku="HEADPHONES-001",
            category=self.category,
            brand=self.brand,
            price=Decimal("100.00"),
            discount=Decimal("15.00"),
            status=Product.Status.PUBLISHED,
        )

    def test_product_list_includes_discounted_price_and_related_names(self):
        response = self.client.get("/api/products/")

        self.assertEqual(response.status_code, 200)
        product = response.data["results"][0]
        self.assertEqual(product["final_price"], Decimal("85.00"))
        self.assertEqual(product["brand_name"], "Example Brand")
        self.assertEqual(product["category_name"], "Electronics")

    def test_product_list_can_filter_by_status(self):
        response = self.client.get("/api/products/?status=draft")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["count"], 0)

    def test_anonymous_users_can_read_but_cannot_create_products(self):
        read_response = self.client.get("/api/products/")
        write_response = self.client.post(
            "/api/products/",
            {
                "name": "New product",
                "sku": "NEW-001",
                "category": self.category.pk,
                "price": "25.00",
            },
        )

        self.assertEqual(read_response.status_code, 200)
        self.assertEqual(write_response.status_code, 403)

    def test_authenticated_user_cannot_create_product_with_invalid_discount(self):
        user = get_user_model().objects.create_user(username="catalog-editor", password="test-pass")
        self.client.force_authenticate(user=user)

        response = self.client.post(
            "/api/products/",
            {
                "name": "Invalid discount product",
                "sku": "INVALID-001",
                "category": self.category.pk,
                "price": "25.00",
                "discount": "101.00",
            },
        )

        self.assertEqual(response.status_code, 400)
        self.assertIn("discount", response.data)


class CommerceApiTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.user = get_user_model().objects.create_user(
            username="customer",
            password="test-pass",
        )
        self.other_user = get_user_model().objects.create_user(
            username="other-customer",
            password="test-pass",
        )
        self.store = Store.objects.create(owner=self.user, name="Example Store")
        self.category = Category.objects.create(name="Books")
        self.product = Product.objects.create(
            name="Example Book",
            sku="BOOK-001",
            category=self.category,
            price=Decimal("20.00"),
            discount=Decimal("10.00"),
            stock=5,
            status=Product.Status.PUBLISHED,
        )

    def test_store_list_is_public_but_only_owner_can_update_store(self):
        self.assertEqual(self.client.get("/api/stores/").status_code, 200)

        self.client.force_authenticate(user=self.other_user)
        response = self.client.patch(
            f"/api/stores/{self.store.pk}/",
            {"name": "Changed Store"},
        )

        self.assertEqual(response.status_code, 404)

    def test_order_creation_uses_authenticated_user_and_calculates_total(self):
        self.client.force_authenticate(user=self.user)
        response = self.client.post(
            "/api/orders/",
            {
                "store": self.store.pk,
                "shipping_address": "10 Main Street",
                "items": [{"product": self.product.pk, "quantity": 2}],
            },
            format="json",
        )

        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.data["total_amount"], "36.00")
        self.assertEqual(Order.objects.get(pk=response.data["id"]).user, self.user)
        self.product.refresh_from_db()
        self.assertEqual(self.product.stock, 3)

    def test_order_list_only_shows_authenticated_users_own_orders(self):
        other_store = Store.objects.create(owner=self.other_user, name="Other Store")
        order = Order.objects.create(
            user=self.other_user,
            store=other_store,
            shipping_address="Elsewhere",
        )

        self.client.force_authenticate(user=self.user)
        response = self.client.get("/api/orders/")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["count"], 0)
        self.assertFalse(Payment.objects.filter(order=order).exists())

    def test_order_cannot_exceed_stock_across_duplicate_items(self):
        self.client.force_authenticate(user=self.user)
        response = self.client.post(
            "/api/orders/",
            {
                "store": self.store.pk,
                "shipping_address": "10 Main Street",
                "items": [
                    {"product": self.product.pk, "quantity": 3},
                    {"product": self.product.pk, "quantity": 3},
                ],
            },
            format="json",
        )

        self.assertEqual(response.status_code, 400)
        self.product.refresh_from_db()
        self.assertEqual(self.product.stock, 5)
        self.assertEqual(Order.objects.count(), 0)

    def test_payment_amount_is_derived_from_owned_order(self):
        self.client.force_authenticate(user=self.user)
        order_response = self.client.post(
            "/api/orders/",
            {
                "store": self.store.pk,
                "shipping_address": "10 Main Street",
                "items": [{"product": self.product.pk, "quantity": 1}],
            },
            format="json",
        )

        response = self.client.post(
            "/api/payments/",
            {
                "order": order_response.data["id"],
                "method": Payment.Method.CARD,
                "amount": "0.01",
                "status": Payment.Status.SUCCEEDED,
            },
            format="json",
        )

        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.data["amount"], "18.00")
        self.assertEqual(response.data["status"], Payment.Status.PENDING)

    def test_order_and_payment_endpoints_require_authentication(self):
        self.assertEqual(self.client.get("/api/orders/").status_code, 403)
        self.assertEqual(self.client.get("/api/payments/").status_code, 403)
