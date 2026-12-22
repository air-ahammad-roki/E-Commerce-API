from django_filters.rest_framework import DjangoFilterBackend
from rest_framework import filters, viewsets
from rest_framework.permissions import IsAuthenticated, IsAuthenticatedOrReadOnly

from .models import (
    Brand,
    Category,
    Order,
    Payment,
    Product,
    ProductImage,
    ProductVariant,
    Store,
)
from .serializers import (
    BrandSerializer,
    CategorySerializer,
    OrderSerializer,
    PaymentSerializer,
    ProductImageSerializer,
    ProductSerializer,
    ProductVariantSerializer,
    StoreSerializer,
)


class ReadOnlyOrAuthenticatedModelViewSet(viewsets.ModelViewSet):
    permission_classes = [IsAuthenticatedOrReadOnly]


class BrandViewSet(ReadOnlyOrAuthenticatedModelViewSet):
    queryset = Brand.objects.all()
    serializer_class = BrandSerializer
    search_fields = ["name", "description"]
    ordering_fields = ["name", "created_at"]


class CategoryViewSet(ReadOnlyOrAuthenticatedModelViewSet):
    queryset = Category.objects.select_related("parent").all()
    serializer_class = CategorySerializer
    filterset_fields = ["parent", "is_active"]
    search_fields = ["name", "description"]
    ordering_fields = ["name", "created_at"]


class ProductViewSet(ReadOnlyOrAuthenticatedModelViewSet):
    queryset = (
        Product.objects.select_related("brand", "category")
        .prefetch_related("images", "variants")
        .all()
    )
    serializer_class = ProductSerializer
    filter_backends = [DjangoFilterBackend, filters.SearchFilter, filters.OrderingFilter]
    filterset_fields = ["brand", "category", "status", "is_featured", "is_active"]
    search_fields = ["name", "sku", "description", "brand__name", "category__name"]
    ordering_fields = ["name", "price", "created_at", "updated_at"]
    ordering = ["-created_at"]


class ProductImageViewSet(ReadOnlyOrAuthenticatedModelViewSet):
    queryset = ProductImage.objects.select_related("product").all()
    serializer_class = ProductImageSerializer
    filterset_fields = ["product", "is_primary"]
    ordering_fields = ["display_order", "created_at"]


class ProductVariantViewSet(ReadOnlyOrAuthenticatedModelViewSet):
    queryset = ProductVariant.objects.select_related("product").all()
    serializer_class = ProductVariantSerializer
    filterset_fields = ["product", "is_active"]
    search_fields = ["name", "sku", "product__name"]
    ordering_fields = ["name", "price", "stock"]


class StoreViewSet(ReadOnlyOrAuthenticatedModelViewSet):
    queryset = Store.objects.all()
    serializer_class = StoreSerializer
    search_fields = ["name", "description", "address"]
    ordering_fields = ["name", "created_at"]

    def get_queryset(self):
        queryset = super().get_queryset()
        if self.action in {"update", "partial_update", "destroy"}:
            return queryset.filter(owner=self.request.user)
        return queryset

    def perform_create(self, serializer):
        serializer.save(owner=self.request.user)


class OrderViewSet(viewsets.ModelViewSet):
    queryset = Order.objects.all()
    serializer_class = OrderSerializer
    permission_classes = [IsAuthenticated]
    http_method_names = ["get", "post", "head", "options"]

    def get_queryset(self):
        return (
            Order.objects.filter(user=self.request.user)
            .select_related("store")
            .prefetch_related("items__product")
        )


class PaymentViewSet(viewsets.ModelViewSet):
    queryset = Payment.objects.all()
    serializer_class = PaymentSerializer
    permission_classes = [IsAuthenticated]
    http_method_names = ["get", "post", "head", "options"]

    def get_queryset(self):
        return Payment.objects.filter(order__user=self.request.user).select_related("order")
