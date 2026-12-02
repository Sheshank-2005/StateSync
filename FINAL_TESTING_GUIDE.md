# StateSync — Final Testing Package

This package consolidates the latest StateSync application update and adds a Windows test runner.
It is intended for local testing before a hackathon demonstration.

## 1. Extract and open

1. Extract the complete ZIP.
2. Open the `StateSync_Final_Complete_Project` folder in VS Code.
3. Confirm that `manage.py`, `requirements.txt`, and `RUN_TESTS.bat` are visible in that folder.

## 2. Run automated checks first

On Windows, double-click `RUN_TESTS.bat`.

The script creates a local `venv` if needed, installs `requirements.txt`, then runs:

- `python manage.py check`
- `python manage.py makemigrations --check --dry-run`
- `python manage.py migrate`
- `python manage.py test`

A successful result ends with `ALL AUTOMATED CHECKS PASSED`.

If any step fails, copy the complete terminal output. Do not continue to the browser test until the failure is understood.

## 3. Start the website

After the checks pass, double-click `START_STATESYNC.bat`.
Keep its terminal window open and visit:

http://127.0.0.1:8000/

Register a test account and sign in.

## 4. Manual feature test checklist

Test using a test account and non-sensitive sample content.

1. Register, log out, and log in again.
2. Create a project, edit its title/description, and confirm it appears on the dashboard.
3. Add a task, mark it complete, and delete a task.
4. Open a project editor, type sample text, wait for autosave/sync, refresh, and confirm the text remains.
5. Open version history and restore an earlier version.
6. Open the same account in a second browser/device **only after the app is deployed or made reachable by both devices**. Confirm server-synced content appears.
7. For conflict testing, edit the same project from two browser sessions before syncing the older copy. Confirm a conflict is reported and choose which copy to keep.
8. Test offline draft behavior by disconnecting the network, editing, reconnecting, and checking whether the draft syncs. Unsynced local drafts are browser-specific.
9. Open Devices & Activity and confirm a successful sync is recorded.
10. Open Security, Analytics, Backup & Restore, and Demo Guide. Export a backup, then import it into a test account/workspace and check the restored content.

## 5. Important boundaries

- The local `runserver` is for development/testing, not production.
- Cross-device synchronization requires both devices to reach the same deployed server and use the same account.
- Unsynced offline drafts remain in the browser where they were created.
- The service worker caches selected static assets; it does not make all authenticated Django pages available offline.
- Conflict handling detects stale versions and offers a choice; it does not automatically merge two documents.
- Device records identify browsers that have synchronized, not verified physical hardware.
- Starter projects are demo/sample records and should be edited or deleted to match the actual demonstration.
- A successful automated test run does not replace manual browser testing or deployment testing.

## 6. Manual commands (VS Code terminal)

Run these from the folder containing `manage.py`:

```powershell
python -m venv venv
.\venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python manage.py check
python manage.py makemigrations --check --dry-run
python manage.py migrate
python manage.py test
python manage.py runserver
```
