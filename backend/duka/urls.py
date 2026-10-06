from django.urls import path

from . import views

urlpatterns = [
    path("", views.home, name="home"),
    path("pos/", views.pos, name="pos"),
    path("dashboard/", views.dashboard, name="dashboard"),
    path("dashboard/export.csv", views.dashboard_export_csv, name="dashboard_export_csv"),
    path("stock/", views.stock_home, name="stock_home"),
    path("stock/receive/", views.stock_receive, name="stock_receive"),
    path("stock/products/", views.stock_products, name="stock_products"),
    path("stock-access-help/", views.stock_access_help, name="stock_access_help"),
    path("sales/", views.sales_history, name="sales_history"),
    path("sales/<int:sale_id>/", views.sale_detail, name="sale_detail"),
    path("sales/<int:sale_id>/void/", views.sale_void, name="sale_void"),
    path("sales/<int:sale_id>/return/", views.sale_return, name="sale_return"),
    path("logout/", views.logout_view, name="duka_logout"),
    path("api/products/lookup/", views.api_product_lookup, name="api_product_lookup"),
    path("api/products/search/", views.api_product_search, name="api_product_search"),
    path("api/pos/checkout/", views.api_pos_checkout, name="api_pos_checkout"),
    path("api/mpesa/initiate/", views.api_mpesa_initiate, name="api_mpesa_initiate"),
    path("api/mpesa/status/<int:payment_id>/", views.api_mpesa_status, name="api_mpesa_status"),
    path("api/mpesa/callback/", views.api_mpesa_callback, name="api_mpesa_callback"),
]
