# StateSync Web — SNH Hackathon Project

**Problem statement:** StateSync Web — Websites That Resume Themselves.

StateSync is a Django application for preserving a user's in-progress project workspace. The browser keeps a local draft in IndexedDB while the server stores authenticated project state and version snapshots. When the user returns on another device and signs into the same reachable server, the latest server-synced state is available.

## Implemented features

- Account registration, login and logout
- Per-user project ownership and access checks
- Dashboard with summary statistics, project search and filters
- Create/edit projects, workflow stage, priority and due date
- Favorite, archive, restore and duplicate project actions
- Task checklist with add, complete and delete
- Editor word/character count and focus mode
- IndexedDB draft capture and recovery in the same browser
- Debounced server sync while online and manual **Sync now**
- Version snapshots and restore
- Optimistic version check with conflict prompt
- Markdown project export
- Service worker cache for static CSS and web app manifest
- Six editable starter/demo projects per account
- Per-user remembered device registry populated after successful synchronization
- Device activity centre with last-seen timestamps and remove-device action
- Sync activity timeline recording successful syncs, conflicts and device removals
- Account-isolated device and activity queries

## Windows quick start

1. Extract the ZIP.
2. Open `StateSync_Final_Complete_Project` in File Explorer or VS Code.
3. Double-click `START_STATESYNC.bat`.
4. The script creates a local virtual environment if needed, installs requirements, runs migrations, checks the project and starts Django.
5. Open `http://127.0.0.1:8000/` and register an account.

The batch file is the recommended route because it runs migrations before starting the server. The `django_session` table is created by Django's built-in migrations. Keep the terminal window open while using the app; press Ctrl+C to stop the server.

## Manual commands

Run these from the directory containing `manage.py`:

```powershell
py -m venv venv
.\venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python manage.py migrate
python manage.py check
python manage.py test
python manage.py runserver
```

## Demonstration flow

1. Register and open the dashboard.
2. Create a project or open one of the editable starter projects.
3. Type into the workspace editor; wait for the autosave status or click **Sync now**.
4. Open Version History and restore an earlier snapshot.
5. Open the same project on another browser/device using the same reachable server and account to demonstrate recovery of synced content.
6. For a conflict demo, open the same project in two sessions, save from one, then try syncing the stale editor in the other.
7. Test offline local draft capture by taking an already-open editor offline, editing, and reconnecting.

## Technical boundaries

- Unsynced offline drafts stay in the browser's IndexedDB until sync succeeds.
- Cross-device recovery requires the same server to be reachable from both devices and a successful prior sync.
- Authenticated Django pages require network access. The service worker only caches static assets; it is not a complete offline server.
- Conflict handling is user-selected (server copy or local draft), not automatic text merging.
- SQLite and Django's development server are for local demonstration. Before public deployment, configure a production secret key, `DEBUG=False`, production hosts, HTTPS, secure cookies, a production database, static-file hosting and a production WSGI/ASGI server.
- Bootstrap is loaded from a CDN, so the styling needs internet access unless Bootstrap is hosted locally.
- Starter projects are sample/demo content and should be edited to reflect actual work.


## Latest enhancement: Resume exactly where you left off

The project editor now restores the last server-synced browser position when you sign in on another device: current task, editor cursor/selection, and page scroll position. If this browser has a newer unsynced IndexedDB draft, that local draft takes priority and its cursor/scroll state is restored instead. When a version conflict is detected, choosing the server version restores its saved workspace position as well as its content.

This is a best-effort browser workspace restoration. Different screen sizes and page layouts can affect the final scroll position; the project content and saved state remain on the server.


## Device management and sync activity enhancement

The Devices & Activity page lists browsers that have successfully synchronized while signed in. A device record is associated with the account and browser-generated device ID; its browser family/device class and last-seen timestamp are recorded. The activity timeline records successful syncs, version conflicts and device-removal actions. Removing a device marks its server-side record inactive; the browser can register again if it later synchronizes. This does not remotely erase local browser storage or revoke an already-authenticated browser session.


## Workspace backup and restore

Open **Backup & Restore** from the navigation bar to download a portable JSON backup of your own projects and task lists, or restore a previously downloaded backup. Imports create new copies and do not overwrite existing projects. Backups are account-scoped and limited to 5 MB / 200 projects.

Run the automated checks with `python manage.py test workspace`.

## Demo Guide and quality checklist

After signing in, open **Demo Guide** from the top navigation. It contains a six-step walkthrough of the product and a manual ten-point QA checklist. Checklist selections are stored in the current browser only. They are reminders for hands-on verification, not automatic test results.

Run the automated application tests from this directory after installing requirements:

```bash
python manage.py test workspace
```

For a deployment smoke check, visit `/health/`; it should return a small JSON status response. The health endpoint is not a substitute for checking authentication, database writes, offline recovery, or cross-device sync.

