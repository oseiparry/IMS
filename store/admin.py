from django.contrib import admin
from .models import Category, Product, Transaction, TransactionItem


@admin.register(Category)
class CategoryAdmin(admin.ModelAdmin):
    list_display = ('id', 'name', 'description', 'created_at')
    search_fields = ('name',)


@admin.register(Product)
class ProductAdmin(admin.ModelAdmin):
    list_display = ('id', 'name', 'sku', 'category', 'price', 'cost', 'stock_quantity', 'low_stock_threshold')
    list_filter = ('category',)
    search_fields = ('name', 'sku')


@admin.register(Transaction)
class TransactionAdmin(admin.ModelAdmin):
    list_display = ('id', 'transaction_id', 'timestamp', 'user', 'total_amount', 'payment_method')
    list_filter = ('payment_method', 'timestamp')
    search_fields = ('transaction_id', 'customer_name')


@admin.register(TransactionItem)
class TransactionItemAdmin(admin.ModelAdmin):
    list_display = ('id', 'transaction', 'product', 'quantity', 'unit_price_at_sale')