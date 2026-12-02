# StateSync – latest feature test guide

Run the site locally and sign in before testing these features.

## 1. Smart Resume Assistant
1. Open any project workspace.
2. Enter a value in **Current task** and add a few notes.
3. Click **Sync now** and wait for **All changes synced**.
4. Return to the project later.
5. Confirm the assistant shows the saved task, last server save time, open-task count and next incomplete checklist task.

## 2. Smart Sync Queue
1. Open a project and keep the editor page open.
2. Turn off Wi-Fi or disconnect the network.
3. Change the notes or workflow stage.
4. Confirm **Smart sync queue** shows a pending item and the editor says it was saved locally.
5. Reconnect to the network.
6. Wait for automatic retry or click **Retry pending syncs**.
7. Confirm the queue clears after a successful sync.
8. If a conflict is reported, open the queued project and use the conflict dialog to choose the server copy or keep the local draft.

The queue is local to the current browser profile. It does not move between devices. It stores the latest pending draft per project rather than every keystroke as a separate event.

## 3. Visual Version Comparison
1. Open a project and save/sync a first version.
2. Change several lines and sync again.
3. Open **History & Compare**.
4. Select the older and newer versions and click **Compare**.
5. Confirm the page shows added, removed, changed and unchanged lines in two columns.

## 4. Browser Tab Restoration
1. Open a project workspace.
2. Return to Dashboard.
3. Confirm **Pick up where you left off** appears with the last project name.
4. Click **Restore last workspace** and confirm the project editor opens.
5. Close/reopen the browser or revisit the dashboard in the same browser profile; the restore link should remain available.

This feature remembers the last StateSync project workspace in the same browser using localStorage. It does not restore arbitrary browser tabs or transfer tab state to another device.


## Collaboration and accessibility test plan

### Project collaboration
1. Create two accounts (for example, owner and teammate).
2. Sign in as the owner and open one project.
3. Select **Share & Collaborate**.
4. Add the teammate's existing username as **Can view**.
5. Open a private/incognito browser and sign in as the teammate.
6. Confirm the shared project appears on the teammate dashboard and opens in read-only mode.
7. Confirm a viewer cannot save editor changes or change task state.
8. Sign back in as owner, change the teammate role to **Can edit**, and test editing/sync.
9. Remove the teammate and confirm the project is no longer accessible to that account.
10. Open the same project in both accounts and verify the Live collaborators panel updates while both pages remain open.

Presence is based on a browser heartbeat and short polling interval; it is not a WebSocket or simultaneous character-level co-editing feature.

### Accessibility and appearance
1. Open **Appearance** in the navigation.
2. Select Dark theme and save; verify it persists after navigating to another page.
3. Change text size to Large or Extra large.
4. Enable Increase text contrast.
5. Enable Reduce animations and transitions.
6. Open a project and test Ctrl+S to sync.
7. Enter Focus mode and press Esc to exit.

### Permission expectations
- Project owner: full access and collaborator management.
- Editor: project content/task editing, but cannot invite/remove collaborators.
- Viewer: read-only project, history and export access.
- Unshared user: project URL returns not found.


## Calendar deadlines and export
1. Open the dashboard calendar.
2. Navigate to a month containing a project due date.
3. Confirm deadline dates show a small dot.
4. Select a marked date and confirm the due project appears as a link.
5. Select a date with no deadline and confirm the empty-state message appears.
6. Select **Export deadlines to calendar (.ics)** and import the downloaded file into a calendar app.


## Hackathon showcase enhancements
1. Press **Ctrl+K** from a signed-in page and search for "analytics"; confirm the matching action remains visible and opens Analytics.
2. Press **Esc** to close the command palette.
3. Open any project and start the **Focus Sprint** timer. Confirm it counts down, pauses, resumes, and resets.
4. Wait for a full focus interval only if you want to test the automatic 5-minute break transition.
5. Open **New Project**, select each starter template, and confirm it fills the title and description fields. Edit the values before creating the project.
6. Check the dashboard at desktop and mobile widths for layout and navigation.


## Five additional hackathon improvements
1. **Near-real-time collaboration:** sign in as two users, share a project with Editor access, open it in two browsers, save a change in one and verify the clean second editor receives the newer server state within about five seconds. If the second editor has unsaved typing, confirm it receives a warning instead of being overwritten. This uses HTTP polling, not WebSockets.
2. **PWA:** run on localhost or HTTPS. In a supported browser, look for the Install app button or browser install option. Confirm the app icon and standalone launch. Only static assets are cached; private pages still need a connection.
3. **Smart recovery:** open a project and verify its last-saved time, last working task, open task count and local draft recovery behavior.
4. **Activity timeline:** create a project, edit it and sync it. Open Activity Timeline and verify the recorded events.
5. **Notifications:** share a project or sync it, open the notification bell, and mark an item as read. Conflict notifications appear when the server detects a stale version.
