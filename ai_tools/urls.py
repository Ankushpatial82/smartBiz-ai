from django.urls import path, include
from rest_framework.routers import DefaultRouter
from . import views

router = DefaultRouter()
router.register(r'forecasts', views.FinancialForecastViewSet, basename='forecast')
router.register(r'business-plans', views.BusinessPlanViewSet, basename='business-plan')
router.register(r'sentiments', views.SentimentAnalysisViewSet, basename='sentiment')

urlpatterns = [
    path('api/', include(router.urls)),
    path('', views.ai_tools_dashboard, name='ai_tools_dashboard'),
]
