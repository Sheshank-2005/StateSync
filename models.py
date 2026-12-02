from django.db import models
from django.contrib.auth.models import User


class Project(models.Model):
    PRIORITY_CHOICES = [("Low", "Low"), ("Medium", "Medium"), ("High", "High")]

    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name="projects")
    title = models.CharField(max_length=160)
    description = models.TextField(blank=True)
    content = models.TextField(blank=True)
    workflow_stage = models.CharField(max_length=80, default="Planning")
    priority = models.CharField(max_length=10, choices=PRIORITY_CHOICES, default="Medium")
    due_date = models.DateField(blank=True, null=True)
    is_favorite = models.BooleanField(default=False)
    is_archived = models.BooleanField(default=False)
    state_json = models.JSONField(default=dict, blank=True)
    version = models.PositiveIntegerField(default=1)
    device_id = models.CharField(max_length=120, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-is_favorite", "-updated_at"]

    def __str__(self):
        return self.title


class ProjectVersion(models.Model):
    project = models.ForeignKey(Project, on_delete=models.CASCADE, related_name="versions")
    version_number = models.PositiveIntegerField()
    title = models.CharField(max_length=160)
    description = models.TextField(blank=True)
    content = models.TextField(blank=True)
    workflow_stage = models.CharField(max_length=80)
    priority = models.CharField(max_length=10, choices=Project.PRIORITY_CHOICES, default="Medium")
    due_date = models.DateField(blank=True, null=True)
    state_json = models.JSONField(default=dict, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]
        unique_together = ("project", "version_number")

    def __str__(self):
        return f"{self.project.title} v{self.version_number}"


class ProjectTask(models.Model):
    project = models.ForeignKey(Project, on_delete=models.CASCADE, related_name="tasks")
    title = models.CharField(max_length=180)
    is_completed = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["is_completed", "created_at"]

    def __str__(self):
        return self.title


class DeviceRecord(models.Model):
    """A browser/device that has successfully contacted this user's workspace."""
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name="sync_devices")
    device_id = models.CharField(max_length=120)
    name = models.CharField(max_length=120, default="Unknown device")
    device_type = models.CharField(max_length=30, default="Desktop")
    user_agent = models.TextField(blank=True)
    first_seen = models.DateTimeField(auto_now_add=True)
    last_seen = models.DateTimeField(auto_now=True)
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ["-last_seen"]
        constraints = [
            models.UniqueConstraint(fields=["user", "device_id"], name="unique_user_sync_device")
        ]

    def __str__(self):
        return f"{self.name} ({self.user.username})"


class SyncEvent(models.Model):
    EVENT_CHOICES = [
        ("success", "Synchronization completed"),
        ("conflict", "Sync conflict detected"),
        ("device_removed", "Device removed"),
    ]
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name="sync_events")
    project = models.ForeignKey(Project, on_delete=models.SET_NULL, null=True, blank=True, related_name="sync_events")
    device = models.ForeignKey(DeviceRecord, on_delete=models.SET_NULL, null=True, blank=True, related_name="events")
    event_type = models.CharField(max_length=30, choices=EVENT_CHOICES)
    message = models.CharField(max_length=240)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.get_event_type_display()} · {self.user.username}"


class SecurityEvent(models.Model):
    EVENT_CHOICES = [("sessions_revoked", "Other sessions signed out")]
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name="security_events")
    event_type = models.CharField(max_length=40, choices=EVENT_CHOICES)
    message = models.CharField(max_length=240)
    created_at = models.DateTimeField(auto_now_add=True)
    class Meta:
        ordering = ["-created_at"]
    def __str__(self):
        return f"{self.get_event_type_display()} · {self.user.username}"



class ProjectCollaborator(models.Model):
    ROLE_CHOICES = [("viewer", "Can view"), ("editor", "Can edit")]
    project = models.ForeignKey(Project, on_delete=models.CASCADE, related_name="collaborators")
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name="shared_projects")
    invited_by = models.ForeignKey(User, on_delete=models.CASCADE, related_name="project_invitations_sent")
    role = models.CharField(max_length=10, choices=ROLE_CHOICES, default="viewer")
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["project", "user"], name="unique_project_collaborator")
        ]
        ordering = ["created_at"]

    def __str__(self):
        return f"{self.user.username} · {self.project.title} ({self.role})"


class CollaborationPresence(models.Model):
    project = models.ForeignKey(Project, on_delete=models.CASCADE, related_name="presence")
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name="workspace_presence")
    last_seen = models.DateTimeField(auto_now=True)
    current_task = models.CharField(max_length=180, blank=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["project", "user"], name="unique_project_presence")
        ]
        ordering = ["-last_seen"]


class UserPreference(models.Model):
    THEME_CHOICES = [("light", "Light"), ("dark", "Dark")]
    FONT_CHOICES = [("normal", "Normal"), ("large", "Large"), ("xlarge", "Extra large")]
    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name="statesync_preferences")
    theme = models.CharField(max_length=10, choices=THEME_CHOICES, default="light")
    font_size = models.CharField(max_length=10, choices=FONT_CHOICES, default="normal")
    high_contrast = models.BooleanField(default=False)
    reduce_motion = models.BooleanField(default=False)

    def __str__(self):
        return f"Preferences for {self.user.username}"


class WorkspaceEvent(models.Model):
    """Auditable project activity and user-facing notification."""
    EVENT_CHOICES = [
        ("created", "Project created"),
        ("updated", "Project updated"),
        ("synced", "Project synchronized"),
        ("restored", "Version restored"),
        ("shared", "Project shared"),
        ("deadline", "Deadline reminder"),
        ("conflict", "Sync conflict"),
    ]
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name="workspace_events")
    project = models.ForeignKey(Project, on_delete=models.CASCADE, null=True, blank=True, related_name="activity_events")
    event_type = models.CharField(max_length=20, choices=EVENT_CHOICES)
    title = models.CharField(max_length=160)
    description = models.CharField(max_length=300, blank=True)
    is_read = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.title} · {self.user.username}"
