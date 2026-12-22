from rest_framework.routers import DefaultRouter

from .views import (
    BrandViewSet,
    CategoryViewSet,
    OrderViewSet,
    PaymentViewSet,
    ProductImageViewSet,
    ProductVariantViewSet,
    ProductViewSet,
    StoreViewSet,
)


router = DefaultRouter()
router.register("brands", BrandViewSet)
router.register("categories", CategoryViewSet)
router.register("products", ProductViewSet)
router.register("product-images", ProductImageViewSet)
router.register("product-variants", ProductVariantViewSet)
router.register("stores", StoreViewSet)
router.register("orders", OrderViewSet, basename="order")
router.register("payments", PaymentViewSet, basename="payment")

urlpatterns = router.urls
