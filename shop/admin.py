from django.contrib import admin
from .models import (
    Category, Supplier, Customer, Product, Purchase, PurchaseItem,
    Sale, SaleItem, Expense
)
from .models import DaySale

admin.site.register([Category, Supplier, Customer, Product, Purchase, PurchaseItem, Sale, SaleItem, Expense, DaySale])
