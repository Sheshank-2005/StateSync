from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [("workspace", "0002_project_features")]

    operations = [
        migrations.AddField(
            model_name="projectversion",
            name="priority",
            field=models.CharField(
                choices=[("Low", "Low"), ("Medium", "Medium"), ("High", "High")],
                default="Medium", max_length=10,
            ),
        ),
        migrations.AddField(
            model_name="projectversion",
            name="due_date",
            field=models.DateField(blank=True, null=True),
        ),
    ]
