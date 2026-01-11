from django.contrib import admin

from .models import CartItem, Category, MenuItem, Order, OrderItem


admin.site.register(Category)
admin.site.register(MenuItem)
admin.site.register(CartItem)
admin.site.register(Order)
admin.site.register(OrderItem)

# Register your models here.
