from django.contrib.auth.models import Group, User
from django.db import transaction
from django.shortcuts import get_object_or_404
from django_filters.rest_framework import DjangoFilterBackend
from rest_framework import generics, status, viewsets
from rest_framework.filters import OrderingFilter, SearchFilter
from rest_framework.permissions import SAFE_METHODS, BasePermission, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from .models import CartItem, Category, MenuItem, Order, OrderItem
from .serializers import (
    CartItemSerializer,
    CategorySerializer,
    MenuItemSerializer,
    OrderSerializer,
    UserSerializer,
)


MANAGER_GROUP = 'Manager'
DELIVERY_CREW_GROUP = 'Delivery crew'


def _user_in_group(user: User, group_name: str) -> bool:
    if not user or not user.is_authenticated:
        return False
    return user.groups.filter(name=group_name).exists()


class IsManager(BasePermission):
    def has_permission(self, request, view):
        return _user_in_group(request.user, MANAGER_GROUP)


class IsDeliveryCrew(BasePermission):
    def has_permission(self, request, view):
        return _user_in_group(request.user, DELIVERY_CREW_GROUP)


class IsCustomer(BasePermission):
    def has_permission(self, request, view):
        if not request.user or not request.user.is_authenticated:
            return False
        return not (
            _user_in_group(request.user, MANAGER_GROUP)
            or _user_in_group(request.user, DELIVERY_CREW_GROUP)
        )


class ManagerWritePermission(BasePermission):
    def has_permission(self, request, view):
        if request.method in SAFE_METHODS:
            return True
        return _user_in_group(request.user, MANAGER_GROUP)


class CategoryViewSet(viewsets.ModelViewSet):
    queryset = Category.objects.all().order_by('title')
    serializer_class = CategorySerializer
    permission_classes = [ManagerWritePermission]
    filterset_fields = ['title']
    ordering_fields = ['id', 'title']
    search_fields = ['title']


class MenuItemViewSet(viewsets.ModelViewSet):
    queryset = MenuItem.objects.select_related('category').all().order_by('id')
    serializer_class = MenuItemSerializer
    permission_classes = [ManagerWritePermission]
    filterset_fields = ['category', 'featured']
    ordering_fields = ['id', 'price', 'title']
    search_fields = ['title']


class ManagerUsersView(APIView):
    permission_classes = [IsAuthenticated, IsManager]

    def get(self, request):
        group = Group.objects.get_or_create(name=MANAGER_GROUP)[0]
        return Response(UserSerializer(group.user_set.all(), many=True).data)

    def post(self, request):
        user_id = request.data.get('id')
        username = request.data.get('username')
        if not user_id and not username:
            return Response({'detail': 'id or username is required'}, status=status.HTTP_400_BAD_REQUEST)

        user = get_object_or_404(User, pk=user_id) if user_id else get_object_or_404(User, username=username)
        group = Group.objects.get_or_create(name=MANAGER_GROUP)[0]
        group.user_set.add(user)
        return Response({'detail': 'User added to Manager group'}, status=status.HTTP_201_CREATED)


class ManagerUserDetailView(APIView):
    permission_classes = [IsAuthenticated, IsManager]

    def delete(self, request, userId: int):
        user = get_object_or_404(User, pk=userId)
        group = Group.objects.get_or_create(name=MANAGER_GROUP)[0]
        group.user_set.remove(user)
        return Response({'detail': 'User removed from Manager group'})


class DeliveryCrewUsersView(APIView):
    permission_classes = [IsAuthenticated, IsManager]

    def get(self, request):
        group = Group.objects.get_or_create(name=DELIVERY_CREW_GROUP)[0]
        return Response(UserSerializer(group.user_set.all(), many=True).data)

    def post(self, request):
        user_id = request.data.get('id')
        username = request.data.get('username')
        if not user_id and not username:
            return Response({'detail': 'id or username is required'}, status=status.HTTP_400_BAD_REQUEST)

        user = get_object_or_404(User, pk=user_id) if user_id else get_object_or_404(User, username=username)
        group = Group.objects.get_or_create(name=DELIVERY_CREW_GROUP)[0]
        group.user_set.add(user)
        return Response({'detail': 'User added to Delivery crew group'}, status=status.HTTP_201_CREATED)


class DeliveryCrewUserDetailView(APIView):
    permission_classes = [IsAuthenticated, IsManager]

    def delete(self, request, userId: int):
        user = get_object_or_404(User, pk=userId)
        group = Group.objects.get_or_create(name=DELIVERY_CREW_GROUP)[0]
        group.user_set.remove(user)
        return Response({'detail': 'User removed from Delivery crew group'})


class CartMenuItemsView(generics.ListCreateAPIView):
    serializer_class = CartItemSerializer
    permission_classes = [IsAuthenticated, IsCustomer]

    def get_queryset(self):
        return CartItem.objects.select_related('menuitem').filter(user=self.request.user).order_by('id')

    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        if serializer.validated_data.get('quantity', 0) <= 0:
            return Response({'detail': 'quantity must be greater than 0'}, status=status.HTTP_400_BAD_REQUEST)

        cart_item, created = CartItem.objects.update_or_create(
            user=request.user,
            menuitem=serializer.validated_data['menuitem'],
            defaults={'quantity': serializer.validated_data['quantity']},
        )
        cart_item.save()
        out = self.get_serializer(cart_item)
        return Response(out.data, status=status.HTTP_201_CREATED if created else status.HTTP_200_OK)

    def delete(self, request, *args, **kwargs):
        CartItem.objects.filter(user=request.user).delete()
        return Response(status=status.HTTP_200_OK)


