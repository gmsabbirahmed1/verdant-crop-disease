from django.urls import path
from .views import DetectDiseaseView

urlpatterns = [
    path('detect/', DetectDiseaseView.as_view(), name='detect_disease'),
]
