from django.contrib import admin
from .models import Transaction, Category, Budget, RecurringTransaction, Invoice, InvoiceItem, ActivityLog, Product, Sale, Purchase, Customer

@admin.register(Category)
class CategoryAdmin(admin.ModelAdmin):
    list_display = ('name', 'type', 'user')
    list_filter = ('type', 'user')

@admin.register(Transaction)
class TransactionAdmin(admin.ModelAdmin):
    list_display = ('title', 'amount', 'type', 'category', 'date', 'user')
    list_filter = ('type', 'date', 'category', 'user')
    search_fields = ('title',)

@admin.register(Budget)
class BudgetAdmin(admin.ModelAdmin):
    list_display = ('category', 'amount', 'month', 'user')

@admin.register(RecurringTransaction)
class RecurringTransactionAdmin(admin.ModelAdmin):
    list_display = ('title', 'amount', 'frequency', 'next_date', 'is_active', 'user')
    list_filter = ('frequency', 'is_active', 'user')

class InvoiceItemInline(admin.TabularInline):
    model = InvoiceItem
    extra = 1

@admin.register(Invoice)
class InvoiceAdmin(admin.ModelAdmin):
    list_display = ('title', 'client_name', 'amount', 'is_paid', 'created_at', 'user')
    list_filter = ('is_paid', 'user')
    inlines = [InvoiceItemInline]

@admin.register(ActivityLog)
class ActivityLogAdmin(admin.ModelAdmin):
    list_display = ('user', 'action', 'timestamp')
    list_filter = ('user', 'timestamp')

@admin.register(Product)
class ProductAdmin(admin.ModelAdmin):
    list_display = ('name', 'category', 'selling_price', 'cost_price', 'stock_quantity', 'user')
    list_filter = ('category', 'user')
    search_fields = ('name', 'category')

@admin.register(Sale)
class SaleAdmin(admin.ModelAdmin):
    list_display = ('product', 'quantity', 'total_price', 'discount', 'customer', 'date', 'user')
    list_filter = ('date', 'user')
    search_fields = ('customer_name', 'customer__name', 'product__name')

@admin.register(Customer)
class CustomerAdmin(admin.ModelAdmin):
    list_display = ('name', 'phone', 'loyalty_points', 'user')
    list_filter = ('user',)
    search_fields = ('name', 'phone')

@admin.register(Purchase)
class PurchaseAdmin(admin.ModelAdmin):
    list_display = ('product', 'quantity', 'cost_price', 'supplier', 'date', 'user')
    list_filter = ('date', 'user')
    search_fields = ('supplier', 'product__name')
