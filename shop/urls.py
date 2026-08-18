from django.urls import path
from . import views

urlpatterns = [
    path("", views.dashboard, name="dashboard"),
    path("products/", views.product_list, name="product_list"),
    path("products/add/", views.product_create, name="product_create"),
    path("products/<int:pk>/edit/", views.product_update, name="product_update"),
    path("categories/", views.category_list, name="category_list"),
    path("categories/add/", views.category_create, name="category_create"),
    path("suppliers/", views.supplier_list, name="supplier_list"),
    path("suppliers/add/", views.supplier_create, name="supplier_create"),
    path("customers/", views.customer_list, name="customer_list"),
    path("customers/add/", views.customer_create, name="customer_create"),
    path("expenses/", views.expense_list, name="expense_list"),
    path("expenses/add/", views.expense_create, name="expense_create"),
    path("sales/", views.sale_list, name="sale_list"),
    path("sales/new/", views.sale_create, name="sale_create"),
    path("sales/<int:pk>/receipt/", views.receipt, name="receipt"),
    path("day-sales/", views.day_sales_entry, name="day_sales_entry"),
    path("day-sales/weekly/", views.day_sales_weekly, name="day_sales_weekly"),
    path("api/sales-day/", views.sales_day_detail, name="sales_day_detail"),
    path("api/sales-day/export/", views.sales_day_export, name="sales_day_export"),
    path("api/sales-range/export/", views.sales_range_export, name="sales_range_export"),
]
