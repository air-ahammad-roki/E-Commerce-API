# Air Ahammad Roki

GitHub profile and Django REST Framework project repository.

# E-commerce Product API

A Django REST Framework API for managing stores, brands, categories, products, orders, payments, product images, and product variants.

## Setup

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python manage.py migrate
python manage.py createsuperuser
python manage.py runserver
```

Set `DJANGO_SECRET_KEY`, `DJANGO_DEBUG`, and `DJANGO_ALLOWED_HOSTS` in the environment before deploying. The built-in development key and debug defaults are for local development only.

## API

All endpoints are under `/api/` and support paginated list, retrieve, create, update, and delete operations:

- `/api/brands/`
- `/api/categories/`
- `/api/products/`
- `/api/product-images/` (upload images as multipart form data)
- `/api/product-variants/`
- `/api/stores/`
- `/api/orders/` (authenticated users can create and view their own orders)
- `/api/payments/` (authenticated users can create and view payments for their own orders)

Anonymous users can read the catalog and stores. Creating, updating, and deleting catalog/store records require an authenticated user; only a store owner can update or delete that store. Order and payment endpoints require authentication and only expose the current user's records. Use the Django admin at `/admin/` or log in through `/api-auth/login/`.

Create a store, then submit an order with its store ID and one or more product IDs and quantities. Order item prices are captured from the current product price after discount, and ordered quantities are deducted from stock. Payment records start as `pending`, and their amount is derived from the order total. These endpoints record payment metadata only; they do not process transactions through a payment gateway.

Product lists support `search` and `ordering` parameters, plus filters for `brand`, `category`, `status`, `is_featured`, and `is_active`. For example: `/api/products/?status=published&search=headphones&ordering=price`.

Product responses include related brand/category names, images and variants, plus a calculated `final_price`. Create images and variants through their respective endpoints, using the product's numeric ID.

## API documentation

- Swagger UI: `/api/docs/`
- ReDoc: `/api/redoc/`
- OpenAPI schema: `/api/schema/`

## Tests

```powershell
python manage.py test
```
