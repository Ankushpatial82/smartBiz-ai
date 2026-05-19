from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth import login, logout, authenticate
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.db.models import Sum, Count, F
from django.http import HttpResponse, JsonResponse
from django.core.paginator import Paginator
from django.utils import timezone
from datetime import timedelta
import datetime
import json
from django.views.generic import ListView, CreateView, DetailView, UpdateView, DeleteView, TemplateView
from django.contrib.auth.mixins import LoginRequiredMixin
from django.urls import reverse_lazy

from rest_framework import viewsets
from rest_framework.permissions import IsAuthenticated

import csv
import io
from .models import Transaction, Category, Budget, RecurringTransaction, Invoice, ActivityLog, Product, Sale, Purchase, Customer
from .forms import (
    TransactionForm, CategoryForm, BudgetForm, RecurringTransactionForm, InvoiceForm, 
    CustomUserCreationForm, CustomLoginForm, ProductForm, SaleForm, PurchaseForm, CustomerForm, CSVUploadForm
)
from .serializers import TransactionSerializer, CategorySerializer

def log_activity(user, action):
    ActivityLog.objects.create(user=user, action=action)

def preload_default_categories(user):
    defaults = [
        {"name": "Food", "type": Category.EXPENSE, "color": "#ffc107", "icon": "bi-basket", "is_favorite": True},
        {"name": "Travel", "type": Category.EXPENSE, "color": "#0dcaf0", "icon": "bi-car-front", "is_favorite": True},
        {"name": "Shopping", "type": Category.EXPENSE, "color": "#d63384", "icon": "bi-bag", "is_favorite": False},
        {"name": "Salary", "type": Category.INCOME, "color": "#198754", "icon": "bi-cash", "is_favorite": True},
        {"name": "Bills", "type": Category.EXPENSE, "color": "#dc3545", "icon": "bi-receipt", "is_favorite": True},
        {"name": "Entertainment", "type": Category.EXPENSE, "color": "#6f42c1", "icon": "bi-controller", "is_favorite": False},
    ]
    for cat in defaults:
        Category.objects.create(user=user, **cat)

# Auth Views
def signup(request):
    if request.user.is_authenticated:
        return redirect('dashboard')
        
    if request.method == "POST":
        form = CustomUserCreationForm(request.POST)
        if form.is_valid():
            user = form.save()
            preload_default_categories(user)
            login(request, user)
            log_activity(user, "Signed up")
            messages.success(request, f"Welcome {user.username}! Your account has been created.")
            return redirect("dashboard")
    else:
        form = CustomUserCreationForm()
    return render(request, "core/signup.html", {"form": form})

def login_view(request):
    if request.user.is_authenticated:
        return redirect('dashboard')
        
    if request.method == "POST":
        form = CustomLoginForm(request, data=request.POST)
        if form.is_valid():
            username = form.cleaned_data.get('username')
            password = form.cleaned_data.get('password')
            remember_me = form.cleaned_data.get('remember_me')
            user = authenticate(username=username, password=password)
            if user is not None:
                login(request, user)
                if not remember_me:
                    request.session.set_expiry(0) # Session closes when browser closes
                else:
                    request.session.set_expiry(1209600) # 2 weeks
                log_activity(user, "Logged in")
                messages.success(request, f"Welcome back, {username}!")
                return redirect("dashboard")
        else:
            messages.error(request, "Invalid username or password.")
    else:
        form = CustomLoginForm()
    return render(request, "core/login.html", {"form": form})

def logout_view(request):
    if request.user.is_authenticated:
        log_activity(request.user, "Logged out")
        logout(request)
        messages.success(request, "You have been successfully logged out.")
    return redirect("login")

# DRF ViewSets
class TransactionViewSet(viewsets.ModelViewSet):
    serializer_class = TransactionSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        return Transaction.objects.filter(user=self.request.user)

    def perform_create(self, serializer):
        serializer.save(user=self.request.user)

class CategoryViewSet(viewsets.ModelViewSet):
    serializer_class = CategorySerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        return Category.objects.filter(user=self.request.user)

    def perform_create(self, serializer):
        serializer.save(user=self.request.user)

def landing_page(request):
    if request.user.is_authenticated:
        return redirect('dashboard')
    return render(request, "core/landing.html")