class OrdersView(generics.ListCreateAPIView):
    serializer_class = OrderSerializer
    permission_classes = [IsAuthenticated]
    filter_backends = [DjangoFilterBackend, OrderingFilter, SearchFilter]
    filterset_fields = ['status', 'delivery_crew', 'user', 'date']
    ordering_fields = ['id', 'total', 'date']
    search_fields = ['user__username']

    def get_queryset(self):
        if _user_in_group(self.request.user, MANAGER_GROUP):
            return Order.objects.all().prefetch_related('items').select_related('user', 'delivery_crew').order_by('-date', '-id')
        if _user_in_group(self.request.user, DELIVERY_CREW_GROUP):
            return Order.objects.filter(delivery_crew=self.request.user).prefetch_related('items').select_related('user', 'delivery_crew').order_by('-date', '-id')
        return Order.objects.filter(user=self.request.user).prefetch_related('items').select_related('user', 'delivery_crew').order_by('-date', '-id')

    @transaction.atomic
    def create(self, request, *args, **kwargs):
        if not IsCustomer().has_permission(request, self):
            return Response(status=status.HTTP_403_FORBIDDEN)

        cart_items = list(CartItem.objects.select_related('menuitem').filter(user=request.user))
        if not cart_items:
            return Response({'detail': 'Cart is empty'}, status=status.HTTP_400_BAD_REQUEST)

        order = Order.objects.create(user=request.user, status=False, total=0)

        total = 0
        for item in cart_items:
            order_item = OrderItem(
                order=order,
                menuitem=item.menuitem,
                quantity=item.quantity,
                unit_price=item.unit_price,
            )
            order_item.save()
            total += order_item.price

        order.total = total
        order.save()
        CartItem.objects.filter(user=request.user).delete()
        return Response(OrderSerializer(order).data, status=status.HTTP_201_CREATED)


class OrderDetailView(APIView):
    permission_classes = [IsAuthenticated]

    def _get_order(self, request, orderId: int) -> Order:
        order = get_object_or_404(Order.objects.prefetch_related('items').select_related('user', 'delivery_crew'), pk=orderId)

        if _user_in_group(request.user, MANAGER_GROUP):
            return order
        if _user_in_group(request.user, DELIVERY_CREW_GROUP):
            if order.delivery_crew_id != request.user.id:
                raise PermissionError
            return order
        if order.user_id != request.user.id:
            raise PermissionError
        return order

    def get(self, request, orderId: int):
        try:
            order = self._get_order(request, orderId)
        except PermissionError:
            return Response(status=status.HTTP_403_FORBIDDEN)
        return Response(OrderSerializer(order).data)

    def put(self, request, orderId: int):
        if _user_in_group(request.user, DELIVERY_CREW_GROUP):
            return Response(status=status.HTTP_403_FORBIDDEN)
        return self._update(request, orderId)

    def patch(self, request, orderId: int):
        return self._update(request, orderId)

    def _update(self, request, orderId: int):
        order = get_object_or_404(Order, pk=orderId)

        if _user_in_group(request.user, MANAGER_GROUP):
            delivery_crew_id = request.data.get('delivery_crew_id', None)
            if 'status' in request.data:
                try:
                    order.status = bool(int(request.data.get('status')))
                except (TypeError, ValueError):
                    return Response({'detail': 'status must be 0 or 1'}, status=status.HTTP_400_BAD_REQUEST)
            if delivery_crew_id is not None:
                if delivery_crew_id in ('', 0, '0'):
                    order.delivery_crew = None
                else:
                    crew = get_object_or_404(User, pk=delivery_crew_id)
                    if not _user_in_group(crew, DELIVERY_CREW_GROUP):
                        return Response({'detail': 'User is not in Delivery crew group'}, status=status.HTTP_400_BAD_REQUEST)
                    order.delivery_crew = crew
            order.save()
            return Response(OrderSerializer(order).data)

        if _user_in_group(request.user, DELIVERY_CREW_GROUP):
            if order.delivery_crew_id != request.user.id:
                return Response(status=status.HTTP_403_FORBIDDEN)
            if 'status' not in request.data:
                return Response({'detail': 'status is required'}, status=status.HTTP_400_BAD_REQUEST)
            try:
                order.status = bool(int(request.data.get('status')))
            except (TypeError, ValueError):
                return Response({'detail': 'status must be 0 or 1'}, status=status.HTTP_400_BAD_REQUEST)
            order.save()
            return Response(OrderSerializer(order).data)

        return Response(status=status.HTTP_403_FORBIDDEN)

    def delete(self, request, orderId: int):
        if not _user_in_group(request.user, MANAGER_GROUP):
            return Response(status=status.HTTP_403_FORBIDDEN)
        order = get_object_or_404(Order, pk=orderId)
        order.delete()
        return Response(status=status.HTTP_200_OK)
