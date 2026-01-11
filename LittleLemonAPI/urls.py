from django.urls import path
from rest_framework.routers import DefaultRouter

from .views import (
    CartMenuItemsView,
    CategoryViewSet,
    DeliveryCrewUserDetailView,
    DeliveryCrewUsersView,
    ManagerUserDetailView,
    ManagerUsersView,
    MenuItemViewSet,
    OrderDetailView,
    OrdersView,
)

router = DefaultRouter(trailing_slash=False)
router.register(r'categories', CategoryViewSet, basename='categories')
router.register(r'menu-items', MenuItemViewSet, basename='menu-items')

urlpatterns = [
    path('groups/manager/users', ManagerUsersView.as_view()),
    path('groups/manager/users/<int:userId>', ManagerUserDetailView.as_view()),
    path('groups/delivery-crew/users', DeliveryCrewUsersView.as_view()),
    path('groups/delivery-crew/users/<int:userId>', DeliveryCrewUserDetailView.as_view()),
    path('cart/menu-items', CartMenuItemsView.as_view()),
    path('orders', OrdersView.as_view()),
    path('orders/<int:orderId>', OrderDetailView.as_view()),
]

urlpatterns += router.urls