# Main Views
@login_required
def dashboard(request):
    user = request.user
    today = timezone.now().date()
    current_month = today.replace(day=1)
    
    # Process recurring transactions
    process_recurring(user)

    transactions = Transaction.objects.filter(user=user).select_related('category')
    
    # Monthly Stats
    monthly_txs = transactions.filter(date__year=today.year, date__month=today.month)
    total_income = monthly_txs.filter(type=Transaction.INCOME).aggregate(Sum("amount"))["amount__sum"] or 0
    total_expense = monthly_txs.filter(type=Transaction.EXPENSE).aggregate(Sum("amount"))["amount__sum"] or 0
    balance = total_income - total_expense

    # Smart Notifications
    alerts = []
    # 1. No transactions added for a long time (e.g. 7 days)
    last_tx = transactions.first()
    if not last_tx or (timezone.now() - last_tx.date).days > 7:
        alerts.append("You haven't logged any transactions in the last 7 days. Keep your accounts updated!")
    
    # 2. Budget exceeded
    budgets = Budget.objects.filter(user=user, month__year=today.year, month__month=today.month).select_related('category')
    budget_statuses = []
    for budget in budgets:
        spent = monthly_txs.filter(category=budget.category, type=Transaction.EXPENSE).aggregate(Sum("amount"))["amount__sum"] or 0
        status = {
            "category": budget.category.name,
            "limit": budget.amount,
            "spent": spent,
            "remaining": budget.amount - spent,
            "exceeded": spent > budget.amount
        }
        budget_statuses.append(status)
        if status["exceeded"]:
            alerts.append(f"Budget exceeded for category '{budget.category.name}'! (Spent: ₹{spent} / Limit: ₹{budget.amount})")

    # Categories for chart
    categories_expenses = list(monthly_txs.filter(type=Transaction.EXPENSE).values('category__name', 'category__color').annotate(total=Sum('amount')))
    
    # AI Insights
    insights = []
    last_month = current_month - timedelta(days=1)
    last_month_txs = transactions.filter(date__year=last_month.year, date__month=last_month.month)
    lm_inc = last_month_txs.filter(type=Transaction.INCOME).aggregate(Sum("amount"))["amount__sum"] or 0
    lm_exp = last_month_txs.filter(type=Transaction.EXPENSE).aggregate(Sum("amount"))["amount__sum"] or 0
    lm_saved = lm_inc - lm_exp
    
    if lm_saved > 0:
        if balance < lm_saved:
            insights.append(f"📉 You are saving ₹{lm_saved - balance} less than last month. Watch your spending!")
        elif balance > lm_saved:
            insights.append(f"🎉 Great job! You've saved ₹{balance - lm_saved} more than last month.")
            
    highest_cat = monthly_txs.filter(type=Transaction.EXPENSE).values('category__name').annotate(total=Sum('amount')).order_by('-total').first()
    if highest_cat:
        insights.append(f"🔥 Your highest expense category this month is '{highest_cat['category__name']}' (₹{highest_cat['total']}).")
    
    # Recent Transactions
    recent_txs = transactions[:5]

    # Shopkeeper Stats
    today_sales = Sale.objects.filter(user=user, date__date=today).aggregate(Sum('total_price'))['total_price__sum'] or 0
    today_purchases = Purchase.objects.filter(user=user, date__date=today).aggregate(
        total=Sum(F('quantity') * F('cost_price'))
    )['total'] or 0
    today_profit = today_sales - today_purchases

    month_sales = Sale.objects.filter(user=user, date__year=today.year, date__month=today.month).aggregate(Sum('total_price'))['total_price__sum'] or 0
    month_purchases = Purchase.objects.filter(user=user, date__year=today.year, date__month=today.month).aggregate(
        total=Sum(F('quantity') * F('cost_price'))
    )['total'] or 0
    month_profit = month_sales - month_purchases

    # Retail Insights
    low_stock_count = Product.objects.filter(user=user, stock_quantity__lt=5).count()
    if low_stock_count > 0:
        insights.append(f"⚠️ Warning: {low_stock_count} products are low on stock! Restock soon to avoid loss.")

    if month_profit < 0:
        insights.append(f"📉 Alert: Your monthly business profit is currently negative (₹{month_profit}). Review your pricing or costs.")
    elif month_profit > 10000:
         insights.append(f"🚀 Business is booming! You've made ₹{month_profit} in profit this month.")

    top_3_categories = list(monthly_txs.filter(type=Transaction.EXPENSE).values('category__name', 'category__icon', 'category__color').annotate(total=Sum('amount')).order_by('-total')[:3])
    
    # Trend Data (Last 7 days)
    days = []
    sales_trend = []
    profit_trend = []
    for i in range(6, -1, -1):
        d = today - timedelta(days=i)
        days.append(d.strftime('%b %d'))
        s = Sale.objects.filter(user=user, date__date=d).aggregate(Sum('total_price'))['total_price__sum'] or 0
        pur_cost = Purchase.objects.filter(user=user, date__date=d).aggregate(
            total=Sum(F('quantity') * F('cost_price'))
        )['total'] or 0
        p = s - pur_cost
        sales_trend.append(float(s))
        profit_trend.append(float(p))

    stock_value = Product.objects.filter(user=user).aggregate(total=Sum(F('stock_quantity') * F('cost_price')))['total'] or 0

    context = {
        "balance": balance,
        "total_income": total_income,
        "total_expense": total_expense,
        "today_profit": today_profit,
        "month_profit": month_profit,
        "stock_value": stock_value,
        "days": json.dumps(days),
        "sales_trend": json.dumps(sales_trend),
        "profit_trend": json.dumps(profit_trend),
        "alerts": alerts,
        "insights": insights,
        "top_3_categories": top_3_categories,
        "budget_statuses": budget_statuses,
        "recent_transactions": recent_txs,
        "categories_expenses": json.dumps(categories_expenses, default=str),
    }
    return render(request, "core/dashboard.html", context)

