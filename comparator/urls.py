from django.urls import path
from .views import CompareView, DownloadView

app_name = 'comparator'

urlpatterns = [
    path('',          CompareView.as_view(),  name='index'),
    path('download/', DownloadView.as_view(), name='download'),
]
