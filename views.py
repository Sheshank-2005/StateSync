import json
import difflib
from datetime import timedelta
from django.contrib import messages
from django.contrib.auth import login
from django.contrib.sessions.models import Session
from django.contrib.auth.decorators import login_required
from django.db import transaction
from django.db.models import Q, Count
from django.http import JsonResponse, HttpResponse
from django.shortcuts import render, redirect, get_object_or_404
from django.views.decorators.http import require_POST
from django.utils import timezone
from django.utils.text import slugify
from .forms import RegisterForm, ProjectForm
from .models import Project, ProjectVersion, ProjectTask, DeviceRecord, SyncEvent, SecurityEvent, ProjectCollaborator, CollaborationPresence, UserPreference, WorkspaceEvent

STAGES = ["Planning", "In progress", "Review", "Completed"]


def accessible_project(request, pk, edit=False):
    project = get_object_or_404(
        Project.objects.filter(
            Q(user=request.user) |
            Q(collaborators__user=request.user, collaborators__is_active=True)
        ).distinct(), pk=pk
    )
    if edit and project.user_id != request.user.id:
        allowed = ProjectCollaborator.objects.filter(
            project=project, user=request.user, is_active=True, role="editor"
        ).exists()
        if not allowed:
            from django.core.exceptions import PermissionDenied
            raise PermissionDenied("You have view-only access to this project.")
    return project


def home(request):
    if request.user.is_authenticated:
        return redirect("dashboard")
    return render(request, "workspace/home.html")


def register(request):
    if request.user.is_authenticated:
        return redirect("dashboard")
    form = RegisterForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        user = form.save()
        login(request, user)
        messages.success(request, "Your StateSync account is ready.")
        return redirect("dashboard")
    return render(request, "registration/register.html", {"form": form})


def seed_demo_projects(user):
    """Create the six requested portfolio/demo projects for this account only, once."""
    samples = [
        ("StateSync Web App", "Cross-device project state reconstruction.", "In progress", "High", "2026-12-10", 25, 18),
        ("Smart Grocery App", "Android app for grocery management.", "In progress", "Medium", "2026-12-20", 24, 14),
        ("ESP32 Robotic Car", "IoT-based autonomous car with obstacle avoidance.", "Completed", "High", "2026-11-28", 20, 20),
        ("AWS Cloud Setup", "Cloud deployment and service integration.", "In progress", "Medium", "2026-12-15", 22, 9),
        ("Student Wellness Agent", "AI agent for student mental wellness support.", "Completed", "Medium", "2026-11-18", 16, 16),
        ("Royal Thread Website", "E-commerce website for fashion and accessories.", "Review", "High", "2026-11-30", 20, 7),
    ]
    task_titles = [
        ["Plan dashboard layout", "Build project cards", "Implement autosave", "Test cross-device sync"],
        ["Design product catalogue", "Build cart screen", "Connect database", "Test checkout flow"],
        ["Connect ESP32 sensors", "Configure motor control", "Implement obstacle avoidance", "Test robotic car"],
        ["Create AWS account setup", "Configure cloud services", "Deploy application", "Verify deployment"],
        ["Define agent workflow", "Build support interface", "Test conversations", "Document project"],
        ["Design landing page", "Create product listings", "Build cart", "Polish responsive layout"],
    ]
    from datetime import date
    for data, titles in zip(samples, task_titles):
        title, desc, stage, priority, due, total, done = data
        if Project.objects.filter(user=user, title=title).exists():
            continue
        project = Project.objects.create(user=user, title=title, description=desc,
            workflow_stage=stage, priority=priority, due_date=date.fromisoformat(due),
            content=f"{title}\n\n{desc}\n\nProject workspace notes go here.")
        tasks=[]
        for i in range(total):
            task_title = titles[i % len(titles)]
            tasks.append(ProjectTask(project=project, title=f"{task_title} · {i+1}", is_completed=i < done))
        ProjectTask.objects.bulk_create(tasks)
        ProjectVersion.objects.create(project=project, version_number=project.version,
            title=project.title, description=project.description, content=project.content,
            workflow_stage=project.workflow_stage, priority=project.priority,
            due_date=project.due_date, state_json=project.state_json)