from dateutil.relativedelta import relativedelta

def process_recurring(user):
    today = timezone.now().date()
    recurring = RecurringTransaction.objects.filter(user=user, is_active=True, next_date__lte=today)
    for req in recurring:
        # Loop in case multiple occurrences were missed
        while req.next_date <= today:
            Transaction.objects.create(
                user=user,
                category=req.category,
                title=req.title,
                amount=req.amount,
                type=req.type,
                date=timezone.make_aware(datetime.datetime.combine(req.next_date, datetime.time.min))
            )
            # Update next_date
            if req.frequency == RecurringTransaction.DAILY:
                req.next_date += timedelta(days=1)
            elif req.frequency == RecurringTransaction.WEEKLY:
                req.next_date += timedelta(weeks=1)
            elif req.frequency == RecurringTransaction.MONTHLY:
                req.next_date += relativedelta(months=1)
        req.save()

@login_required
def transaction_list(request):
    txs = Transaction.objects.filter(user=request.user).select_related('category')
    categories = Category.objects.filter(user=request.user)
    paginator = Paginator(txs, 15)
    page_number = request.GET.get('page')
    page_obj = paginator.get_page(page_number)
    return render(request, "core/transaction_list.html", {
        "page_obj": page_obj,
        "categories": categories
    })

@login_required
def add_transaction(request):
    if request.method == "POST":
        form = TransactionForm(request.POST, user=request.user)
        if form.is_valid():
            tx = form.save(commit=False)
            tx.user = request.user
            tx.save()
            log_activity(request.user, f"Added transaction {tx.title}")
            messages.success(request, "Transaction added!")
            return redirect("transaction_list")
    else:
        form = TransactionForm(user=request.user)
    return render(request, "core/form_template.html", {"form": form, "title": "Add Transaction"})

@login_required
def category_list(request):
    categories = Category.objects.filter(user=request.user)
    return render(request, "core/category_list.html", {"categories": categories})

@login_required
def add_category(request):
    if request.method == "POST":
        form = CategoryForm(request.POST)
        if form.is_valid():
            cat = form.save(commit=False)
            cat.user = request.user
            cat.save()
            log_activity(request.user, f"Added category {cat.name}")
            messages.success(request, "Category added!")
            return redirect("category_list")
    else:
        form = CategoryForm()
    return render(request, "core/form_template.html", {"form": form, "title": "Add Category"})

@login_required
def edit_category(request, pk):
    cat = get_object_or_404(Category, pk=pk, user=request.user)
    if request.method == "POST":
        form = CategoryForm(request.POST, instance=cat)
        if form.is_valid():
            form.save()
            log_activity(request.user, f"Updated category {cat.name}")
            messages.success(request, "Category updated!")
            return redirect("category_list")
    else:
        form = CategoryForm(instance=cat)
    return render(request, "core/form_template.html", {"form": form, "title": "Edit Category"})

