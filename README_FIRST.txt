STATESYNC — HACKATHON PROJECT PACKAGE

START HERE (Windows / VS Code)
1. Extract this ZIP completely.
2. Open the folder named StateSync_Final_Complete_Project in VS Code.
3. Double-click START_STATESYNC.bat (or run it from File Explorer).
4. Wait for the terminal to finish installing Django, applying database migrations,
   and running the Django configuration check.
5. Open http://127.0.0.1:8000/ in your browser.
6. Register an account. The dashboard will create six editable starter/demo projects
   for that account the first time it is opened.

The startup script creates its own venv folder and db.sqlite3 file in this project
folder. It does not depend on the virtual environment in an older StateSync folder.
Keep the terminal window open while using the website. Press Ctrl+C to stop it.

WORKING FEATURES
- Registration, login and logout
- Private user-owned project workspaces
- Create and edit projects, set priority and due date
- Search and filter the dashboard; favorite, archive, restore and duplicate projects
- Task checklist: add, complete and delete tasks
- Editor autosaves a local draft to IndexedDB and syncs to the Django server when online
- Offline draft recovery in the same browser
- Cross-device recovery of successfully synced work when using the same reachable server/account
- Version history, restore, and stale-version conflict detection
- Conflict choice: load latest server copy or retain the local draft and retry
- Export project as Markdown, word/character counts and focus mode
- Service worker caches the static stylesheet and web app manifest

IMPORTANT LIMITATIONS
- This is a hackathon/development build, not a production deployment.
- Unsynced offline drafts remain in that browser until they can sync.
- Cross-device sync requires the app to be deployed or otherwise reachable from both devices.
- The conflict dialog does not merge two documents automatically; the user chooses a copy.
- Authenticated pages still need a network connection to load. The service worker does not
  make the whole Django application available offline.
- Starter projects are sample/demo content. Edit or delete them to match your real work.
- The local Django development-server warning is expected and is not an error.

OPTIONAL TERMINAL COMMANDS
Open a terminal in the folder containing manage.py and run:
  py -m venv venv
  .\venv\Scripts\Activate.ps1
  python -m pip install -r requirements.txt
  python manage.py migrate
  python manage.py check
  python manage.py test
  python manage.py runserver


NEW IN THIS UPDATE
- Resume the last server-synced cursor, current task, and page position after signing in on another device.
- If this browser has an unsynced offline draft, it is restored first, including its editor position.
- Choosing the server version in a conflict restores its saved workspace position too.
\nNEW: After syncing a project, open Devices & Activity from the top navigation to view remembered browsers and sync events.\n

FINAL TESTING PACKAGE
Before demoing, double-click RUN_TESTS.bat and wait for ALL AUTOMATED CHECKS PASSED.
Then use START_STATESYNC.bat to launch the website. See FINAL_TESTING_GUIDE.md
for the manual feature checklist and cross-device/offline testing limitations.
