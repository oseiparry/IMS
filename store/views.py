from rest_framework import viewsets, status
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework.permissions import IsAuthenticated
from django.db.models import Sum, Count, Q, F
from django.db import transaction, models
from django.utils import timezone
from datetime import timedelta
from django.conf import settings
from decimal import Decimal

from .models import Category, Product, Transaction, TransactionItem
from .serializers import (
    CategorySerializer, ProductSerializer, ProductListSerializer,
    TransactionSerializer, TransactionCreateSerializer
)


class CategoryViewSet(viewsets.ModelViewSet):
    queryset = Category.objects.all()
    serializer_class = CategorySerializer
    permission_classes = [IsAuthenticated]


class ProductViewSet(viewsets.ModelViewSet):
    queryset = Product.objects.select_related('category').all()
    permission_classes = [IsAuthenticated]

    def get_serializer_class(self):
        if self.action == 'list':
            return ProductListSerializer
        return ProductSerializer

    def get_queryset(self):
        queryset = super().get_queryset()

        # Filter by category
        category = self.request.query_params.get('category')
        if category:
            queryset = queryset.filter(category_id=category)

        # Filter low stock products
        low_stock = self.request.query_params.get('low_stock')
        if low_stock == 'true':
            queryset = queryset.filter(stock_quantity__lte=models.F('low_stock_threshold'))

        # Search by name or SKU
        search = self.request.query_params.get('search')
        if search:
            queryset = queryset.filter(
                Q(name__icontains=search) | Q(sku__icontains=search)
            )

        return queryset


class TransactionViewSet(viewsets.ModelViewSet):
    queryset = Transaction.objects.select_related('user').prefetch_related('items__product').all()
    serializer_class = TransactionSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        queryset = super().get_queryset()

        # Filter by date
        start_date = self.request.query_params.get('start_date')
        end_date = self.request.query_params.get('end_date')

        if start_date:
            queryset = queryset.filter(timestamp__date__gte=start_date)
        if end_date:
            queryset = queryset.filter(timestamp__date__lte=end_date)

        return queryset.order_by('-timestamp')

    def create(self, request, *args, **kwargs):
        serializer = TransactionCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        items_data = serializer.validated_data['items']
        payment_method = serializer.validated_data['payment_method']
        customer_name = serializer.validated_data.get('customer_name', '')

        # Calculate totals
        subtotal = 0
        items_to_create = []

        with transaction.atomic():
            for item in items_data:
                product_id = item.get('product')
                quantity = item.get('quantity')

                try:
                    product = Product.objects.select_for_update().get(pk=product_id)
                except Product.DoesNotExist:
                    return Response(
                        {'error': f'Product with id {product_id} not found'},
                        status=status.HTTP_400_BAD_REQUEST
                    )

                if product.stock_quantity < quantity:
                    return Response(
                        {'error': f'Insufficient stock for {product.name}. Available: {product.stock_quantity}'},
                        status=status.HTTP_400_BAD_REQUEST
                    )

                # Decrement stock
                product.stock_quantity -= quantity
                product.save()

                # Store price at time of sale
                unit_price = product.price
                subtotal += unit_price * quantity

                items_to_create.append(TransactionItem(
                    product=product,
                    quantity=quantity,
                    unit_price_at_sale=unit_price
                ))

            # Calculate tax and total
            tax_rate = Decimal(str(getattr(settings, 'TAX_RATE', 0.10)))
            tax_amount = subtotal * tax_rate
            total_amount = subtotal + tax_amount

            # Create transaction
            transaction_obj = Transaction.objects.create(
                user=request.user,
                total_amount=total_amount,
                payment_method=payment_method,
                tax_amount=tax_amount,
                customer_name=customer_name
            )

            # Create transaction items
            for item in items_to_create:
                item.transaction = transaction_obj

            TransactionItem.objects.bulk_create(items_to_create)

        return Response(
            TransactionSerializer(transaction_obj).data,
            status=status.HTTP_201_CREATED
        )


class DashboardViewSet(viewsets.ViewSet):
    permission_classes = [IsAuthenticated]

    @action(detail=False, methods=['get'])
    def stats(self, request):
        today = timezone.now().date()
        today_start = timezone.make_aware(timezone.datetime.combine(today, timezone.datetime.min.time()))
        today_end = timezone.make_aware(timezone.datetime.combine(today, timezone.datetime.max.time()))

        # Today's revenue
        today_revenue = Transaction.objects.filter(
            timestamp__gte=today_start,
            timestamp__lte=today_end
        ).aggregate(total=Sum('total_amount'))['total'] or 0

        # Today's transaction count
        today_transactions = Transaction.objects.filter(
            timestamp__gte=today_start,
            timestamp__lte=today_end
        ).count()

        # Low stock products count
        low_stock_count = Product.objects.filter(
            stock_quantity__lte=models.F('low_stock_threshold')
        ).count()

        # Last 7 days sales
        seven_days_ago = today_start - timedelta(days=6)
        daily_sales = []
        for i in range(7):
            day = seven_days_ago + timedelta(days=i)
            day_start = timezone.make_aware(timezone.datetime.combine(day, timezone.datetime.min.time()))
            day_end = timezone.make_aware(timezone.datetime.combine(day, timezone.datetime.max.time()))

            day_revenue = Transaction.objects.filter(
                timestamp__gte=day_start,
                timestamp__lte=day_end
            ).aggregate(total=Sum('total_amount'))['total'] or 0

            day_count = Transaction.objects.filter(
                timestamp__gte=day_start,
                timestamp__lte=day_end
            ).count()

            daily_sales.append({
                'date': day.strftime('%Y-%m-%d'),
                'revenue': float(day_revenue),
                'transactions': day_count
            })

        return Response({
            'today_revenue': float(today_revenue),
            'today_transactions': today_transactions,
            'low_stock_count': low_stock_count,
            'daily_sales': daily_sales
        })