@login_required
def delete_category(request, pk):
    cat = get_object_or_404(Category, pk=pk, user=request.user)
    if request.method == "POST":
        log_activity(request.user, f"Deleted category {cat.name}")
        cat.delete()
        messages.success(request, "Category deleted!")
        return redirect("category_list")
    return render(request, "core/form_template.html", {"form": None, "title": f"Delete Category: {cat.name}?", "is_delete": True})

@login_required
def budget_list(request):
    budgets = Budget.objects.filter(user=request.user).select_related('category')
    return render(request, "core/budget_list.html", {"budgets": budgets})

@login_required
def add_budget(request):
    if request.method == "POST":
        form = BudgetForm(request.POST, user=request.user)
        if form.is_valid():
            b = form.save(commit=False)
            b.user = request.user
            b.save()
            log_activity(request.user, f"Added budget for {b.category.name}")
            messages.success(request, "Budget added!")
            return redirect("budget_list")
    else:
        form = BudgetForm(user=request.user)
    return render(request, "core/form_template.html", {"form": form, "title": "Add Budget"})

@login_required
def recurring_list(request):
    recurring = RecurringTransaction.objects.filter(user=request.user).select_related('category')
    return render(request, "core/recurring_list.html", {"recurring": recurring})

@login_required
def add_recurring(request):
    if request.method == "POST":
        form = RecurringTransactionForm(request.POST, user=request.user)
        if form.is_valid():
            rt = form.save(commit=False)
            rt.user = request.user
            rt.save()
            log_activity(request.user, f"Added recurring tx {rt.title}")
            messages.success(request, "Recurring transaction added!")
            return redirect("recurring_list")
    else:
        form = RecurringTransactionForm(user=request.user)
    return render(request, "core/form_template.html", {"form": form, "title": "Add Recurring Transaction"})

@login_required
def invoice_list(request):
    invoices = Invoice.objects.filter(user=request.user)
    return render(request, "core/invoice_list.html", {"invoices": invoices})

@login_required
def add_invoice(request):
    if request.method == "POST":
        form = InvoiceForm(request.POST)
        if form.is_valid():
            inv = form.save(commit=False)
            inv.user = request.user
            inv.save()
            log_activity(request.user, f"Created invoice {inv.title}")
            messages.success(request, "Invoice created!")
            return redirect("invoice_list")
    else:
        form = InvoiceForm()
    return render(request, "core/form_template.html", {"form": form, "title": "Create Invoice"})

@login_required
def export_json(request):
    txs = Transaction.objects.filter(user=request.user).select_related('category')
    data = []
    for tx in txs:
        data.append({
            "id": tx.id,
            "title": tx.title,
            "amount": str(tx.amount),
            "type": tx.type,
            "category": tx.category.name if tx.category else None,
            "date": tx.date.isoformat()
        })
    log_activity(request.user, "Exported transactions to JSON")
    response = HttpResponse(json.dumps(data, indent=2), content_type="application/json")
    response['Content-Disposition'] = 'attachment; filename="transactions.json"'
    return response

def suggest_category_logic(title, user):
    title_lower = title.lower()
    if any(word in title_lower for word in ["food", "swiggy", "zomato", "restaurant", "burger", "pizza"]):
        return Category.objects.filter(user=user, name__icontains="Food").first()
    if any(word in title_lower for word in ["uber", "ola", "travel", "flight", "train", "cab"]):
        return Category.objects.filter(user=user, name__icontains="Travel").first()
    if any(word in title_lower for word in ["salary", "wage", "bonus"]):
        return Category.objects.filter(user=user, name__icontains="Salary").first()
    if any(word in title_lower for word in ["shopping", "amazon", "flipkart", "myntra", "clothes"]):
        return Category.objects.filter(user=user, name__icontains="Shopping").first()
    if any(word in title_lower for word in ["bill", "electricity", "water", "rent", "recharge", "wifi"]):
        return Category.objects.filter(user=user, name__icontains="Bills").first()
    return None

@login_required
def api_suggest_category(request):
    title = request.GET.get('title', '')
    cat = suggest_category_logic(title, request.user)
    if cat:
        return JsonResponse({"category_id": cat.id})
    return JsonResponse({"category_id": None})

