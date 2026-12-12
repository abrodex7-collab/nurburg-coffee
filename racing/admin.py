import subprocess
from django import forms
from django.contrib import admin, messages
from django.core.exceptions import PermissionDenied, ValidationError
from django.shortcuts import get_object_or_404, redirect
from django.template.response import TemplateResponse
from django.urls import path, reverse
from django.utils.html import format_html
from django.views.decorators.http import require_POST

from .acc_server import launch_competition, stop_server
from .models import Competition
from .results import finalize, import_report


class ImportForm(forms.Form):
    filename = forms.CharField(label='Имя файла из results', max_length=255)
    starts_at = forms.DateTimeField(label='Начало игровой сессии')


@admin.register(Competition)
class CompetitionAdmin(admin.ModelAdmin):
    list_display = ('title', 'mode', 'track', 'starts_at', 'ends_at', 'finalized_at', 'hidden')
    list_filter = ('hidden', 'mode')
    actions = ('hide_events', 'restore_events')
    readonly_fields = ('finalized_at', 'acc_start_control', 'hidden')
    change_form_template = 'admin/racing/competition/change_form.html'

    @admin.action(description='Скрыть выбранные соревнования с сайта')
    def hide_events(self, request, queryset):
        if not request.user.is_superuser:
            raise PermissionDenied
        count = queryset.filter(hidden=False).update(hidden=True)
        self.message_user(request, f'Скрыто соревнований: {count}.')

    @admin.action(description='Вернуть выбранные соревнования на сайт')
    def restore_events(self, request, queryset):
        if not request.user.is_superuser:
            raise PermissionDenied
        count = queryset.filter(hidden=True).update(hidden=False)
        self.message_user(request, f'Возвращено соревнований: {count}.')

    @admin.display(description='Игровой сервер ACC')
    def acc_start_control(self, obj):
        if not obj or not obj.pk:
            return 'Сначала сохрани соревнование.'
        url = reverse('admin:racing_acc_launch', args=[obj.pk])
        return format_html('<a href="{}">Управление сервером ACC</a>', url)

    def get_readonly_fields(self, request, obj=None):
        if obj and obj.sessionreport_set.exists():
            return (*self.readonly_fields, 'mode', 'track', 'car_group', 'car_model')
        return self.readonly_fields

    def has_change_permission(self, request, obj=None):
        return super().has_change_permission(request, obj) and (obj is None or not obj.finalized_at)

    def get_urls(self):
        return [
            path('<int:pk>/launch/', self.admin_site.admin_view(self.acc_launch), name='racing_acc_launch'),
            path('<int:pk>/stop/', self.admin_site.admin_view(require_POST(self.acc_stop)),
                 name='racing_acc_stop'),
            *self.result_urls(),
        ]

    def acc_launch(self, request, pk):
        if not request.user.is_superuser:
            raise PermissionDenied
        competition = get_object_or_404(Competition, pk=pk)
        if request.method == 'POST':
            try:
                pid = launch_competition(competition)
            except ValidationError as exc:
                messages.error(request, ' '.join(exc.messages))
            except (OSError, ValueError, subprocess.SubprocessError):
                messages.error(request, 'Не удалось запустить ACC. Проверь доступ к папке сервера и его конфигурацию.')
            else:
                messages.success(request, f'ACC запущен (PID {pid}).')
            return redirect('admin:racing_acc_launch', pk)
        return TemplateResponse(request, 'admin/racing/launch.html', {
            **self.admin_site.each_context(request), 'title': 'Запуск ACC',
            'competition': competition,
        })

    def acc_stop(self, request, pk):
        if not request.user.is_superuser:
            raise PermissionDenied
        get_object_or_404(Competition, pk=pk)
        if request.POST.get('confirm_stop') != 'yes':
            messages.error(request, 'Подтверди остановку игрового сервера.')
        else:
            try:
                stopped = stop_server()
            except ValidationError as exc:
                messages.error(request, ' '.join(exc.messages))
            except (OSError, subprocess.SubprocessError):
                messages.error(request, 'Не удалось остановить ACC. Проверь права процесса Django.')
            else:
                if stopped:
                    messages.success(request, 'Игровой сервер ACC остановлен.')
                else:
                    messages.info(request, 'Игровой сервер ACC уже выключен.')
        return redirect('admin:racing_acc_launch', pk)

    def result_urls(self):
        return [path('<int:pk>/results/', self.admin_site.admin_view(self.results),
                     name='racing_competition_results'), *super().get_urls()]

    def results(self, request, pk):
        if not request.user.is_superuser:
            raise PermissionDenied
        competition = get_object_or_404(Competition, pk=pk)
        form = ImportForm(request.POST if request.method == 'POST' else None)
        if request.method == 'POST':
            try:
                if request.POST.get('action') == 'finalize':
                    finalize(pk)
                    messages.success(request, 'Итоги зафиксированы.')
                    return redirect('admin:racing_competition_change', pk)
                if form.is_valid():
                    _, count = import_report(pk, **form.cleaned_data)
                    messages.success(request, f'Новых кругов импортировано: {count}.')
                    return redirect('admin:racing_competition_results', pk)
            except (ValidationError, ValueError) as exc:
                form.add_error(None, exc)
        return TemplateResponse(request, 'admin/racing/results.html', {
            **self.admin_site.each_context(request), 'title': f'Отчёты ACC — {competition}',
            'competition': competition, 'form': form,
            'reports': competition.sessionreport_set.defer('payload').order_by('ends_at'),
        })
