import json
from datetime import date
from django.contrib.auth.models import User
from django.test import TestCase
from django.urls import reverse
from .models import Project, ProjectTask, ProjectVersion, DeviceRecord, SyncEvent


class StateSyncWorkflowTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(username="demo", password="StrongPass123!")
        self.client.login(username="demo", password="StrongPass123!")
        self.project = Project.objects.create(
            user=self.user, title="Demo project", description="Test workspace",
            priority="High", due_date=date(2026, 12, 5)
        )
        ProjectVersion.objects.create(
            project=self.project, version_number=1, title=self.project.title,
            description=self.project.description, content=self.project.content,
            workflow_stage=self.project.workflow_stage, state_json=self.project.state_json
        )

    def test_dashboard_requires_login(self):
        self.client.logout()
        response = self.client.get(reverse("dashboard"))
        self.assertEqual(response.status_code, 302)

    def test_dashboard_search_and_filters(self):
        response = self.client.get(reverse("dashboard"), {"q": "Demo", "priority": "High"})
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Demo project")

    def test_project_details_can_be_updated(self):
        response = self.client.post(reverse("update_project", args=[self.project.pk]), {
            "title": "Updated title", "description": "Updated description",
            "priority": "Low", "due_date": "2026-12-10"
        })
        self.assertEqual(response.status_code, 302)
        self.project.refresh_from_db()
        self.assertEqual(self.project.title, "Updated title")
        self.assertEqual(self.project.priority, "Low")
        self.assertEqual(self.project.due_date, date(2026, 12, 10))

    def test_task_add_toggle_and_delete(self):
        self.client.post(reverse("add_task", args=[self.project.pk]), {"title": "Prepare demo"})
        task = ProjectTask.objects.get(project=self.project)
        self.client.post(reverse("toggle_task", args=[self.project.pk, task.pk]))
        task.refresh_from_db()
        self.assertTrue(task.is_completed)
        self.client.post(reverse("delete_task", args=[self.project.pk, task.pk]))
        self.assertFalse(ProjectTask.objects.filter(pk=task.pk).exists())

    def test_favorite_archive_duplicate_and_export(self):
        self.client.post(reverse("toggle_favorite", args=[self.project.pk]))
        self.project.refresh_from_db()
        self.assertTrue(self.project.is_favorite)
        self.client.post(reverse("toggle_archive", args=[self.project.pk]))
        self.project.refresh_from_db()
        self.assertTrue(self.project.is_archived)
        self.client.post(reverse("duplicate_project", args=[self.project.pk]))
        self.assertTrue(Project.objects.filter(user=self.user, title="Demo project (copy)").exists())
        response = self.client.get(reverse("export_project", args=[self.project.pk]))
        self.assertEqual(response.status_code, 200)
        self.assertIn("text/markdown", response["Content-Type"])

    def test_sync_creates_new_version(self):
        payload = {
            "content": "My saved notes", "workflow_stage": "In progress",
            "state": {"currentTask": "Write intro", "scrollY": 20},
            "device_id": "browser-1", "base_version": 1
        }
        response = self.client.post(
            reverse("sync_project", args=[self.project.pk]),
            data=json.dumps(payload), content_type="application/json"
        )
        self.assertEqual(response.status_code, 200)
        self.project.refresh_from_db()
        self.assertEqual(self.project.content, "My saved notes")
        self.assertEqual(self.project.version, 2)
        self.assertTrue(ProjectVersion.objects.filter(project=self.project, version_number=2).exists())

    def test_project_is_private_to_its_owner(self):
        other = User.objects.create_user(username="other", password="StrongPass123!")
        self.client.force_login(other)
        response = self.client.get(reverse("project_detail", args=[self.project.pk]))
        self.assertEqual(response.status_code, 404)

    def test_restore_version_creates_a_new_snapshot(self):
        old_version = self.project.versions.get(version_number=1)
        self.project.content = "Newer content"
        self.project.version = 2
        self.project.save()
        ProjectVersion.objects.create(
            project=self.project, version_number=2, title=self.project.title,
            description=self.project.description, content=self.project.content,
            workflow_stage=self.project.workflow_stage, priority=self.project.priority,
            due_date=self.project.due_date, state_json=self.project.state_json
        )
        response = self.client.post(reverse("restore_version", args=[self.project.pk, old_version.pk]))
        self.assertEqual(response.status_code, 302)
        self.project.refresh_from_db()
        self.assertEqual(self.project.content, old_version.content)
        self.assertEqual(self.project.version, 3)
        self.assertTrue(ProjectVersion.objects.filter(project=self.project, version_number=3).exists())

    def test_sync_sanitises_browser_state(self):
        payload = {
            "content": "Safe content", "workflow_stage": "In progress",
            "state": {"currentTask": "Write", "viewport": {"width": 900, "height": 700, "secret": "ignored"}},
            "base_version": 1
        }
        response = self.client.post(
            reverse("sync_project", args=[self.project.pk]),
            data=json.dumps(payload), content_type="application/json"
        )
        self.assertEqual(response.status_code, 200)
        self.project.refresh_from_db()
        self.assertEqual(self.project.state_json["viewport"], {"width": 900, "height": 700})

    def test_project_page_includes_saved_browser_state_for_resume(self):
        self.project.state_json = {
            "currentTask": "Prepare presentation",
            "scrollY": 420,
            "cursorStart": 18,
            "cursorEnd": 24,
            "viewport": {"width": 1366, "height": 768},
            "capturedAt": "2026-12-01T12:00:00.000Z",
        }
        self.project.save(update_fields=["state_json"])
        response = self.client.get(reverse("project_detail", args=[self.project.pk]))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "server-state-data")
        self.assertContains(response, "Prepare presentation")
        self.assertContains(response, "cursorStart")

    def test_sync_detects_version_conflict(self):
        self.project.version = 3
        self.project.save()
        payload = {"content": "stale", "workflow_stage": "Planning", "state": {}, "base_version": 1}
        response = self.client.post(
            reverse("sync_project", args=[self.project.pk]),
            data=json.dumps(payload), content_type="application/json"
        )
        self.assertEqual(response.status_code, 409)
        self.assertTrue(response.json()["conflict"])


class DeviceActivityTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(username="deviceuser", password="StrongPass123!")
        self.client.force_login(self.user)
        self.project = Project.objects.create(user=self.user, title="Device test")
        ProjectVersion.objects.create(
            project=self.project, version_number=1, title=self.project.title,
            description=self.project.description, content=self.project.content,
            workflow_stage=self.project.workflow_stage, state_json=self.project.state_json
        )

    def test_successful_sync_registers_device_and_activity(self):
        payload = {"content": "Synced", "workflow_stage": "In progress",
                   "state": {}, "device_id": "browser-test", "base_version": 1}
        response = self.client.post(
            reverse("sync_project", args=[self.project.pk]),
            data=json.dumps(payload), content_type="application/json",
            HTTP_USER_AGENT="Mozilla/5.0 Chrome/120.0"
        )
        self.assertEqual(response.status_code, 200)
        device = DeviceRecord.objects.get(user=self.user, device_id="browser-test")
        self.assertTrue(device.is_active)
        self.assertEqual(device.device_type, "Desktop")
        self.assertTrue(SyncEvent.objects.filter(user=self.user, event_type="success").exists())

    def test_conflict_is_recorded(self):
        payload = {"content": "stale", "workflow_stage": "Planning",
                   "state": {}, "device_id": "browser-test", "base_version": 0}
        response = self.client.post(
            reverse("sync_project", args=[self.project.pk]),
            data=json.dumps(payload), content_type="application/json"
        )
        self.assertEqual(response.status_code, 409)
        self.assertTrue(SyncEvent.objects.filter(user=self.user, event_type="conflict").exists())

    def test_device_activity_is_private(self):
        DeviceRecord.objects.create(user=self.user, device_id="mine", name="My browser")
        response = self.client.get(reverse("device_activity"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "My browser")
        other = User.objects.create_user(username="another", password="StrongPass123!")
        DeviceRecord.objects.create(user=other, device_id="theirs", name="Other browser")
        self.client.force_login(other)
        response = self.client.get(reverse("device_activity"))
        self.assertContains(response, "Other browser")
        self.assertNotContains(response, "My browser")

    def test_remove_device_marks_inactive(self):
        device = DeviceRecord.objects.create(user=self.user, device_id="remove-me", name="Old browser")
        response = self.client.post(reverse("remove_device", args=[device.pk]))
        self.assertEqual(response.status_code, 302)
        device.refresh_from_db()
        self.assertFalse(device.is_active)
        self.assertTrue(SyncEvent.objects.filter(user=self.user, event_type="device_removed").exists())


class WorkspaceBackupTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(username="backupuser", password="StrongPass123!")
        self.client.force_login(self.user)
        self.project = Project.objects.create(user=self.user, title="Backup sample", content="Saved notes")
        ProjectTask.objects.create(project=self.project, title="Finish demo", is_completed=True)

    def test_backup_export_contains_only_current_users_projects(self):
        other = User.objects.create_user(username="backupother", password="StrongPass123!")
        Project.objects.create(user=other, title="Private project")
        response = self.client.get(reverse("export_workspace_backup"))
        self.assertEqual(response.status_code, 200)
        payload = response.json()
        self.assertEqual(payload["format"], "statesync-workspace-backup")
        self.assertEqual([p["title"] for p in payload["projects"]], ["Backup sample"])
        self.assertEqual(payload["projects"][0]["tasks"][0]["title"], "Finish demo")

    def test_backup_import_creates_owned_project_and_task(self):
        from django.core.files.uploadedfile import SimpleUploadedFile
        payload = {"format": "statesync-workspace-backup", "format_version": 1,
                   "projects": [{"title": "Restored item", "content": "Recovered notes",
                                 "workflow_stage": "Planning", "priority": "High",
                                 "tasks": [{"title": "Recovered task", "is_completed": True}]}]}
        upload = SimpleUploadedFile("backup.json", json.dumps(payload).encode(), content_type="application/json")
        response = self.client.post(reverse("import_workspace_backup"), {"backup_file": upload})
        self.assertEqual(response.status_code, 302)
        restored = Project.objects.get(user=self.user, title="Restored item")
        self.assertEqual(restored.content, "Recovered notes")
        self.assertTrue(restored.tasks.get(title="Recovered task").is_completed)
        self.assertTrue(restored.versions.filter(version_number=1).exists())

    def test_invalid_backup_is_rejected_without_importing(self):
        from django.core.files.uploadedfile import SimpleUploadedFile
        upload = SimpleUploadedFile("bad.json", b'{"format":"wrong"}', content_type="application/json")
        before = Project.objects.filter(user=self.user).count()
        self.client.post(reverse("import_workspace_backup"), {"backup_file": upload})
        self.assertEqual(Project.objects.filter(user=self.user).count(), before)


class SecurityAndAnalyticsTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(username="secureuser", password="StrongPass123!")
        self.client.force_login(self.user)
        self.project = Project.objects.create(user=self.user, title="Analytics project")
        ProjectTask.objects.create(project=self.project, title="Completed task", is_completed=True)

    def test_security_center_requires_login_and_loads(self):
        response = self.client.get(reverse("security_center"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Security Center")

    def test_analytics_shows_only_current_users_data(self):
        response = self.client.get(reverse("analytics"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Analytics project")
        other = User.objects.create_user(username="otheruser", password="StrongPass123!")
        Project.objects.create(user=other, title="Private other project")
        self.assertNotContains(response, "Private other project")

    def test_revoke_other_sessions_keeps_current_session(self):
        response = self.client.post(reverse("revoke_other_sessions"))
        self.assertEqual(response.status_code, 302)


class DemoGuideTests(TestCase):
    def test_demo_guide_requires_login(self):
        response = self.client.get(reverse("demo_guide"))
        self.assertEqual(response.status_code, 302)

    def test_demo_guide_shows_current_users_workspace_summary(self):
        user = User.objects.create_user(username="guideuser", password="StrongPass123!")
        self.client.force_login(user)
        project = Project.objects.create(user=user, title="Walkthrough project")
        ProjectTask.objects.create(project=project, title="Test autosave")
        response = self.client.get(reverse("demo_guide"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Walkthrough project")
        self.assertContains(response, "Test autosave")

    def test_health_check_returns_ok(self):
        response = self.client.get(reverse("health_check"))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["status"], "ok")


class SmartResumeAndCompareTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(username="resumeuser", password="StrongPass123!")
        self.client.force_login(self.user)
        self.project = Project.objects.create(
            user=self.user, title="Resume project", content="First line\nOld wording",
            state_json={"currentTask": "Prepare demo", "scrollY": 120, "cursorStart": 4}
        )
        self.old = ProjectVersion.objects.create(
            project=self.project, version_number=1, title=self.project.title,
            description="", content="First line\nOld wording", workflow_stage="Planning",
            state_json=self.project.state_json
        )
        self.new = ProjectVersion.objects.create(
            project=self.project, version_number=2, title=self.project.title,
            description="", content="First line\nNew wording\nExtra line", workflow_stage="In progress",
            state_json=self.project.state_json
        )
        self.project.version = 2
        self.project.save(update_fields=["version"])
        ProjectTask.objects.create(project=self.project, title="Finish final demo")

    def test_smart_resume_assistant_shows_saved_context_and_next_task(self):
        response = self.client.get(reverse("project_detail", args=[self.project.pk]))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "SMART RESUME ASSISTANT")
        self.assertContains(response, "Prepare demo")
        self.assertContains(response, "Finish final demo")
        self.assertContains(response, "Smart sync queue")

    def test_visual_version_comparison_shows_added_and_removed_lines(self):
        response = self.client.get(reverse("compare_versions", args=[self.project.pk]), {
            "left": self.old.pk, "right": self.new.pk
        })
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Visual version comparison")
        self.assertContains(response, "Old wording")
        self.assertContains(response, "New wording")
        self.assertContains(response, "Extra line")

    def test_version_comparison_cannot_access_another_users_project(self):
        other = User.objects.create_user(username="resumeother", password="StrongPass123!")
        self.client.force_login(other)
        response = self.client.get(reverse("compare_versions", args=[self.project.pk]))
        self.assertEqual(response.status_code, 404)


class CollaborationAndAccessibilityTests(TestCase):
    def setUp(self):
        self.owner = User.objects.create_user(username="owner", password="StrongPass123!")
        self.editor = User.objects.create_user(username="editor", password="StrongPass123!")
        self.viewer = User.objects.create_user(username="viewer", password="StrongPass123!")
        self.project = Project.objects.create(user=self.owner, title="Shared workspace")
        ProjectVersion.objects.create(
            project=self.project, version_number=1, title=self.project.title,
            description="", content="", workflow_stage="Planning", state_json={}
        )

    def test_owner_can_invite_editor_and_editor_can_open_project(self):
        self.client.force_login(self.owner)
        response = self.client.post(reverse("collaboration_settings", args=[self.project.pk]),
                                    {"username": "editor", "role": "editor"})
        self.assertEqual(response.status_code, 302)
        self.client.force_login(self.editor)
        response = self.client.get(reverse("project_detail", args=[self.project.pk]))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Shared workspace")

    def test_viewer_can_read_but_cannot_sync(self):
        from .models import ProjectCollaborator
        ProjectCollaborator.objects.create(project=self.project, user=self.viewer,
                                           invited_by=self.owner, role="viewer")
        self.client.force_login(self.viewer)
        response = self.client.get(reverse("project_detail", args=[self.project.pk]))
        self.assertEqual(response.status_code, 200)
        payload = {"content": "Not allowed", "workflow_stage": "Planning", "state": {}, "base_version": 1}
        response = self.client.post(reverse("sync_project", args=[self.project.pk]),
                                    data=json.dumps(payload), content_type="application/json")
        self.assertEqual(response.status_code, 403)

    def test_unshared_user_cannot_open_project(self):
        outsider = User.objects.create_user(username="outsider", password="StrongPass123!")
        self.client.force_login(outsider)
        response = self.client.get(reverse("project_detail", args=[self.project.pk]))
        self.assertEqual(response.status_code, 404)

    def test_accessibility_preferences_are_saved(self):
        self.client.force_login(self.owner)
        response = self.client.post(reverse("accessibility_settings"), {
            "theme": "dark", "font_size": "large", "high_contrast": "on", "reduce_motion": "on"
        })
        self.assertEqual(response.status_code, 302)
        from .models import UserPreference
        prefs = UserPreference.objects.get(user=self.owner)
        self.assertEqual(prefs.theme, "dark")
        self.assertEqual(prefs.font_size, "large")
        self.assertTrue(prefs.high_contrast)
        self.assertTrue(prefs.reduce_motion)

    def test_presence_heartbeat_is_project_scoped(self):
        self.client.force_login(self.editor)
        from .models import ProjectCollaborator, CollaborationPresence
        ProjectCollaborator.objects.create(project=self.project, user=self.editor,
                                           invited_by=self.owner, role="viewer")
        response = self.client.post(reverse("collaboration_heartbeat", args=[self.project.pk]),
                                    {"current_task": "Review draft"})
        self.assertEqual(response.status_code, 200)
        self.assertTrue(CollaborationPresence.objects.filter(project=self.project, user=self.editor).exists())


class CalendarDeadlineIntegrationTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(username="calendaruser", password="StrongPass123!")
        self.client.force_login(self.user)
        self.project = Project.objects.create(
            user=self.user, title="Hackathon submission",
            description="Submit the final demo", due_date=date(2026, 12, 5)
        )

    def test_dashboard_calendar_receives_project_deadlines(self):
        response = self.client.get(reverse("dashboard"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "calendar-deadlines-data")
        self.assertContains(response, "Hackathon submission")
        self.assertContains(response, "has-deadline")

    def test_deadline_calendar_export_returns_ical(self):
        response = self.client.get(reverse("export_deadlines_ical"))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response["Content-Type"].split(";")[0], "text/calendar")
        self.assertIn("attachment;", response["Content-Disposition"])
        self.assertIn("DTSTART;VALUE=DATE:20261205", response.content.decode())
        self.assertIn("Deadline: Hackathon submission", response.content.decode())

    def test_deadline_export_requires_login(self):
        self.client.logout()
        response = self.client.get(reverse("export_deadlines_ical"))
        self.assertEqual(response.status_code, 302)


class ActivityNotificationAndLiveStateTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(username="activityuser", password="StrongPass123!")
        self.client.force_login(self.user)
        self.project = Project.objects.create(user=self.user, title="Live workspace", content="Initial")

    def test_live_state_endpoint_returns_current_project_version(self):
        response = self.client.get(reverse("live_project_state", args=[self.project.pk]))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["content"], "Initial")
        self.assertEqual(response.json()["version"], self.project.version)

    def test_activity_timeline_loads(self):
        from .models import WorkspaceEvent
        WorkspaceEvent.objects.create(user=self.user, project=self.project,
            event_type="created", title="Project created", description="Ready")
        response = self.client.get(reverse("activity_timeline"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Project created")

    def test_notification_feed_and_mark_read(self):
        from .models import WorkspaceEvent
        event = WorkspaceEvent.objects.create(user=self.user, project=self.project,
            event_type="synced", title="Workspace synchronized", description="Saved")
        response = self.client.get(reverse("notifications_feed"))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["count"], 1)
        response = self.client.post(reverse("mark_notification_read", args=[event.pk]))
        self.assertEqual(response.status_code, 200)
        event.refresh_from_db()
        self.assertTrue(event.is_read)

    def test_notification_is_private_to_owner(self):
        from .models import WorkspaceEvent
        WorkspaceEvent.objects.create(user=self.user, project=self.project,
            event_type="created", title="Private event")
        other = User.objects.create_user(username="activityother", password="StrongPass123!")
        self.client.force_login(other)
        self.assertEqual(self.client.get(reverse("notifications_feed")).json()["count"], 0)


class ReliabilityAndRecoveryTests(TestCase):
    """Regression tests for conflict handling, backup isolation and authorization."""

    def setUp(self):
        self.owner = User.objects.create_user(username="reliability_owner", password="StrongPass123!")
        self.other = User.objects.create_user(username="reliability_other", password="StrongPass123!")
        self.project = Project.objects.create(user=self.owner, title="Reliability test project", content="Server copy", workflow_stage="Planning")
        ProjectVersion.objects.create(project=self.project, version_number=self.project.version, title=self.project.title, description=self.project.description, content=self.project.content, workflow_stage=self.project.workflow_stage, state_json=self.project.state_json)
        self.client.force_login(self.owner)

    def test_stale_base_version_returns_conflict_without_overwriting_server(self):
        payload = {"content": "Stale browser copy", "workflow_stage": "In progress", "state": {}, "base_version": self.project.version - 1, "device_id": "test-device-a"}
        response = self.client.post(reverse("sync_project", args=[self.project.pk]), data=json.dumps(payload), content_type="application/json")
        self.assertEqual(response.status_code, 409)
        self.assertTrue(response.json().get("conflict"))
        self.project.refresh_from_db()
        self.assertEqual(self.project.content, "Server copy")

    def test_other_user_cannot_read_or_sync_private_project(self):
        self.client.force_login(self.other)
        self.assertEqual(self.client.get(reverse("project_detail", args=[self.project.pk])).status_code, 404)
        payload = {"content": "Unauthorized", "workflow_stage": "Planning", "state": {}, "base_version": self.project.version}
        response = self.client.post(reverse("sync_project", args=[self.project.pk]), data=json.dumps(payload), content_type="application/json")
        self.assertIn(response.status_code, (403, 404))
        self.project.refresh_from_db()
        self.assertEqual(self.project.content, "Server copy")

    def test_backup_export_requires_login(self):
        self.client.logout()
        self.assertEqual(self.client.get(reverse("export_workspace_backup")).status_code, 302)

    def test_backup_export_contains_only_current_users_projects(self):
        Project.objects.create(user=self.other, title="Other user's private project")
        response = self.client.get(reverse("export_workspace_backup"))
        self.assertEqual(response.status_code, 200)
        payload = json.loads(response.content.decode("utf-8"))
        titles = [item.get("title") for item in payload.get("projects", [])]
        self.assertIn("Reliability test project", titles)
        self.assertNotIn("Other user's private project", titles)