@login_required
def import_json(request):
    if request.method == "POST" and request.FILES.get("json_file"):
        try:
            file = request.FILES["json_file"]
            data = json.load(file)
            count = 0
            for item in data:
                category = None
                if item.get("category"):
                    category, _ = Category.objects.get_or_create(
                        user=request.user, 
                        name=item["category"],
                        defaults={"type": item.get("type", Category.EXPENSE)}
                    )
                
                # Parse date if it's a string
                tx_date = item.get("date", timezone.now())
                if isinstance(tx_date, str):
                    try:
                        tx_date = datetime.datetime.fromisoformat(tx_date.replace('Z', '+00:00'))
                        if timezone.is_naive(tx_date):
                            tx_date = timezone.make_aware(tx_date)
                    except ValueError:
                        tx_date = timezone.now()

                Transaction.objects.create(
                    user=request.user,
                    title=item.get("title", "Imported Transaction"),
                    amount=item.get("amount", 0),
                    type=item.get("type", Transaction.EXPENSE),
                    category=category,
                    date=tx_date
                )
                count += 1
            
            log_activity(request.user, f"Imported {count} transactions from JSON")
            messages.success(request, f"Successfully imported {count} transactions!")
        except Exception as e:
            messages.error(request, f"Error importing data: {str(e)}")
    return redirect("transaction_list")

# --- SHOPKEEPER CLASS-BASED VIEWS ---

class ProductListView(LoginRequiredMixin, ListView):
    model = Product
    template_name = "core/product_list.html"
    context_object_name = "products"

    def get_queryset(self):
        queryset = Product.objects.filter(user=self.request.user)
        search = self.request.GET.get('q')
        category = self.request.GET.get('category')
        if search:
            queryset = queryset.filter(name__icontains=search)
        if category:
            queryset = queryset.filter(category__icontains=category)
        return queryset

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["categories"] = Product.objects.filter(user=self.request.user).values_list('category', flat=True).distinct()
        return context

class ProductCreateView(LoginRequiredMixin, CreateView):
    model = Product
    form_class = ProductForm
    template_name = "core/form_template.html"
    success_url = reverse_lazy("product_list")

    def get_form_kwargs(self):
        kwargs = super().get_form_kwargs()
        kwargs['user'] = self.request.user
        return kwargs

    def form_valid(self, form):
        form.instance.user = self.request.user
        log_activity(self.request.user, f"Added product: {form.instance.name}")
        messages.success(self.request, "Product added successfully!")
        return super().form_valid(form)

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["title"] = "Add New Product"
        return context

class ProductUpdateView(LoginRequiredMixin, UpdateView):
    model = Product
    form_class = ProductForm
    template_name = "core/form_template.html"
    success_url = reverse_lazy("product_list")

    def get_queryset(self):
        return Product.objects.filter(user=self.request.user)

    def get_form_kwargs(self):
        kwargs = super().get_form_kwargs()
        kwargs['user'] = self.request.user
        return kwargs

    def form_valid(self, form):
        log_activity(self.request.user, f"Updated product: {self.object.name}")
        messages.success(self.request, "Product updated!")
        return super().form_valid(form)

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["title"] = f"Edit Product: {self.object.name}"
        return context

class ProductDeleteView(LoginRequiredMixin, DeleteView):
    model = Product
    template_name = "core/form_template.html"
    success_url = reverse_lazy("product_list")

    def get_queryset(self):
        return Product.objects.filter(user=self.request.user)

    def delete(self, request, *args, **kwargs):
        product = self.get_object()
        log_activity(self.request.user, f"Deleted product: {product.name}")
        messages.success(self.request, "Product deleted!")
        return super().delete(request, *args, **kwargs)

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["title"] = f"Delete Product: {self.object.name}?"
        context["is_delete"] = True
        return context

class BulkProductUploadView(LoginRequiredMixin, TemplateView):
    template_name = "core/form_template.html"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["title"] = "Bulk Upload Products (CSV)"
        context["form"] = CSVUploadForm()
        context["help_text"] = "Upload a CSV with columns: name, category, cost_price, selling_price, stock_quantity"
        return context

    def post(self, request, *args, **kwargs):
        form = CSVUploadForm(request.POST, request.FILES)
        if form.is_valid():
            csv_file = request.FILES['csv_file']
            decoded_file = csv_file.read().decode('utf-8')
            io_string = io.StringIO(decoded_file)
            reader = csv.DictReader(io_string)
            count = 0
            for row in reader:
                Product.objects.create(
                    user=request.user,
                    name=row.get('name'),
                    category=row.get('category'),
                    cost_price=row.get('cost_price', 0),
                    selling_price=row.get('selling_price', 0),
                    stock_quantity=row.get('stock_quantity', 0)
                )
                count += 1
            log_activity(request.user, f"Bulk uploaded {count} products")
            messages.success(request, f"Successfully uploaded {count} products!")
            return redirect("product_list")
        return self.get(request)

