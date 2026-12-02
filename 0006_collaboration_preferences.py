from django.conf import settings
from django.db import migrations, models
import django.db.models.deletion


class Migration(migrations.Migration):
    dependencies = [
        ("workspace", "0005_security_event"),
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]

    operations = [
        migrations.CreateModel(
            name="ProjectCollaborator",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("role", models.CharField(choices=[("viewer", "Can view"), ("editor", "Can edit")], default="viewer", max_length=10)),
                ("is_active", models.BooleanField(default=True)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("invited_by", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="project_invitations_sent", to=settings.AUTH_USER_MODEL)),
                ("project", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="collaborators", to="workspace.project")),
                ("user", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="shared_projects", to=settings.AUTH_USER_MODEL)),
            ],
            options={"ordering": ["created_at"]},
        ),
        migrations.AddConstraint(
            model_name="projectcollaborator",
            constraint=models.UniqueConstraint(fields=("project", "user"), name="unique_project_collaborator"),
        ),
        migrations.CreateModel(
            name="CollaborationPresence",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("last_seen", models.DateTimeField(auto_now=True)),
                ("current_task", models.CharField(blank=True, max_length=180)),
                ("project", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="presence", to="workspace.project")),
                ("user", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="workspace_presence", to=settings.AUTH_USER_MODEL)),
            ],
            options={"ordering": ["-last_seen"]},
        ),
        migrations.AddConstraint(
            model_name="collaborationpresence",
            constraint=models.UniqueConstraint(fields=("project", "user"), name="unique_project_presence"),
        ),
        migrations.CreateModel(
            name="UserPreference",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("theme", models.CharField(choices=[("light", "Light"), ("dark", "Dark")], default="light", max_length=10)),
                ("font_size", models.CharField(choices=[("normal", "Normal"), ("large", "Large"), ("xlarge", "Extra large")], default="normal", max_length=10)),
                ("high_contrast", models.BooleanField(default=False)),
                ("reduce_motion", models.BooleanField(default=False)),
                ("user", models.OneToOneField(on_delete=django.db.models.deletion.CASCADE, related_name="statesync_preferences", to=settings.AUTH_USER_MODEL)),
            ],
        ),
    ]
