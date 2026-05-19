from rest_framework import serializers
from .models import FinancialForecast, BusinessPlan, SentimentAnalysis

class FinancialForecastSerializer(serializers.ModelSerializer):
    class Meta:
        model = FinancialForecast
        fields = '__all__'
        read_only_fields = ('user', 'forecast_data')

class BusinessPlanSerializer(serializers.ModelSerializer):
    class Meta:
        model = BusinessPlan
        fields = '__all__'
        read_only_fields = ('user', 'executive_summary', 'business_model', 'marketing_strategy')

class SentimentAnalysisSerializer(serializers.ModelSerializer):
    class Meta:
        model = SentimentAnalysis
        fields = '__all__'
        read_only_fields = ('user', 'sentiment', 'confidence_score')