## Smart Resume, Smart Sync Queue, Visual Compare and Browser Tab Restore

The latest enhancement adds four user-facing capabilities:

- **Smart Resume Assistant:** each project workspace summarizes its last server save, last recorded working task, number of open tasks and a suggested next checklist action. The suggestion is based on saved project/task data; it is not an AI-generated summary.
- **Smart Sync Queue:** pending changes are stored in IndexedDB in the current browser, coalesced to the latest draft per project, retried when connectivity returns and retried with an increasing delay after network failures. A version conflict is held for user review rather than silently overwritten. The queue is browser-local and does not transfer to another device.
- **Visual Version Comparison:** choose two saved versions from a project's history to compare added, removed, changed and unchanged lines. Access is restricted to the project owner.
- **Browser Tab Restoration:** the dashboard remembers the last project workspace opened in that browser and offers a restore link when the user returns. It does not restore arbitrary third-party browser tabs or tabs on another device.

### Test the latest enhancements

1. Open a project and confirm the Smart Resume Assistant shows the last saved time, active task and next open task.
2. Disconnect the network while the editor is open, make an edit, and confirm the Smart Sync Queue shows a pending item.
3. Reconnect and use **Retry pending syncs**; confirm the queue clears after a successful sync. For a conflict, open the queued project and resolve it using the conflict prompt.
4. Save at least two versions, open **History & Compare**, choose two versions and confirm changed lines are highlighted.
5. Open a project, return to Dashboard, and confirm **Restore last workspace** links to the last opened project. Reopen the dashboard in the same browser to test persistence.

The project uses browser IndexedDB/localStorage for the local queue and last-workspace pointer. Clearing browser storage removes those local-only records. The Django test suite includes tests for Smart Resume rendering, version comparison and project-owner privacy.


## Latest update: Collaboration and Accessibility

This release adds two optional modules on top of the previous recovery features:

### Project collaboration
- Project owners can add an existing StateSync username as a viewer or editor.
- Viewers can open shared project workspaces but cannot save edits or change tasks.
- Editors can update project content and tasks.
- Only the project owner can add or remove collaborators.
- A lightweight presence heartbeat refreshes while a collaborator has the project open. Presence is approximate and expires after 75 seconds without a heartbeat; it is not a real-time WebSocket connection.

### Accessibility and appearance
- Account-level light/dark theme preference.
- Normal, large and extra-large text sizing.
- Higher text contrast.
- Reduced animation preference.

### New VS Code commands
Run these from the folder containing `manage.py`:

```powershell
python -m pip install -r requirements.txt
python manage.py check
python manage.py makemigrations --check --dry-run
python manage.py migrate
python manage.py test
python manage.py runserver
```

To test collaboration, create two accounts. Log in as the project owner, open a project, choose **Share & Collaborate**, and add the second account by username. Sign in as the second account in a private/incognito browser window to verify the assigned permission.

The collaboration module is request/poll based. It shows recently active collaborators while they keep the project page open; it does not provide live co-editing cursors or character-by-character simultaneous editing.


## Calendar deadline integration
The dashboard calendar now marks dates that have project deadlines. Selecting a marked date lists the projects due that day and links directly to each project. Use **Export deadlines to calendar (.ics)** to import the project deadlines into Google Calendar, Outlook, Apple Calendar, or another iCalendar-compatible calendar app. The export includes active projects shared with the signed-in user as well as owned projects.


## Hackathon showcase enhancements
- **Command palette:** press Ctrl+K (or ⌘K on macOS) to search common actions and jump to key workspace pages.
- **Focus Sprint:** a 25-minute focus timer followed by a 5-minute break is available in each project workspace.
- **Starter templates:** create a web project, hackathon project, study plan, or personal goal from a prefilled project form.
- **Visual refresh:** gradient workspace header, polished project cards, colourful focus timer and responsive template cards.

The Focus Sprint is a browser-side productivity timer. The command palette is a navigation shortcut, not an AI agent. Starter templates prefill project title and description; users can edit them before saving.


## Recovery, collaboration, activity and installability
- **Near-real-time shared workspace updates:** project pages poll the authenticated live-state endpoint every five seconds. Clean editors refresh when a newer server version appears; if local typing is in progress, the page warns instead of overwriting the draft. This is polling-based collaboration, not WebSocket transport or simultaneous character-level editing.
- **Installable PWA support:** manifest, app icon, install prompt and a service worker cache the static app shell. Private authenticated pages and project data are intentionally not cached offline.
- **Smart recovery summary:** each project already displays the last server save, last working task and open-task count. Browser-local drafts remain device-specific until synced.
- **Activity timeline:** project creation, detail updates, successful syncs, detected conflicts and sharing events are recorded for the relevant account.
- **In-app notifications:** sharing, sync and conflict events appear in the notification menu. Notifications refresh periodically and can be marked read. This is in-app polling, not push notifications.
