from django.urls import path

from . import views

urlpatterns = [
    path("", views.home, name="home"),
    path("pos/", views.pos, name="pos"),
    path("dashboard/", views.dashboard, name="dashboard"),
    path("stock-access-help/", views.stock_access_help, name="stock_access_help"),
    path("sales/", views.sales_history, name="sales_history"),
    path("sales/<int:sale_id>/", views.sale_detail, name="sale_detail"),
    path("logout/", views.logout_view, name="duka_logout"),
    # API endpoints (JSON)
    path("api/products/lookup/", views.api_product_lookup, name="api_product_lookup"),
    path("api/products/search/", views.api_product_search, name="api_product_search"),
    path("api/pos/checkout/", views.api_pos_checkout, name="api_pos_checkout"),
]


