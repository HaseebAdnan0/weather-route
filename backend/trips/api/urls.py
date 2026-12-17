from django.urls import path

from trips.api.views import HeatmapView, PlacesView, TripView

urlpatterns = [
    path("places/", PlacesView.as_view()),
    path("trips/", TripView.as_view()),
    path("heatmap/", HeatmapView.as_view()),
]
