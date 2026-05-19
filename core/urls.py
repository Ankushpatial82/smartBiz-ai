from django.urls import path
from . import views

urlpatterns = [
    # Auth
    path("login/", views.login_view, name="login"),
    path("logout/", views.logout_view, name="logout"),
    path("signup/", views.signup, name="signup"),

    # Landing & Dashboard
    path("", views.landing_page, name="landing_page"),
    path("dashboard/", views.dashboard, name="dashboard"),

    # Categories
    path("categories/", views.category_list, name="category_list"),
    path("categories/add/", views.add_category, name="add_category"),
    path("categories/<int:pk>/edit/", views.edit_category, name="edit_category"),
    path("categories/<int:pk>/delete/", views.delete_category, name="delete_category"),

    # Transactions
    path("transactions/", views.transaction_list, name="transaction_list"),
    path("transactions/add/", views.add_transaction, name="add_transaction"),

    # Budgets
    path("budgets/", views.budget_list, name="budget_list"),
    path("budgets/add/", views.add_budget, name="add_budget"),

    # Recurring
    path("recurring/", views.recurring_list, name="recurring_list"),
    path("recurring/add/", views.add_recurring, name="add_recurring"),

    # Invoices
    path("invoices/", views.invoice_list, name="invoice_list"),
    path("invoices/add/", views.add_invoice, name="add_invoice"),

    # Export
    path("export/json/", views.export_json, name="export_json"),
    path("import/json/", views.import_json, name="import_json"),
    
    # API endpoints
    # API endpoints
    path("api/suggest-category/", views.api_suggest_category, name="api_suggest_category"),

    # Shopkeeper Features (CBVs)
    path("products/", views.ProductListView.as_view(), name="product_list"),
    path("products/add/", views.ProductCreateView.as_view(), name="add_product"),
    path("products/bulk-upload/", views.BulkProductUploadView.as_view(), name="bulk_upload"),
    path("products/load-defaults/", views.DefaultProductLoaderView.as_view(), name="load_defaults"),
    path("products/<int:pk>/edit/", views.ProductUpdateView.as_view(), name="edit_product"),
    path("products/<int:pk>/delete/", views.ProductDeleteView.as_view(), name="delete_product"),

    # Sales
    path("sales/", views.SaleListView.as_view(), name="sale_list"),
    path("sales/add/", views.SaleCreateView.as_view(), name="add_sale"),
    path("sales/<int:pk>/invoice/", views.sale_invoice, name="sale_invoice"),
    path("sales/<int:pk>/invoice/download/", views.download_invoice_pdf, name="download_invoice_pdf"),

    # Purchases
    path("purchases/", views.PurchaseListView.as_view(), name="purchase_list"),
    path("purchases/add/", views.PurchaseCreateView.as_view(), name="add_purchase"),

    # Reports
    path("daily-report/", views.DailyReportView.as_view(), name="daily_report"),
    path("daily-report/download/", views.download_daily_report_pdf, name="download_daily_report_pdf"),
    path("daily-products/", views.DailyProductAnalysisView.as_view(), name="daily_products"),

    # POS
    path("pos/", views.POSBillingView.as_view(), name="pos_billing"),

    # CRM
    path("customers/", views.CustomerListView.as_view(), name="customer_list"),
    path("customers/add/", views.CustomerCreateView.as_view(), name="add_customer"),
    path("customers/<int:pk>/", views.CustomerDetailView.as_view(), name="customer_detail"),
]
