from django.urls import path

from . import views


urlpatterns = [
    path("dashboard/", views.dashboard),
    path("indexes/<str:symbol>/metrics/", views.index_metrics),
    path("indexes/<str:symbol>/constituents/", views.index_constituents),
    path("indexes/<str:symbol>/composition-changes/", views.composition_changes),
    path("stocks/<str:symbol>/", views.stock_detail),
    path("stocks/<str:symbol>/prices/", views.stock_prices),
    path("stocks/<str:symbol>/news/", views.stock_news),
    path("news/top/", views.top_news),
    path("watchlist/", views.watchlist),
]
