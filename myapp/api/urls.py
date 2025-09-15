from django.urls import path
from .views import get_prediction

urlpatterns = [
    path('predict/', get_prediction, name='predict_stock_return'),
]