from decimal import Decimal, ROUND_HALF_UP

from django.db import transaction
from rest_framework import serializers

from .models import (
    Brand,
    Category,
    Order,
    OrderItem,
    Payment,
    Product,
    ProductImage,
    ProductVariant,
    Store,
)


class BrandSerializer(serializers.ModelSerializer):
    class Meta:
        model = Brand
        fields = ["id", "name", "slug", "description", "is_active", "created_at"]
        read_only_fields = ["id", "slug", "created_at"]


class CategorySerializer(serializers.ModelSerializer):
    parent_name = serializers.CharField(
        source="parent.name",
        read_only=True,
        allow_null=True,
    )

    class Meta:
        model = Category
        fields = [
            "id",
            "name",
            "slug",
            "description",
            "parent",
            "parent_name",
            "is_active",
            "created_at",
        ]
        read_only_fields = ["id", "slug", "parent_name", "created_at"]

    def validate_parent(self, parent):
        if parent and self.instance:
            if parent.pk == self.instance.pk:
                raise serializers.ValidationError("A category cannot be its own parent.")
            ancestor = parent
            while ancestor is not None:
                if ancestor.pk == self.instance.pk:
                    raise serializers.ValidationError(
                        "A category cannot be moved below one of its descendants."
                    )
                ancestor = ancestor.parent
        return parent


class ProductImageSerializer(serializers.ModelSerializer):
    class Meta:
        model = ProductImage
        fields = [
            "id",
            "product",
            "image",
            "alt_text",
            "is_primary",
            "display_order",
            "created_at",
        ]
        read_only_fields = ["id", "created_at"]


class ProductVariantSerializer(serializers.ModelSerializer):
    class Meta:
        model = ProductVariant
        fields = ["id", "product", "name", "sku", "price", "stock", "is_active"]
        read_only_fields = ["id"]


class ProductSerializer(serializers.ModelSerializer):
    brand_name = serializers.CharField(source="brand.name", read_only=True, allow_null=True)
    category_name = serializers.CharField(source="category.name", read_only=True)
    images = ProductImageSerializer(many=True, read_only=True)
    variants = ProductVariantSerializer(many=True, read_only=True)
    final_price = serializers.SerializerMethodField()

    class Meta:
        model = Product
        fields = [
            "id",
            "name",
            "slug",
            "sku",
            "brand",
            "brand_name",
            "category",
            "category_name",
            "description",
            "price",
            "discount",
            "final_price",
            "status",
            "stock",
            "images",
            "variants",
            "is_featured",
            "is_active",
            "created_at",
            "updated_at",
        ]
        read_only_fields = [
            "id",
            "slug",
            "brand_name",
            "category_name",
            "final_price",
            "images",
            "variants",
            "created_at",
            "updated_at",
        ]

    def get_final_price(self, product: Product) -> Decimal:
        discount = product.discount or Decimal("0.00")
        discounted_price = product.price * (Decimal("100.00") - discount) / Decimal("100.00")
        return discounted_price.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


class StoreSerializer(serializers.ModelSerializer):
    class Meta:
        model = Store
        fields = [
            "id",
            "owner",
            "name",
            "slug",
            "description",
            "address",
            "phone",
            "email",
            "is_active",
            "created_at",
            "updated_at",
        ]
        read_only_fields = ["id", "owner", "slug", "created_at", "updated_at"]


class OrderItemSerializer(serializers.ModelSerializer):
    product_name = serializers.CharField(source="product.name", read_only=True)
    line_total = serializers.SerializerMethodField()

    class Meta:
        model = OrderItem
        fields = ["product", "product_name", "quantity", "unit_price", "line_total"]
        read_only_fields = ["product_name", "unit_price", "line_total"]

    def get_line_total(self, item: OrderItem) -> Decimal:
        return item.unit_price * item.quantity


class OrderSerializer(serializers.ModelSerializer):
    items = OrderItemSerializer(many=True)
    total_amount = serializers.DecimalField(
        max_digits=10,
        decimal_places=2,
        read_only=True,
    )
    store_name = serializers.CharField(source="store.name", read_only=True)

    class Meta:
        model = Order
        fields = [
            "id",
            "user",
            "store",
            "store_name",
            "status",
            "shipping_address",
            "items",
            "total_amount",
            "created_at",
            "updated_at",
        ]
        read_only_fields = ["id", "user", "store_name", "status", "created_at", "updated_at"]

    def validate_store(self, store):
        if not store.is_active:
            raise serializers.ValidationError("The selected store is inactive.")
        return store

    def validate_items(self, items):
        if not items:
            raise serializers.ValidationError("An order must contain at least one item.")
        for item in items:
            product = item["product"]
            if not product.is_active or product.status != Product.Status.PUBLISHED:
                raise serializers.ValidationError(
                    f"{product.name} is not available for ordering."
                )
            if item["quantity"] > product.stock:
                raise serializers.ValidationError(
                    f"Insufficient stock for {product.name}."
                )
        return items

    @transaction.atomic
    def create(self, validated_data):
        items_data = validated_data.pop("items")
        requested_quantities = {}
        for item in items_data:
            product_id = item["product"].pk
            requested_quantities[product_id] = (
                requested_quantities.get(product_id, 0) + item["quantity"]
            )

        products = Product.objects.select_for_update().filter(
            pk__in=requested_quantities
        )
        products_by_id = {product.pk: product for product in products}
        for product_id, quantity in requested_quantities.items():
            product = products_by_id[product_id]
            if not product.is_active or product.status != Product.Status.PUBLISHED:
                raise serializers.ValidationError(
                    {"items": f"{product.name} is not available for ordering."}
                )
            if product.stock < quantity:
                raise serializers.ValidationError(
                    {"items": f"Insufficient stock for {product.name}."}
                )
            product.stock -= quantity
            product.save(update_fields=["stock"])

        order = Order.objects.create(user=self.context["request"].user, **validated_data)
        OrderItem.objects.bulk_create(
            [
                OrderItem(
                    order=order,
                    product=products_by_id[item["product"].pk],
                    quantity=item["quantity"],
                    unit_price=ProductSerializer().get_final_price(
                        products_by_id[item["product"].pk]
                    ),
                )
                for item in items_data
            ]
        )
        return order


class PaymentSerializer(serializers.ModelSerializer):
    amount = serializers.DecimalField(max_digits=10, decimal_places=2, read_only=True)
    order_total = serializers.DecimalField(
        max_digits=10,
        decimal_places=2,
        read_only=True,
        source="order.total_amount",
    )

    class Meta:
        model = Payment
        fields = [
            "id",
            "order",
            "order_total",
            "method",
            "status",
            "amount",
            "reference",
            "created_at",
        ]
        read_only_fields = ["id", "status", "amount", "order_total", "created_at"]

    def validate_order(self, order):
        if order.user_id != self.context["request"].user.pk:
            raise serializers.ValidationError("You can only create payments for your own orders.")
        return order

    def create(self, validated_data):
        order = validated_data["order"]
        validated_data["amount"] = order.total_amount
        return super().create(validated_data)