class DefaultProductLoaderView(LoginRequiredMixin, TemplateView):
    def get(self, request, *args, **kwargs):
        defaults = [
            {"name": "Milk (1L)", "category": "Grocery", "cost_price": 50, "selling_price": 60, "stock_quantity": 20},
            {"name": "Bread (Large)", "category": "Grocery", "cost_price": 30, "selling_price": 40, "stock_quantity": 15},
            {"name": "Notebook A4", "category": "Stationery", "cost_price": 40, "selling_price": 60, "stock_quantity": 50},
            {"name": "Pen (Blue)", "category": "Stationery", "cost_price": 5, "selling_price": 10, "stock_quantity": 100},
            {"name": "T-Shirt (White)", "category": "Clothing", "cost_price": 200, "selling_price": 350, "stock_quantity": 10},
        ]
        count = 0
        for item in defaults:
            Product.objects.get_or_create(
                user=request.user,
                name=item["name"],
                defaults=item
            )
            count += 1
        log_activity(request.user, f"Loaded {count} default products")
        messages.success(request, f"Loaded {count} default products into your inventory!")
        return redirect("product_list")

# Functional view kept for simple invoice display
@login_required
def sale_invoice(request, pk):
    sale = get_object_or_404(Sale, pk=pk, user=request.user)
    return render(request, "core/invoice_detail.html", {"sale": sale})

class SaleListView(LoginRequiredMixin, ListView):
    model = Sale
    template_name = "core/sale_list.html"
    context_object_name = "sales"

    def get_queryset(self):
        return Sale.objects.filter(user=self.request.user).select_related('product').order_by("-date")

class SaleCreateView(LoginRequiredMixin, CreateView):
    model = Sale
    form_class = SaleForm
    template_name = "core/form_template.html"

    def get_form_kwargs(self):
        kwargs = super().get_form_kwargs()
        kwargs['user'] = self.request.user
        return kwargs

    def form_valid(self, form):
        form.instance.user = self.request.user
        log_activity(self.request.user, f"Recorded sale for {form.instance.product.name}")
        messages.success(self.request, "Sale recorded!")
        return super().form_valid(form)

    def get_success_url(self):
        return reverse_lazy("sale_invoice", kwargs={"pk": self.object.pk})

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["title"] = "Record New Sale"
        return context

class PurchaseListView(LoginRequiredMixin, ListView):
    model = Purchase
    template_name = "core/purchase_list.html"
    context_object_name = "purchases"

    def get_queryset(self):
        return Purchase.objects.filter(user=self.request.user).select_related('product').order_by("-date")

class PurchaseCreateView(LoginRequiredMixin, CreateView):
    model = Purchase
    form_class = PurchaseForm
    template_name = "core/form_template.html"
    success_url = reverse_lazy("purchase_list")

    def get_form_kwargs(self):
        kwargs = super().get_form_kwargs()
        kwargs['user'] = self.request.user
        return kwargs

    def form_valid(self, form):
        form.instance.user = self.request.user
        log_activity(self.request.user, f"Recorded purchase for {form.instance.product.name}")
        messages.success(self.request, "Purchase recorded!")
        return super().form_valid(form)

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["title"] = "Record New Purchase"
        return context

class DailyReportView(LoginRequiredMixin, TemplateView):
    template_name = "core/daily_report.html"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        today = timezone.now().date()
        user = self.request.user
        sales = Sale.objects.filter(user=user, date__date=today)
        purchases = Purchase.objects.filter(user=user, date__date=today)
        
        total_sales = sales.aggregate(Sum('total_price'))['total_price__sum'] or 0
        total_purchases = purchases.aggregate(
            total=Sum(F('quantity') * F('cost_price'))
        )['total'] or 0
        
        context.update({
            "today": today,
            "sales": sales,
            "purchases": purchases,
            "total_sales": total_sales,
            "total_purchases": total_purchases,
            "profit": total_sales - total_purchases,
            "top_selling": sales.values('product__name').annotate(total_qty=Sum('quantity')).order_by('-total_qty').first(),
            "low_stock": Product.objects.filter(user=user, stock_quantity__lt=5),
            "total_customers": Customer.objects.filter(user=user).count(),
        })
        return context