@login_required
def dashboard(request):
    seed_demo_projects(request.user)
    show_archived = request.GET.get("archived") == "1"
    projects = Project.objects.filter(
        Q(user=request.user) |
        Q(collaborators__user=request.user, collaborators__is_active=True),
        is_archived=show_archived
    ).distinct()
    query = request.GET.get("q", "").strip()
    priority = request.GET.get("priority", "")
    stage = request.GET.get("stage", "")
    if query:
        projects = projects.filter(Q(title__icontains=query) | Q(description__icontains=query))
    if priority in {"Low", "Medium", "High"}:
        projects = projects.filter(priority=priority)
    if stage in STAGES:
        projects = projects.filter(workflow_stage=stage)
    today = timezone.localdate()
    active_base = Project.objects.filter(user=request.user, is_archived=False)
    projects = projects.annotate(
        task_total=Count("tasks"),
        task_done=Count("tasks", filter=Q(tasks__is_completed=True)),
    )
    calendar_projects = Project.objects.filter(
        Q(user=request.user) | Q(collaborators__user=request.user, collaborators__is_active=True),
        is_archived=False, due_date__isnull=False
    ).distinct().order_by("due_date", "title")
    calendar_deadlines = [
        {"date": item.due_date.isoformat(), "title": item.title,
         "url": f"/projects/{item.pk}/", "stage": item.workflow_stage}
        for item in calendar_projects
    ]
    context = {
        "calendar_deadlines": calendar_deadlines,
        "projects": projects.distinct(), "query": query, "priority_filter": priority,
        "stage_filter": stage, "show_archived": show_archived,
        "total_projects": active_base.count(),
        "in_progress_projects": active_base.filter(workflow_stage="In progress").count(),
        "completed_projects": active_base.filter(workflow_stage="Completed").count(),
        "at_risk_projects": active_base.filter(due_date__lt=today).exclude(workflow_stage="Completed").count(),
        "open_tasks": ProjectTask.objects.filter(project__user=request.user, project__is_archived=False, is_completed=False).count(),
        "stages": STAGES,
        "recent_projects": active_base.order_by("-updated_at")[:4],
        "all_progress": round((ProjectTask.objects.filter(project__user=request.user, project__is_archived=False, is_completed=True).count() * 100) / max(ProjectTask.objects.filter(project__user=request.user, project__is_archived=False).count(), 1)),
    }
    return render(request, "workspace/dashboard.html", context)


