from rest_framework import serializers
from django.conf import settings
from .models import Category, Product, Transaction, TransactionItem


class CategorySerializer(serializers.ModelSerializer):
    class Meta:
        model = Category
        fields = ['id', 'name', 'description', 'created_at']
        read_only_fields = ['created_at']


class ProductSerializer(serializers.ModelSerializer):
    category_name = serializers.CharField(source='category.name', read_only=True)
    is_low_stock = serializers.BooleanField(read_only=True)

    class Meta:
        model = Product
        fields = [
            'id', 'name', 'description', 'category', 'category_name', 'sku',
            'price', 'cost', 'stock_quantity', 'low_stock_threshold',
            'image', 'is_low_stock', 'created_at', 'updated_at'
        ]
        read_only_fields = ['created_at', 'updated_at']


class ProductListSerializer(serializers.ModelSerializer):
    category_name = serializers.CharField(source='category.name', read_only=True)
    is_low_stock = serializers.BooleanField(read_only=True)

    class Meta:
        model = Product
        fields = [
            'id', 'name', 'category', 'category_name', 'sku',
            'price', 'stock_quantity', 'low_stock_threshold',
            'image', 'is_low_stock'
        ]


class TransactionItemSerializer(serializers.ModelSerializer):
    product_name = serializers.CharField(source='product.name', read_only=True)

    class Meta:
        model = TransactionItem
        fields = ['id', 'product', 'product_name', 'quantity', 'unit_price_at_sale']


class TransactionSerializer(serializers.ModelSerializer):
    items = TransactionItemSerializer(many=True, read_only=True)
    user_name = serializers.CharField(source='user.username', read_only=True)

    class Meta:
        model = Transaction
        fields = [
            'id', 'transaction_id', 'timestamp', 'user', 'user_name',
            'total_amount', 'payment_method', 'tax_amount', 'customer_name', 'items'
        ]
        read_only_fields = ['transaction_id', 'timestamp', 'tax_amount']


class TransactionCreateSerializer(serializers.Serializer):
    items = serializers.ListField(
        child=serializers.DictField()
    )
    payment_method = serializers.ChoiceField(choices=Transaction.PAYMENT_METHODS)
    customer_name = serializers.CharField(required=False, allow_blank=True, default='')

    def validate_items(self, value):
        if not value:
            raise serializers.ValidationError("Items cannot be empty")
        # Validate each item has required fields
        for item in value:
            if 'product' not in item:
                raise serializers.ValidationError("Each item must have a 'product' field")
            if 'quantity' not in item:
                raise serializers.ValidationError("Each item must have a 'quantity' field")
        return value