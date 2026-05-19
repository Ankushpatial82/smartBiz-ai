from django.db import models
from django.contrib.auth.models import User

class FinancialForecast(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE)
    current_revenue = models.DecimalField(max_digits=12, decimal_places=2)
    current_expenses = models.DecimalField(max_digits=12, decimal_places=2)
    expected_growth_rate = models.DecimalField(max_digits=5, decimal_places=2, help_text="Percentage (e.g. 10.5)")
    months_to_forecast = models.IntegerField(default=6)
    forecast_data = models.JSONField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

class BusinessPlan(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE)
    business_idea = models.TextField()
    industry = models.CharField(max_length=255)
    target_market = models.CharField(max_length=255)
    executive_summary = models.TextField(blank=True)
    business_model = models.TextField(blank=True)
    marketing_strategy = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

class SentimentAnalysis(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE)
    customer_text = models.TextField()
    sentiment = models.CharField(max_length=50, blank=True)
    confidence_score = models.DecimalField(max_digits=5, decimal_places=2, null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