@login_required
def export_deadlines_ical(request):
    """Download the signed-in user's project deadlines as an iCalendar file."""
    from datetime import timezone as dt_timezone

    projects = Project.objects.filter(
        Q(user=request.user) | Q(collaborators__user=request.user, collaborators__is_active=True),
        is_archived=False, due_date__isnull=False
    ).distinct().order_by("due_date", "title")

    def escape_ical(value):
        return str(value).replace("\\\\", "\\\\\\\\").replace(";", "\\\\;").replace(",", "\\\\,").replace("\\n", "\\\\n")

    lines = ["BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//StateSync//Project Deadlines//EN",
             "CALSCALE:GREGORIAN", "METHOD:PUBLISH"]
    stamp = timezone.now().astimezone(dt_timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    for project in projects:
        day = project.due_date.strftime("%Y%m%d")
        lines.extend([
            "BEGIN:VEVENT", f"UID:statesync-project-{project.pk}@statesync",
            f"DTSTAMP:{stamp}", f"DTSTART;VALUE=DATE:{day}",
            f"SUMMARY:{escape_ical('Deadline: ' + project.title)}",
            f"DESCRIPTION:{escape_ical(project.description or project.workflow_stage)}",
            f"URL:{request.build_absolute_uri(f'/projects/{project.pk}/')}", "END:VEVENT",
        ])
    lines.append("END:VCALENDAR")
    response = HttpResponse("\\r\\n".join(lines) + "\\r\\n", content_type="text/calendar; charset=utf-8")
    response["Content-Disposition"] = 'attachment; filename="statesync-deadlines.ics"'
    return response


@login_required
def create_project(request):
    form = ProjectForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        project = form.save(commit=False)
        project.user = request.user
        project.save()
        ProjectVersion.objects.create(
            project=project, version_number=project.version, title=project.title,
            description=project.description, content=project.content,
            workflow_stage=project.workflow_stage, priority=project.priority,
            due_date=project.due_date, state_json=project.state_json
        )
        WorkspaceEvent.objects.create(user=request.user, project=project, event_type="created",
            title="Project created", description=f"{project.title} is ready to work on.")
        messages.success(request, "Project created. Your workspace is ready.")
        return redirect("project_detail", pk=project.pk)
    return render(request, "workspace/project_form.html", {"form": form})


@login_required
@require_POST
def update_project(request, pk):
    project = accessible_project(request, pk, edit=True)
    form = ProjectForm(request.POST, instance=project)
    if form.is_valid():
        with transaction.atomic():
            project = form.save(commit=False)
            project.version += 1
            project.save()
            ProjectVersion.objects.create(
                project=project, version_number=project.version, title=project.title,
                description=project.description, content=project.content,
                workflow_stage=project.workflow_stage, priority=project.priority,
                due_date=project.due_date, state_json=project.state_json
            )
        WorkspaceEvent.objects.create(user=request.user, project=project, event_type="updated",
            title="Project details updated", description=f"{project.title} details were updated.")
        messages.success(request, "Project details updated and saved to version history.")
    else:
        messages.error(request, "Please correct the project details and try again.")
    return redirect("project_detail", pk=pk)


@login_required
def project_detail(request, pk):
    project = accessible_project(request, pk)
    tasks = project.tasks.all()
    task_total = tasks.count()
    task_done = tasks.filter(is_completed=True).count()
    next_task = tasks.filter(is_completed=False).first()
    latest_version = project.versions.first()
    state = project.state_json if isinstance(project.state_json, dict) else {}
    resume_hint = state.get("currentTask") or (next_task.title if next_task else "Review your project notes")
    return render(request, "workspace/project_detail.html", {
        "project": project, "stages": STAGES, "history_count": project.versions.count(),
        "tasks": tasks, "task_total": task_total, "task_done": task_done,
        "task_percent": round(task_done * 100 / task_total) if task_total else 0,
        "open_task_count": task_total - task_done,
        "can_edit": project.user_id == request.user.id or ProjectCollaborator.objects.filter(project=project, user=request.user, is_active=True, role="editor").exists(),
        "can_manage_collaborators": project.user_id == request.user.id,
        "collaborators": project.collaborators.filter(is_active=True).select_related("user"),
        "next_task": next_task, "resume_hint": resume_hint,
        "latest_version": latest_version,
    })


@login_required
def project_history(request, pk):
    project = accessible_project(request, pk)
    versions = project.versions.all()[:50]
    return render(request, "workspace/history.html", {"project": project, "versions": versions})


@login_required
def compare_versions(request, pk):
    project = accessible_project(request, pk)
    versions = list(project.versions.all()[:100])
    if len(versions) < 2:
        messages.info(request, "Save at least two versions before comparing changes.")
        return redirect("project_history", pk=pk)
    left_id, right_id = request.GET.get("left"), request.GET.get("right")
    try:
        left = get_object_or_404(ProjectVersion, pk=int(left_id), project=project) if left_id else versions[1]
        right = get_object_or_404(ProjectVersion, pk=int(right_id), project=project) if right_id else versions[0]
    except (TypeError, ValueError):
        messages.error(request, "Choose two valid versions to compare.")
        return redirect("project_history", pk=pk)
    if left.pk == right.pk:
        messages.error(request, "Choose two different versions.")
        return redirect("project_history", pk=pk)
    old_lines, new_lines = (left.content or "").splitlines(), (right.content or "").splitlines()
    matcher = difflib.SequenceMatcher(a=old_lines, b=new_lines)
    rows, left_no, right_no = [], 1, 1
    for tag, i1, i2, j1, j2 in matcher.get_opcodes():
        old_chunk, new_chunk = old_lines[i1:i2], new_lines[j1:j2]
        if tag == "equal":
            for old_line, new_line in zip(old_chunk, new_chunk):
                rows.append({"kind":"same", "left":old_line, "right":new_line, "left_no":left_no, "right_no":right_no})
                left_no += 1; right_no += 1
        elif tag == "replace":
            for index in range(max(len(old_chunk), len(new_chunk))):
                has_old, has_new = index < len(old_chunk), index < len(new_chunk)
                rows.append({"kind":"changed", "left":old_chunk[index] if has_old else "", "right":new_chunk[index] if has_new else "", "left_no":left_no if has_old else "", "right_no":right_no if has_new else ""})
                if has_old: left_no += 1
                if has_new: right_no += 1
        elif tag == "delete":
            for line in old_chunk:
                rows.append({"kind":"removed", "left":line, "right":"", "left_no":left_no, "right_no":""}); left_no += 1
        elif tag == "insert":
            for line in new_chunk:
                rows.append({"kind":"added", "left":"", "right":line, "left_no":"", "right_no":right_no}); right_no += 1
    return render(request, "workspace/compare_versions.html", {
        "project":project, "versions":versions, "left":left, "right":right, "diff_rows":rows,
        "added_count":sum(r["kind"] == "added" for r in rows),
        "removed_count":sum(r["kind"] == "removed" for r in rows),
        "changed_count":sum(r["kind"] == "changed" for r in rows),
    })


@login_required
@require_POST
def restore_version(request, pk, version_id):
    project = accessible_project(request, pk, edit=True)
    version = get_object_or_404(ProjectVersion, pk=version_id, project=project)
    with transaction.atomic():
        project.title = version.title
        project.description = version.description
        project.content = version.content
        project.workflow_stage = version.workflow_stage
        project.priority = version.priority
        project.due_date = version.due_date
        project.state_json = version.state_json
        project.version += 1
        project.save()
        ProjectVersion.objects.create(
            project=project, version_number=project.version, title=project.title,
            description=project.description, content=project.content,
            workflow_stage=project.workflow_stage, priority=project.priority,
            due_date=project.due_date, state_json=project.state_json
        )
    messages.success(request, f"Restored project content from version {version.version_number}.")
    return redirect("project_detail", pk=project.pk)




def describe_device(user_agent):
    ua = (user_agent or "").lower()
    kind = "Tablet" if ("ipad" in ua or "tablet" in ua) else ("Mobile" if any(x in ua for x in ["iphone", "android", "mobile"]) else "Desktop")
    if "edg/" in ua: browser = "Microsoft Edge"
    elif "chrome/" in ua: browser = "Chrome"
    elif "firefox/" in ua: browser = "Firefox"
    elif "safari/" in ua: browser = "Safari"
    else: browser = "Browser"
    return f"{browser} · {kind}", kind


@login_required
def device_activity(request):
    devices = DeviceRecord.objects.filter(user=request.user, is_active=True)
    events = SyncEvent.objects.filter(user=request.user).select_related("project", "device")[:100]
    return render(request, "workspace/device_activity.html", {
        "devices": devices, "events": events, "active_device_count": devices.count(),
    })


@login_required
@require_POST
def remove_device(request, device_pk):
    device = get_object_or_404(DeviceRecord, pk=device_pk, user=request.user)
    device.is_active = False
    device.save(update_fields=["is_active"])
    SyncEvent.objects.create(user=request.user, device=device, event_type="device_removed",
                             message=f"Removed remembered device: {device.name}")
    messages.success(request, f"{device.name} was removed from remembered devices.")
    return redirect("device_activity")


@login_required
@require_POST
def sync_project(request, pk):
    try:
        payload = json.loads(request.body.decode("utf-8"))
    except (json.JSONDecodeError, UnicodeDecodeError):
        return JsonResponse({"ok": False, "error": "Invalid JSON request."}, status=400)

    content = str(payload.get("content", ""))[:200000]
    stage = str(payload.get("workflow_stage", "Planning"))[:80]
    if stage not in STAGES:
        stage = "Planning"
    state = payload.get("state", {})
    if not isinstance(state, dict):
        state = {}
    def safe_int(value, default=0, maximum=10000000):
        try:
            return max(0, min(int(value), maximum))
        except (TypeError, ValueError):
            return default
    viewport = state.get("viewport", {}) if isinstance(state.get("viewport", {}), dict) else {}
    state = {
        "currentTask": str(state.get("currentTask", ""))[:300],
        "scrollY": safe_int(state.get("scrollY", 0)),
        "cursorStart": safe_int(state.get("cursorStart", 0), maximum=len(content)),
        "cursorEnd": safe_int(state.get("cursorEnd", 0), maximum=len(content)),
        "viewport": {
            "width": safe_int(viewport.get("width", 0), maximum=20000),
            "height": safe_int(viewport.get("height", 0), maximum=20000),
        },
        "capturedAt": str(state.get("capturedAt", ""))[:50],
    }
    device_id = str(payload.get("device_id", ""))[:120]
    base_version = payload.get("base_version")
    device = None
    if device_id:
        device_name, device_type = describe_device(request.META.get("HTTP_USER_AGENT", ""))
        device, _ = DeviceRecord.objects.update_or_create(
            user=request.user, device_id=device_id,
            defaults={
                "name": device_name, "device_type": device_type,
                "user_agent": request.META.get("HTTP_USER_AGENT", "")[:1000],
                "is_active": True,
            },
        )

    with transaction.atomic():
        project = accessible_project(request, pk, edit=True)
        project = Project.objects.select_for_update().get(pk=project.pk)
        if not str(base_version).isdigit() or int(base_version) != project.version:
            SyncEvent.objects.create(
                user=request.user, project=project, device=device,
                event_type="conflict",
                message=f"Conflict detected while syncing {project.title}."
            )
            return JsonResponse({
                "ok": False, "conflict": True,
                "message": "This project changed on another device.",
                "server": {
                    "content": project.content,
                    "workflow_stage": project.workflow_stage,
                    "state": project.state_json,
                    "version": project.version,
                    "updated_at": timezone.localtime(project.updated_at).strftime("%d %b %Y, %I:%M:%S %p"),
                },
            }, status=409)
        project.content = content
        project.workflow_stage = stage
        project.state_json = state
        project.device_id = device_id
        project.version += 1
        project.save()
        ProjectVersion.objects.create(
            project=project, version_number=project.version, title=project.title,
            description=project.description, content=project.content,
            workflow_stage=project.workflow_stage, priority=project.priority,
            due_date=project.due_date, state_json=project.state_json
        )
        SyncEvent.objects.create(user=request.user, project=project, device=device,
                                 event_type="success",
                                 message=f"{project.title} synchronized successfully.")
        WorkspaceEvent.objects.create(user=request.user, project=project, event_type="synced",
            title="Workspace synchronized", description=f"{project.title} was saved to the server.")

    return JsonResponse({
        "ok": True, "version": project.version,
        "saved_at": timezone.localtime(project.updated_at).strftime("%d %b %Y, %I:%M:%S %p")
    })


@login_required
@require_POST
def add_task(request, pk):
    project = accessible_project(request, pk, edit=True)
    title = request.POST.get("title", "").strip()
    if title:
        ProjectTask.objects.create(project=project, title=title[:180])
        messages.success(request, "Task added to your checklist.")
    else:
        messages.error(request, "Enter a task name first.")
    return redirect("project_detail", pk=pk)


@login_required
@require_POST
def toggle_task(request, pk, task_id):
    project = accessible_project(request, pk, edit=True)
    task = get_object_or_404(ProjectTask, pk=task_id, project=project)
    task.is_completed = not task.is_completed
    task.save(update_fields=["is_completed"])
    return redirect("project_detail", pk=pk)


@login_required
@require_POST
def delete_task(request, pk, task_id):
    project = accessible_project(request, pk, edit=True)
    task = get_object_or_404(ProjectTask, pk=task_id, project=project)
    task.delete()
    messages.success(request, "Task deleted.")
    return redirect("project_detail", pk=pk)


@login_required
@require_POST
def toggle_favorite(request, pk):
    project = accessible_project(request, pk, edit=True)
    project.is_favorite = not project.is_favorite
    project.save(update_fields=["is_favorite", "updated_at"])
    return redirect(request.META.get("HTTP_REFERER") or "dashboard")


@login_required
@require_POST
def toggle_archive(request, pk):
    project = accessible_project(request, pk, edit=True)
    project.is_archived = not project.is_archived
    project.save(update_fields=["is_archived", "updated_at"])
    messages.success(request, "Project archived." if project.is_archived else "Project restored from archive.")
    return redirect("dashboard")


@login_required
@require_POST
def duplicate_project(request, pk):
    original = accessible_project(request, pk, edit=True)
    copy = Project.objects.create(
        user=request.user, title=f"{original.title} (copy)", description=original.description,
        content=original.content, workflow_stage=original.workflow_stage, priority=original.priority,
        due_date=original.due_date, state_json=original.state_json, version=1
    )
    ProjectVersion.objects.create(project=copy, version_number=1, title=copy.title,
        description=copy.description, content=copy.content, workflow_stage=copy.workflow_stage,
        priority=copy.priority, due_date=copy.due_date, state_json=copy.state_json)
    for task in original.tasks.all():
        ProjectTask.objects.create(project=copy, title=task.title, is_completed=task.is_completed)
    messages.success(request, "Project duplicated. You are editing the new copy.")
    return redirect("project_detail", pk=copy.pk)


@login_required
def export_project(request, pk):
    project = accessible_project(request, pk)
    lines = [f"# {project.title}", "", project.description, "",
             f"- Stage: {project.workflow_stage}", f"- Priority: {project.priority}",
             f"- Due date: {project.due_date or 'Not set'}", f"- Last updated: {timezone.localtime(project.updated_at):%d %b %Y %I:%M %p}",
             "", "## Tasks"]
    for task in project.tasks.all():
        lines.append(f"- [{'x' if task.is_completed else ' '}] {task.title}")
    lines.extend(["", "## Workspace notes", "", project.content])
    response = HttpResponse("\n".join(lines), content_type="text/markdown; charset=utf-8")
    response["Content-Disposition"] = f'attachment; filename="{slugify(project.title) or "statesync-project"}.md"'
    return response


@login_required
def security_center(request):
    current_key = request.session.session_key
    active_sessions = []
    for session in Session.objects.filter(expire_date__gt=timezone.now()):
        try:
            data = session.get_decoded()
        except Exception:
            continue
        if str(data.get("_auth_user_id")) == str(request.user.pk):
            active_sessions.append({"key": session.session_key, "expires": session.expire_date,
                                    "is_current": session.session_key == current_key})
    return render(request, "workspace/security_center.html", {
        "active_sessions": active_sessions,
        "security_events": SecurityEvent.objects.filter(user=request.user)[:20],
    })


@login_required
@require_POST
def revoke_session(request, session_key):
    target = get_object_or_404(Session, session_key=session_key, expire_date__gt=timezone.now())
    try:
        data = target.get_decoded()
    except Exception:
        data = {}
    if str(data.get("_auth_user_id")) != str(request.user.pk):
        return HttpResponse("Not found", status=404)
    if session_key == request.session.session_key:
        messages.error(request, "You cannot end the session you are currently using here.")
        return redirect("security_center")
    target.delete()
    SecurityEvent.objects.create(user=request.user, event_type="sessions_revoked",
                                 message="A remembered login session was signed out.")
    messages.success(request, "The selected session has been signed out.")
    return redirect("security_center")


@login_required
@require_POST
def revoke_other_sessions(request):
    current_key = request.session.session_key
    revoked = 0
    for session in Session.objects.filter(expire_date__gt=timezone.now()):
        if session.session_key == current_key:
            continue
        try:
            data = session.get_decoded()
        except Exception:
            continue
        if str(data.get("_auth_user_id")) == str(request.user.pk):
            session.delete()
            revoked += 1
    if revoked:
        SecurityEvent.objects.create(user=request.user, event_type="sessions_revoked",
                                     message=f"Signed out {revoked} other session(s).")
    messages.success(request, f"Signed out {revoked} other session(s).")
    return redirect("security_center")


@login_required
def analytics(request):
    projects = Project.objects.filter(user=request.user, is_archived=False)
    tasks = ProjectTask.objects.filter(project__user=request.user, project__is_archived=False)
    total_tasks = tasks.count()
    completed_tasks = tasks.filter(is_completed=True).count()
    syncs = SyncEvent.objects.filter(user=request.user, event_type="success")
    conflicts = SyncEvent.objects.filter(user=request.user, event_type="conflict").count()
    daily = []
    for offset in range(6, -1, -1):
        day = timezone.localdate() - timezone.timedelta(days=offset)
        daily.append({"day": day.strftime("%a"), "count": syncs.filter(created_at__date=day).count()})
    max_count = max([x["count"] for x in daily] + [1])
    daily = [dict(x, bar_height=max(6, round(x["count"] * 120 / max_count))) for x in daily]
    total_syncs = syncs.count()
    return render(request, "workspace/analytics.html", {
        "metrics": [
            ("Active projects", projects.count()),
            ("In progress", projects.filter(workflow_stage="In progress").count()),
            ("Completed projects", projects.filter(workflow_stage="Completed").count()),
            ("Tasks completed", f"{completed_tasks}/{total_tasks}"),
            ("Task completion", f"{round(completed_tasks * 100 / total_tasks) if total_tasks else 0}%"),
            ("Successful syncs", syncs.count()),
            ("Sync success rate", f"{round(syncs.count() * 100 / (syncs.count() + conflicts)) if syncs.count() + conflicts else 0}%"),
            ("Conflicts", conflicts),
        ],
        "total_projects": projects.count(),
        "in_progress_projects": projects.filter(workflow_stage="In progress").count(),
        "completed_projects": projects.filter(workflow_stage="Completed").count(),
        "total_tasks": total_tasks, "completed_tasks": completed_tasks,
        "task_rate": round(completed_tasks * 100 / total_tasks) if total_tasks else 0,
        "total_syncs": total_syncs, "conflicts": conflicts,
        "success_rate": round(total_syncs * 100 / (total_syncs + conflicts)) if total_syncs + conflicts else 0,
        "events_by_day": daily, "recent_projects": projects.order_by("-updated_at")[:5],
    })



@login_required
def backup_center(request):
    """Show workspace backup and restore controls for the signed-in account."""
    project_count = Project.objects.filter(user=request.user).count()
    return render(request, "workspace/backup_center.html", {"project_count": project_count})


@login_required
def export_workspace_backup(request):
    """Download all of the current user's projects and task lists as portable JSON."""
    projects = Project.objects.filter(user=request.user).prefetch_related("tasks").order_by("id")
    payload = {
        "format": "statesync-workspace-backup",
        "format_version": 1,
        "exported_at": timezone.now().isoformat(),
        "projects": [],
    }
    for project in projects:
        payload["projects"].append({
            "title": project.title,
            "description": project.description,
            "content": project.content,
            "workflow_stage": project.workflow_stage,
            "priority": project.priority,
            "due_date": project.due_date.isoformat() if project.due_date else None,
            "is_favorite": project.is_favorite,
            "is_archived": project.is_archived,
            "state_json": project.state_json if isinstance(project.state_json, dict) else {},
            "tasks": [{"title": task.title, "is_completed": task.is_completed} for task in project.tasks.all()],
        })
    response = JsonResponse(payload, json_dumps_params={"indent": 2})
    response["Content-Disposition"] = 'attachment; filename="statesync-workspace-backup.json"'
    return response


@login_required
@require_POST
def import_workspace_backup(request):
    """Restore a validated JSON backup as new projects owned by the current user."""
    upload = request.FILES.get("backup_file")
    if not upload:
        messages.error(request, "Choose a StateSync backup JSON file first.")
        return redirect("backup_center")
    if upload.size > 5 * 1024 * 1024:
        messages.error(request, "The backup is too large. Maximum supported size is 5 MB.")
        return redirect("backup_center")
    try:
        data = json.loads(upload.read().decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError):
        messages.error(request, "This file is not valid JSON.")
        return redirect("backup_center")
    if not isinstance(data, dict) or data.get("format") != "statesync-workspace-backup" or data.get("format_version") != 1:
        messages.error(request, "This is not a supported StateSync workspace backup.")
        return redirect("backup_center")
    items = data.get("projects")
    if not isinstance(items, list) or len(items) > 200:
        messages.error(request, "The backup must contain a project list with no more than 200 projects.")
        return redirect("backup_center")

    allowed_stages = set(STAGES)
    allowed_priorities = {"Low", "Medium", "High"}
    created = 0
    try:
        with transaction.atomic():
            for item in items:
                if not isinstance(item, dict):
                    raise ValueError("A project entry is invalid.")
                title = str(item.get("title", "Imported project")).strip()[:160]
                if not title:
                    title = "Imported project"
                stage = item.get("workflow_stage", "Planning")
                priority = item.get("priority", "Medium")
                if stage not in allowed_stages or priority not in allowed_priorities:
                    raise ValueError("A project has an unsupported workflow stage or priority.")
                due_value = item.get("due_date")
                due_date = None
                if due_value:
                    from datetime import date
                    due_date = date.fromisoformat(str(due_value))
                state = item.get("state_json", {})
                if not isinstance(state, dict):
                    state = {}
                project = Project.objects.create(
                    user=request.user, title=title, description=str(item.get("description", ""))[:5000],
                    content=str(item.get("content", ""))[:200000], workflow_stage=stage,
                    priority=priority, due_date=due_date, is_favorite=bool(item.get("is_favorite", False)),
                    is_archived=bool(item.get("is_archived", False)), state_json=state,
                )
                ProjectVersion.objects.create(
                    project=project, version_number=project.version, title=project.title,
                    description=project.description, content=project.content,
                    workflow_stage=project.workflow_stage, priority=project.priority,
                    due_date=project.due_date, state_json=project.state_json,
                )
                task_items = item.get("tasks", [])
                if not isinstance(task_items, list) or len(task_items) > 100:
                    raise ValueError("A project contains an invalid task list.")
                for task in task_items:
                    if not isinstance(task, dict):
                        raise ValueError("A task entry is invalid.")
                    task_title = str(task.get("title", "")).strip()[:180]
                    if task_title:
                        ProjectTask.objects.create(project=project, title=task_title,
                                                   is_completed=bool(task.get("is_completed", False)))
                created += 1
    except (ValueError, TypeError, OverflowError):
        messages.error(request, "The backup contains invalid project data. Nothing was imported.")
        return redirect("backup_center")

    messages.success(request, f"Successfully restored {created} project(s). Existing projects were not changed.")
    return redirect("dashboard")


@login_required
def collaboration_settings(request, pk):
    project = get_object_or_404(Project, pk=pk, user=request.user)
    collaborators = project.collaborators.filter(is_active=True).select_related("user", "invited_by")
    if request.method == "POST":
        username = request.POST.get("username", "").strip()
        role = request.POST.get("role", "viewer")
        role = role if role in {"viewer", "editor"} else "viewer"
        from django.contrib.auth.models import User
        target = User.objects.filter(username__iexact=username).first()
        if not target:
            messages.error(request, "No account was found with that username. Ask them to register first.")
        elif target.pk == request.user.pk:
            messages.error(request, "You already own this project.")
        else:
            member, created = ProjectCollaborator.objects.update_or_create(
                project=project, user=target,
                defaults={"invited_by": request.user, "role": role, "is_active": True}
            )
            action = "added" if created else "updated"
            WorkspaceEvent.objects.create(user=request.user, project=project, event_type="shared",
                title="Project access shared", description=f"{target.username} was added as {member.get_role_display().lower()}.")
            WorkspaceEvent.objects.create(user=target, project=project, event_type="shared",
                title="A project was shared with you", description=f"{request.user.username} shared {project.title} with you.")
            messages.success(request, f"{target.username} {action} as {member.get_role_display().lower()}.")
        return redirect("collaboration_settings", pk=pk)
    return render(request, "workspace/collaboration.html", {"project": project, "collaborators": collaborators})


@login_required
@require_POST
def remove_collaborator(request, pk, member_id):
    project = get_object_or_404(Project, pk=pk, user=request.user)
    member = get_object_or_404(ProjectCollaborator, pk=member_id, project=project)
    username, user_id = member.user.username, member.user_id
    member.delete()
    CollaborationPresence.objects.filter(project=project, user_id=user_id).delete()
    messages.success(request, f"{username} no longer has access to this project.")
    return redirect("collaboration_settings", pk=pk)


@login_required
@require_POST
def collaboration_heartbeat(request, pk):
    project = accessible_project(request, pk)
    current_task = request.POST.get("current_task", "")[:180]
    CollaborationPresence.objects.update_or_create(
        project=project, user=request.user, defaults={"current_task": current_task}
    )
    return JsonResponse({"ok": True})


@login_required
def live_project_state(request, pk):
    project = accessible_project(request, pk)
    return JsonResponse({
        "version": project.version, "content": project.content,
        "workflow_stage": project.workflow_stage,
        "updated_at": timezone.localtime(project.updated_at).strftime("%d %b %Y, %I:%M:%S %p"),
        "updated_by": project.user.username,
    })


@login_required
def collaboration_presence(request, pk):
    project = accessible_project(request, pk)
    cutoff = timezone.now() - timedelta(seconds=75)
    entries = CollaborationPresence.objects.filter(
        project=project, last_seen__gte=cutoff
    ).select_related("user").exclude(user=request.user)
    return JsonResponse({"users": [
        {"username": item.user.username, "current_task": item.current_task,
         "last_seen": timezone.localtime(item.last_seen).strftime("%H:%M:%S")}
        for item in entries
    ]})


@login_required
def activity_timeline(request):
    events = WorkspaceEvent.objects.filter(user=request.user).select_related("project")[:100]
    return render(request, "workspace/activity_timeline.html", {"events": events})


@login_required
def notifications_feed(request):
    events = WorkspaceEvent.objects.filter(user=request.user, is_read=False).select_related("project")[:20]
    return JsonResponse({"count": events.count(), "notifications": [
        {"id": event.pk, "title": event.title, "description": event.description,
         "created_at": timezone.localtime(event.created_at).strftime("%d %b, %I:%M %p"),
         "url": f"/projects/{event.project_id}/" if event.project_id else "/dashboard/"}
        for event in events
    ]})


@login_required
@require_POST
def mark_notification_read(request, event_id):
    event = get_object_or_404(WorkspaceEvent, pk=event_id, user=request.user)
    event.is_read = True
    event.save(update_fields=["is_read"])
    return JsonResponse({"ok": True})


@login_required
def accessibility_settings(request):
    prefs, _ = UserPreference.objects.get_or_create(user=request.user)
    if request.method == "POST":
        theme = request.POST.get("theme", "light")
        font_size = request.POST.get("font_size", "normal")
        prefs.theme = theme if theme in {"light", "dark"} else "light"
        prefs.font_size = font_size if font_size in {"normal", "large", "xlarge"} else "normal"
        prefs.high_contrast = request.POST.get("high_contrast") == "on"
        prefs.reduce_motion = request.POST.get("reduce_motion") == "on"
        prefs.save()
        messages.success(request, "Your display preferences have been saved.")
        return redirect("accessibility_settings")
    return render(request, "workspace/accessibility.html", {"prefs": prefs})


def health_check(request):
    """Lightweight platform health probe; does not expose user or database data."""
    return JsonResponse({"status": "ok", "service": "statesync"})


@login_required
def demo_guide(request):
    """Interactive walkthrough and practical QA checklist for hackathon demos."""
    project = Project.objects.filter(user=request.user, is_archived=False).order_by("-updated_at").first()
    return render(request, "workspace/demo_guide.html", {
        "demo_project": project,
        "project_count": Project.objects.filter(user=request.user, is_archived=False).count(),
        "task_count": ProjectTask.objects.filter(project__user=request.user, project__is_archived=False).count(),
    })
