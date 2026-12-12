from django.contrib import admin

from .models import Order, OrderItem, Product, Review


@admin.register(Product)
class ProductAdmin(admin.ModelAdmin):
    list_display = ('name', 'type', 'price', 'intensity', 'is_active')
    list_filter = ('type', 'is_active')
    list_editable = ('price', 'is_active')
    search_fields = ('name', 'slug', 'description')
    prepopulated_fields = {'slug': ('name',)}
    fieldsets = (
        (None, {'fields': ('name', 'slug', 'type', 'price', 'intensity', 'image', 'is_active')}),
        ('Описание', {'fields': ('description', 'ingredients', 'allergens', 'pairing')}),
        ('Легенда', {'fields': ('story_title', 'story')}),
    )


class OrderItemInline(admin.TabularInline):
    model = OrderItem
    extra = 0
    fields = ('product', 'quantity', 'price')
    autocomplete_fields = ('product',)


@admin.register(Order)
class OrderAdmin(admin.ModelAdmin):
    list_display = ('id', 'user', 'total', 'status', 'created_at')
    list_filter = ('status', 'created_at')
    list_editable = ('status',)
    search_fields = ('user__email', 'user__name', 'user__last_name')
    date_hierarchy = 'created_at'
    inlines = [OrderItemInline]


@admin.register(Review)
class ReviewAdmin(admin.ModelAdmin):
    list_display = ('topic', 'user', 'short_text', 'is_approved', 'created_at')
    list_filter = ('is_approved', 'topic')
    list_editable = ('is_approved',)
    search_fields = ('text', 'user__email', 'user__name')

    @admin.display(description='текст')
    def short_text(self, obj):
        return obj.text[:60] + ('…' if len(obj.text) > 60 else '')