class POSBillingView(LoginRequiredMixin, TemplateView):
    template_name = "core/pos_system.html"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["products"] = Product.objects.filter(user=self.request.user, stock_quantity__gt=0)
        context["customers"] = Customer.objects.filter(user=self.request.user)
        return context

    def post(self, request, *args, **kwargs):
        product_id = request.POST.get('product_id')
        customer_id = request.POST.get('customer_id')
        quantity = int(request.POST.get('quantity', 1))
        discount = float(request.POST.get('discount', 0))
        
        product = get_object_or_404(Product, pk=product_id, user=request.user)
        customer = Customer.objects.filter(pk=customer_id, user=request.user).first() if customer_id else None
        
        sale = Sale.objects.create(
            user=request.user,
            product=product,
            customer=customer,
            quantity=quantity,
            price=product.selling_price,
            discount=discount,
            date=timezone.now()
        )
        log_activity(request.user, f"POS Sale: {product.name}")
        messages.success(request, f"Sale recorded for {product.name}!")
        return redirect("sale_invoice", pk=sale.pk)

class CustomerListView(LoginRequiredMixin, ListView):
    model = Customer
    template_name = "core/customer_list.html"
    context_object_name = "customers"

    def get_queryset(self):
        return Customer.objects.filter(user=self.request.user).annotate(
            total_purchases=Sum('sales__total_price'), 
            sales_count=Count('sales')
        )

class CustomerCreateView(LoginRequiredMixin, CreateView):
    model = Customer
    form_class = CustomerForm
    template_name = "core/form_template.html"
    success_url = reverse_lazy("customer_list")

    def form_valid(self, form):
        form.instance.user = self.request.user
        log_activity(self.request.user, f"Added customer: {form.instance.name}")
        messages.success(self.request, "Customer added!")
        return super().form_valid(form)

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["title"] = "Add New Customer"
        return context

class CustomerDetailView(LoginRequiredMixin, DetailView):
    model = Customer
    template_name = "core/customer_detail.html"
    context_object_name = "customer"

    def get_queryset(self):
        return Customer.objects.filter(user=self.request.user)

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["history"] = Sale.objects.filter(customer=self.object).order_by('-date')
        return context

# PDF Generation
from reportlab.pdfgen import canvas
from reportlab.lib.pagesizes import A4
from reportlab.lib import colors
from io import BytesIO

@login_required
def download_invoice_pdf(request, pk):
    sale = get_object_or_404(Sale, pk=pk, user=request.user)
    
    buffer = BytesIO()
    p = canvas.Canvas(buffer, pagesize=A4)
    width, height = A4
    
    p.setFont("Helvetica-Bold", 20)
    p.drawString(100, height - 100, "SMART BIZ AI - INVOICE")
    
    p.setFont("Helvetica", 12)
    p.drawString(100, height - 140, f"Customer: {sale.customer_name or 'N/A'}")
    p.drawString(100, height - 160, f"Date: {sale.date.strftime('%Y-%m-%d %H:%M')}")
    
    p.line(100, height - 180, width - 100, height - 180)
    
    p.setFont("Helvetica-Bold", 12)
    p.drawString(100, height - 200, "Product")
    p.drawString(300, height - 200, "Qty")
    p.drawString(400, height - 200, "Price")
    p.drawString(500, height - 200, "Total")
    
    p.setFont("Helvetica", 12)
    p.drawString(100, height - 220, sale.product.name)
    p.drawString(300, height - 220, str(sale.quantity))
    p.drawString(400, height - 220, f"INR {sale.price}")
    p.drawString(500, height - 220, f"INR {sale.total_price}")
    
    p.line(100, height - 240, width - 100, height - 240)
    
    p.setFont("Helvetica-Bold", 14)
    p.drawString(400, height - 260, f"Grand Total: INR {sale.total_price}")
    
    p.showPage()
    p.save()
    
    buffer.seek(0)
    return HttpResponse(buffer, content_type='application/pdf', 
                        headers={'Content-Disposition': f'attachment; filename="invoice_{sale.id}.pdf"'})

