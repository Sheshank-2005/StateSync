from django.contrib import admin
from .models import Project, ProjectVersion, ProjectTask

class ProjectVersionInline(admin.TabularInline):
    model = ProjectVersion
    extra = 0
    readonly_fields = ("version_number", "created_at")

class ProjectTaskInline(admin.TabularInline):
    model = ProjectTask
    extra = 0

@admin.register(Project)
class ProjectAdmin(admin.ModelAdmin):
    list_display = ("title", "user", "workflow_stage", "priority", "is_archived", "version", "updated_at")
    list_filter = ("workflow_stage", "priority", "is_archived", "is_favorite")
    search_fields = ("title", "user__username")
    inlines = [ProjectTaskInline, ProjectVersionInline]

admin.site.register(ProjectVersion)
admin.site.register(ProjectTask)
