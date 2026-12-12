from django import forms
from django.contrib import admin
from django.contrib.auth.models import Group, Permission
from django.core.exceptions import PermissionDenied
from django.db import transaction
from django.contrib.auth.admin import UserAdmin as BaseUserAdmin
from django.contrib.auth.forms import ReadOnlyPasswordHashField

from .models import User


class UserCreationAdminForm(forms.ModelForm):
    """Форма создания пользователя в админке (стандартная завязана на username)."""

    password1 = forms.CharField(label='Пароль', strip=False, widget=forms.PasswordInput)
    password2 = forms.CharField(label='Повтор пароля', strip=False, widget=forms.PasswordInput)

    class Meta:
        model = User
        fields = ('email', 'name', 'last_name')

    def clean_email(self):
        return self.cleaned_data['email'].strip().lower()

    def clean_password2(self):
        p1 = self.cleaned_data.get('password1')
        p2 = self.cleaned_data.get('password2')
        if p1 and p2 and p1 != p2:
            raise forms.ValidationError('Пароли не совпадают.')
        return p2

    def save(self, commit=True):
        user = super().save(commit=False)
        user.set_password(self.cleaned_data['password1'])
        if commit:
            user.save()
        return user


class UserChangeAdminForm(forms.ModelForm):
    password = ReadOnlyPasswordHashField(label='Пароль')

    class Meta:
        model = User
        fields = '__all__'


HELPER_GROUP = 'Организаторы ACC'


@admin.action(description='Назначить помощниками ACC', permissions=['change'])
@transaction.atomic
def grant_acc_helper(modeladmin, request, queryset):
    if not request.user.is_superuser:
        raise PermissionDenied
    group, _ = Group.objects.get_or_create(name=HELPER_GROUP)
    group.permissions.set(Permission.objects.filter(
        content_type__app_label='racing', codename='add_competition',
    ))
    for user in queryset.filter(is_superuser=False):
        user.groups.add(group)
        if not user.is_staff:
            User.objects.filter(pk=user.pk).update(is_staff=True)


@admin.action(description='Отозвать права помощника ACC', permissions=['change'])
@transaction.atomic
def revoke_acc_helper(modeladmin, request, queryset):
    if not request.user.is_superuser:
        raise PermissionDenied
    group = Group.objects.filter(name=HELPER_GROUP).first()
    if group is None:
        return
    for user in queryset.filter(groups=group):
        user.groups.remove(group)
        if not user.is_superuser and not user.groups.exists() and not user.user_permissions.exists():
            User.objects.filter(pk=user.pk).update(is_staff=False)


@admin.register(User)
class UserAdmin(BaseUserAdmin):
    form = UserChangeAdminForm
    add_form = UserCreationAdminForm
    actions = [grant_acc_helper, revoke_acc_helper]

    list_display = ('email', 'name', 'last_name', 'license_number', 'license_class', 'is_staff')
    list_filter = ('is_staff', 'is_superuser', 'is_active', 'license_class')
    search_fields = ('email', 'name', 'last_name', 'phone', 'license_number')
    ordering = ('email',)
    readonly_fields = ('license_number', 'last_login', 'created_at')
    filter_horizontal = ('groups', 'user_permissions')

    fieldsets = (
        (None, {'fields': ('email', 'password')}),
        ('Личные данные', {'fields': ('name', 'last_name', 'phone', 'birth_date', 'avatar')}),
        ('Гоночная лицензия', {'fields': ('license_class', 'license_number', 'license_expires_at')}),
        ('Права доступа', {'fields': ('is_active', 'is_staff', 'is_superuser', 'groups', 'user_permissions')}),
        ('Даты', {'fields': ('last_login', 'created_at')}),
    )
    add_fieldsets = (
        (None, {
            'classes': ('wide',),
            'fields': ('email', 'name', 'last_name', 'password1', 'password2'),
        }),
    )