@login_required
def download_daily_report_pdf(request):
    today = timezone.now().date()
    sales = Sale.objects.filter(user=request.user, date__date=today)
    purchases = Purchase.objects.filter(user=request.user, date__date=today)
    
    total_sales = sales.aggregate(Sum('total_price'))['total_price__sum'] or 0
    total_purchases = purchases.aggregate(
        total=Sum(F('quantity') * F('cost_price'))
    )['total'] or 0
    profit = total_sales - total_purchases
    
    buffer = BytesIO()
    p = canvas.Canvas(buffer, pagesize=A4)
    width, height = A4
    
    p.setFont("Helvetica-Bold", 20)
    p.drawString(100, height - 100, f"DAILY REPORT - {today}")
    
    p.setFont("Helvetica-Bold", 14)
    p.drawString(100, height - 140, "Summary:")
    p.setFont("Helvetica", 12)
    p.drawString(120, height - 160, f"Total Sales: INR {total_sales}")
    p.drawString(120, height - 180, f"Total Purchases/Expenses: INR {total_purchases}")
    p.drawString(120, height - 200, f"Net Profit/Loss: INR {profit}")
    
    p.setFont("Helvetica-Bold", 14)
    p.drawString(100, height - 240, "Sales Details:")
    y = height - 260
    for sale in sales:
        p.setFont("Helvetica", 10)
        p.drawString(120, y, f"{sale.product.name} x {sale.quantity} = INR {sale.total_price}")
        y -= 15
        if y < 100:
            p.showPage()
            y = height - 100
            
    p.showPage()
    p.save()
    
    buffer.seek(0)
    return HttpResponse(buffer, content_type='application/pdf', 
                        headers={'Content-Disposition': f'attachment; filename="daily_report_{today}.pdf"'})

class DailyProductAnalysisView(LoginRequiredMixin, TemplateView):
    template_name = "core/daily_products.html"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        user = self.request.user
        
        # Filters
        date_range = self.request.GET.get('range', 'today')
        category = self.request.GET.get('category')
        search = self.request.GET.get('q')
        
        today = timezone.now().date()
        if date_range == 'week':
            start_date = today - timedelta(days=7)
        elif date_range == 'month':
            start_date = today - timedelta(days=30)
        else:
            start_date = today

        sales_qs = Sale.objects.filter(user=user, date__date__gte=start_date)
        products_qs = Product.objects.filter(user=user)

        if category:
            products_qs = products_qs.filter(category=category)
            sales_qs = sales_qs.filter(product__category=category)
        if search:
            products_qs = products_qs.filter(name__icontains=search)
            sales_qs = sales_qs.filter(product__name__icontains=search)

        # Performance Aggregation
        product_stats = []
        chart_labels = []
        chart_sales = []
        chart_profits = []
        
        for p in products_qs:
            p_sales = sales_qs.filter(product=p)
            sold = p_sales.aggregate(Sum('quantity'))['quantity__sum'] or 0
            rev = p_sales.aggregate(Sum('total_price'))['total_price__sum'] or 0
            cost = float(sold * p.cost_price)
            profit = float(rev) - cost
            
            stat = {
                "product": p,
                "sold": sold,
                "revenue": float(rev),
                "profit": profit,
                "stock": p.stock_quantity
            }
            product_stats.append(stat)
            
            if sold > 0:
                chart_labels.append(p.name)
                chart_sales.append(float(rev))
                chart_profits.append(profit)

        # Insights
        insights = []
        top_selling = sorted(product_stats, key=lambda x: x['sold'], reverse=True)[:5]
        low_performing = [p for p in product_stats if p['sold'] == 0]
        low_stock = [p for p in product_stats if p['stock'] < 10]

        if top_selling and top_selling[0]['sold'] > 0:
            insights.append(f"🚀 {top_selling[0]['product'].name} is your top seller in this period.")
        
        if low_stock:
            insights.append(f"⚠️ {len(low_stock)} products are low on stock and need attention.")
        
        if len(low_performing) > 0:
            insights.append(f"📉 {len(low_performing)} products had zero sales recently.")

        context.update({
            "product_stats": product_stats,
            "top_selling": top_selling,
            "low_performing": low_performing[:5],
            "low_stock": low_stock,
            "insights": insights,
            "categories": Product.objects.filter(user=user).values_list('category', flat=True).distinct(),
            "selected_range": date_range,
            "chart_labels": json.dumps(chart_labels),
            "chart_sales": json.dumps(chart_sales),
            "chart_profits": json.dumps(chart_profits),
        })
        return context
