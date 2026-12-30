# Lil Bro Keep: tests that need a human

The automated suites (`python3 tests/run_all.py`) run in headless Chromium with stand-ins for the camera, microphone, touch, folder picker and folder handle. These are the things they cannot check. Source of the list: AGENTS.md, section 6, "Needs a human".

**How to use:** work through the sections in order (A first, because B to H need a real notes folder). Tick a box when the expected result happened exactly as written. If it did not, write what you saw under **Notes** and leave the box empty.

| | |
|---|---|
| Tester / date | |
| App version (`?v=` number in `index.html`) | |
| Browser and version | |
| Operating system | |
| Sync service used (Dropbox / Drive / iCloud) | |

**Before you start:** use **desktop Chrome** (sections A to H) and, for section I, the desktop app (`npm install`, then `npm start`, in `desktop/`). Use a scratch notes folder inside a synced folder (for example `Dropbox/Keep-Test`), never your real notes. Have a throwaway passphrase ready (about five random words).

---

## A. Real folder picker and remembering the folder (AGENTS 1.5, 3.5)

The tests attach a private browser file system and replace the stored-handle lookup, so the real path is never exercised.

- [ ] **A1. Choose a folder.** Settings → Choose notes folder… → pick a new empty sub-folder of your synced folder. *Expect:* the set-up encryption dialog comes first; after you finish it, the folder is used straight away with no further yes/no question (your browser's notes are copied in).
- [ ] **A2. Chrome refuses protected folders.** Try Documents, Desktop or Downloads themselves. *Expect:* Chrome refuses them, and the app does not break or lose the notes it already has.
- [ ] **A3. Remembered across a restart.** Add a note, close Chrome completely, reopen `index.html`. *Expect:* the app finds the remembered folder, asks for the passphrase (or shows the *Click anywhere to reconnect* banner with a saved copy of your notes), and the note is there.
- [ ] **A4. Reconnect after permission is dropped.** In Chrome's site settings for the page, revoke the folder permission, reload. *Expect:* the saved copy shows with the reconnect banner (or the full-page Reconnect prompt if there is no saved copy). One click reconnects.
- [ ] **A5. Disconnect.** Settings → Advanced → Disconnect. *Expect:* the app restarts with the two welcome notes, and **the folder's files are untouched** (check in Finder / Explorer).
- [ ] **A6. Files on disk look right.** Open the folder. *Expect:* `index.html`, `styles.css`, `vault.json`, `actions.log`, numbered sub-folders of notes, and attachments as `.enc` files. Open one note page in a browser: only dates, colour and pin state are readable.

Notes:

---

## B. Browser's "save this password?" prompt (AGENTS 6.2, 5.x encryption dialogs)

The page cannot write to a keychain; it only gives the browser a normal password form to offer to save.

- [ ] **B1. After set-up.** Set up encryption with a passphrase. *Expect:* Chrome offers to save a password, and the **recovery key is not offered** for saving.
- [ ] **B2. Autofill on unlock.** Accept the offer, lock, then unlock. *Expect:* Chrome can fill in the passphrase. The hidden username field does not show or take focus.
- [ ] **B3. Decline.** Repeat B1 and choose *Never*. *Expect:* nothing else breaks, and the dialogs still work.
- [ ] **B4. Change passphrase.** Settings → Security → Change passphrase. *Expect:* Chrome offers to **update** the saved password, not add a second one.

Notes:

---

## C. Two devices and a sync service writing `actions.log` (AGENTS 6.2, 3.5 "Known issues with the log")

Needs two computers (or two Chrome profiles pointed at the same synced folder) and a real sync service.

- [ ] **C1. Rename a label while locked.** On device 1, lock the app, rename a label that is on an encrypted note. Wait for the sync. On device 2, unlock. *Expect:* the label is renamed on the encrypted note once unlocked.
- [ ] **C2. Delete a label while locked.** Same, with Delete. *Expect:* the label disappears from the encrypted notes on device 2 after unlock, and **only once**.
- [ ] **C3. Both devices write at once.** Rename a different label on each device within a few seconds of each other, before either has synced. Let both sync and unlock both. *Expect:* note whether both renames happened. **A lost line or a "conflicted copy" of `actions.log` is a known risk, not a failure of this test**; record exactly what happened.
- [ ] **C4. Conflicted copy.** If your sync service made a conflicted copy of `actions.log` in C3, record its name here and whether the app still unlocked and worked.
- [ ] **C5. Edit the same note on both.** Edit one note on each device before syncing. *Expect:* both versions kept (the app's conflict behaviour), nothing silently lost.
- [ ] **C6. Background pick-up.** Edit a note file's colour outside the app (or add a note on device 2). *Expect:* device 1 picks it up without a restart.

Notes:

---

## D. A real Google Takeout export (AGENTS 6.2, 3.3, 6 "Minor")

Export your own Keep data from Google Takeout (include some notes with pictures, audio, labels, colours, pins, checklists, trashed and archived notes). Pick the whole `Keep` folder in the import dialog.

- [ ] **D1. Counts.** Import. *Expect:* the toast's note and attachment counts match what you know is in Keep. Archived notes come in as ordinary notes.
- [ ] **D2. Fidelity.** Spot-check at least ten notes: titles, text, checklist items and ticks, colours, pins, labels, original created/edited dates, links.
- [ ] **D3. Pictures, audio, video.** Open notes with each. *Expect:* they show and play.
- [ ] **D4. Accented file names (the Unicode fix).** Find a note whose attachment has a non-ASCII name (é, ü, ñ, Japanese…), ideally exported from a Mac. *Expect:* the attachment is imported, and the toast does **not** say it was "not found among your selection".
- [ ] **D5. Import twice.** Run the same import again. *Expect:* no duplicates, no extra attachments.
- [ ] **D6. Untitled, empty notes with pictures.** *Expect:* they import once and are not duplicated by a second import. (Their identity comes from attachment names, which the Unicode fix changed for decomposed names.)
- [ ] **D7. Encrypted import.** With encryption set up, import while unlocked. *Expect:* new notes show the padlock, and their attachments are `.enc` files in the folder.
- [ ] **D8. Size.** Note roughly how many notes and how many GB you imported, how long it took, and whether the progress ring behaved.

Notes:

---

## E. Real camera (AGENTS 1.5)

- [ ] **E1. Permission.** In the note editor, click the camera button. *Expect:* Chrome asks for permission; allowing it shows the live picture.
- [ ] **E2. Take a photo.** *Expect:* the photo is added to the note and shows in the picture rows, never cropped.
- [ ] **E3. From the card.** Use the camera button in a note card's hover row. *Expect:* the photo is attached without opening the note.
- [ ] **E4. Denied.** Block the camera for the page, try again. *Expect:* a clear message, no frozen dialog.
- [ ] **E5. Name clash.** Take two photos in a row. *Expect:* both are kept (or the replace-or-keep-both question appears), and nothing is lost.
- [ ] **E6. No camera.** On a computer without one (or with it disabled), click the button. *Expect:* a message, no error.

Notes:

---

## F. Real microphone (AGENTS 1.5)

- [ ] **F1. Permission and recording.** Click the microphone in the editor. *Expect:* Chrome asks for permission, a timer counts up, and the note text is **not** touched while it runs.
- [ ] **F2. Stop and play.** Stop, then play the clip. *Expect:* you hear what you said.
- [ ] **F3. From the card.** Use the microphone on a card's hover row. *Expect:* the note opens and recording starts.
- [ ] **F4. Denied or unplugged.** *Expect:* a clear message, no frozen editor.
- [ ] **F5. Survives reload.** Reload and reopen the note. *Expect:* the clip is still there and plays.

Notes:

---

## G. Real touch device (AGENTS 1.5)

Use a touch laptop or a tablet running desktop Chrome. (Folder mode itself works only on desktop Chrome; browser mode works elsewhere.)

- [ ] **G1. Scroll.** Swipe the grid. *Expect:* it scrolls and does **not** pick a card up.
- [ ] **G2. Press and hold.** Hold a card for about a third of a second, then move. *Expect:* the card lifts and follows your finger; the page scrolls automatically near the top and bottom edges.
- [ ] **G3. Drop and undo.** Drop the card. *Expect:* it lands where you left it, and a message offers Undo.
- [ ] **G4. Image drag in a note.** Drag a picture in the editor. *Expect:* it reorders without scrolling the dialog.
- [ ] **G5. Tap targets.** Open the hover-row actions, label picker, colour palette. *Expect:* every button can be hit with a finger.
- [ ] **G6. Narrow window.** Make the window narrow. *Expect:* the menu button slides the sidebar in and out.

Notes:

---

## H. Screen reader (AGENTS 4.2, 4.6)

Test with **VoiceOver** (macOS) and/or **NVDA** (Windows), in Chrome.

- [ ] **H1. Grid is one Tab stop.** Tab into the grid. *Expect:* one stop; arrow keys move between cards.
- [ ] **H2. Card announcements.** *Expect:* each card is read as "Note: title", pinned ones as "Pinned note: title".
- [ ] **H3. Open and return.** Enter opens a note; closing it returns focus to the card you came from.
- [ ] **H4. Dialogs.** Open Import, Settings, Export, a passphrase dialog. *Expect:* each is announced as a dialog, focus stays inside, the page behind is not readable, Escape closes the top one and focus returns.
- [ ] **H5. Passphrase bar.** Type two passphrases. *Expect:* whether they match is spoken, not just shown as green or red. (The code has live regions here; this checks they really speak.)
- [ ] **H6. Messages.** Trigger a toast (delete a note). *Expect:* it is spoken (the toast box is a polite live region), and Undo can be reached from the keyboard.
- [ ] **H7. Progress.** During an import. *Expect:* the busy indicator and the dialog's progress text are spoken or discoverable, not silent.
- [ ] **H8. Editor.** Move through the toolbar, label picker, colour palette, padlock. *Expect:* every control has a name and a state (padlock: encrypted or not).

Notes:

---

## I. Desktop app, stage 1 (AGENTS 3.7)

Run on **macOS and Windows** (and Linux if you can). Start it with `npm start` inside `desktop/`. Where it says *record*, write down what you see rather than expecting a particular result.

- [ ] **I1. It starts.** *Expect:* one window titled Lil Bro Keep shows the app, with no error dialog.
- [ ] **I2. Browser mode works.** Make a note, quit (Cmd+Q or Alt+F4), start again. *Expect:* the note is there. (This is a new, separate storage from your Chrome copy, so Chrome's notes are not here; that is expected.)
- [ ] **I3. Copy and paste.** In the editor, use the keyboard shortcuts for cut, copy, paste, undo and select all. *Expect:* they all work (on macOS the Edit menu must be present).
- [ ] **I4. Folder dialog.** Settings, choose a notes folder (a scratch one). *Expect:* the system's own folder dialog opens (with a way to make a new folder), and choosing works. The detailed folder checks are in section K.
- [ ] **I5. Web links.** Put an `https://` link in a note and click it. *Expect:* it opens in your normal browser and the app window does not change.
- [ ] **I6. Export.** Use Export. *Expect:* a save dialog appears and the file saves where you chose.
- [ ] **I7. One copy.** Start it again while it is running. *Expect:* the first window comes to the front and no second window opens.
- [ ] **I8. Camera.** Use the camera button. *Record:* does the operating system ask for permission (it may name Electron or your terminal), and does a photo get attached?
- [ ] **I9. Microphone.** Same for the microphone: *record* the permission prompt, then record and play a clip.
- [ ] **I10. Close and reopen.** Close the window with the window button (on macOS the app stays in the Dock). *Expect:* reopening shows the app, and Cmd+Q really quits it.

Notes:

---

## J. Remembered unlock in the desktop app, stage 3 (AGENTS 3.7)

Needs a real **macOS** and/or **Windows** machine (Linux only if a secret store such as GNOME Keyring is running). These cannot be tested without the real system key store. Use a scratch notes folder with encryption set up.

- [ ] **J1. Switch on.** Settings, Security tab: the row *Remember unlock on this computer* is there, says Off, names what protects the key (Keychain, or your Windows account) and says 36 hours. Click it and enter your passphrase. *Expect:* it says On and a toast confirms. A wrong passphrase is refused.
- [ ] **J2. macOS Keychain prompt (record).** *Record:* does macOS ask permission to use the Keychain (for "Lil Bro Keep" or "Electron"), how many times, and does it ask again at every launch? With an unsigned or self-signed build, asking every time means the signing identity is not stable.
- [ ] **J3. Restart.** Quit (Cmd+Q / Alt+F4) and start again. *Expect:* your encrypted notes open with **no passphrase prompt**.
- [ ] **J4. Real 36 hours.** Leave the app closed for more than 36 hours (or, to save time, close it, set the computer's clock forward two days, and start it). *Expect:* the passphrase is asked. Set the clock back afterwards. *Also expect:* opening it again within 36 hours, repeatedly, keeps it valid for much longer than 36 hours in total (it slides).
- [ ] **J5. Lock.** Click Lock, quit, start. *Expect:* the passphrase is asked.
- [ ] **J6. Idle lock.** Settings, Security tab, Lock after being idle: choose 5 minutes, leave the app alone for 5 minutes. *Expect:* it locks; after quitting and starting, the passphrase is asked (the idle lock deletes the key too).
- [ ] **J7. The key is not in the notes folder.** Look through the notes folder (and any sync service's copy). *Expect:* no remembered key, only `vault.json` as before. The sealed key is in the app's own data folder (`remember.json`, in the app's user-data directory) and does not look like a key.
- [ ] **J8. Another computer.** Open the same synced notes folder on a second computer. *Expect:* it asks for the passphrase there (the remembered key is per computer).
- [ ] **J9. Windows wording.** On Windows the setting's text says other programs running as you could read the key.
- [ ] **J10. Disconnect and recovery.** Disconnect the folder, choose it again. *Expect:* the passphrase is asked. Then lock, and unlock with the **recovery key**: *expect* it unlocks, offers a new passphrase, and a restart afterwards still needs no passphrase (if remembering is on).
- [ ] **J11. Linux without a secret store (if you can).** *Expect:* the switch is replaced by a sentence saying no secret store was found, and the passphrase is always asked.

Notes:

---

## K. The notes folder in the desktop app, stage 2 (AGENTS 3.7)

Use a **scratch folder first**, then (once it behaves) a copy of your real notes. The tests cover the logic on a Linux machine with a made-up folder dialog; these are the things only a real Mac or Windows machine, a real dialog and a real sync service can show.

- [ ] **K1. The dialog.** Settings, choose folder. *Expect:* the system's folder dialog; choosing an **empty** folder sets up encryption and then uses it (your browser notes are copied in); choosing a folder that **already has notes** loads them. No yes/no question follows. Cancelling the dialog changes nothing.
- [ ] **K2. No reconnect click.** Quit (Cmd+Q / Alt+F4) and start again. *Expect:* your notes appear at once, with **no "Click anywhere to reconnect" banner and no Reconnect page**. (With remembered unlock on, also no passphrase.)
- [ ] **K3. The folder is yours.** Open the folder in Finder or Explorer. *Expect:* `index.html`, `styles.css`, `vault.json`, numbered folders of notes, `media/`. Open a note's `.html` page in a browser: plain notes are readable, encrypted notes are not. *Expect no* `.lbk-….tmp` files after the app has been idle (they exist for a moment during a save).
- [ ] **K4. A sync service.** Choose a folder **inside Dropbox / Google Drive / iCloud Drive**. Make a few notes, one with a picture. *Expect:* they upload. *Record:* does the service ever upload or complain about a `.lbk-….tmp` file, and do any "conflicted copy" files appear during normal use?
- [ ] **K5. Two computers.** Open the same synced folder on a second computer. Change a note there, wait for the sync. *Expect:* the open app on the first computer shows the change (record how long it takes, and whether it needs a click on the window first).
- [ ] **K6. Outside changes.** With the app open, edit or delete a note's `.html` page in the folder with another program. *Expect:* the app picks it up (the background check), without losing other notes.
- [ ] **K7. Quit during a save.** Type in a note and press Cmd+Q / Alt+F4 at once. Start again. *Expect:* the note is whole (the old or the new text, never half), and no `.lbk-….tmp` file is left behind.
- [ ] **K8. The folder is not there.** Use a folder on a USB drive or a network share. Eject or disconnect it, start the app. *Expect:* a page saying the folder needs reconnecting (not the browser's empty welcome notes). Connect the drive again and click Reconnect: your notes load.
- [ ] **K9. Moved folder.** Quit, move or rename the notes folder, start. *Expect:* the same Reconnect page, and choosing the folder at its new place works.
- [ ] **K10. Your real notes.** With a copy of your real notes folder: *record* how many notes it has, how many seconds the first load takes, how long the next start takes, and whether scrolling and opening notes feels slower than in Chrome.
- [ ] **K11. A big attachment.** Open a note with a video of 200 MB or more (or the largest you have). *Expect:* it plays. *Record:* how long it takes to start, and whether the app's memory use jumps (Activity Monitor / Task Manager). The desktop app reads a whole file to show it.
- [ ] **K12. Odd names.** Make a note with a picture whose file name has accents, an emoji and spaces; import a Takeout export that has such names. *Expect:* they save and reopen. *Record* anything the system refuses (on Windows `: ? * " < > |` are not allowed in file names).
- [ ] **K13. System permission prompts.** Put the notes folder in **Documents, Desktop, Downloads, iCloud Drive or on a removable drive** (macOS asks the *app* for permission to these). *Record:* does it ask, how many times (at every start?), and what happens if you say no (the app should say so and not lose anything).
- [ ] **K14. Disconnect.** Settings, Advanced tab, Disconnect. *Expect:* the files in the folder are untouched, and the next start is the browser-style welcome notes.

Notes:

---

## L. The built apps, stage 4 (AGENTS 3.7)

Build on each computer: in `desktop/`, `npm install` once, then `npm run build` (on the Mac add `-- --identity="name of your certificate"`). The app is in `desktop/dist/`.

- [ ] **L1. Build.** *Expect:* it ends with "Built: …" and no error. On the Mac it names how it was signed.
- [ ] **L2. macOS signature.** In Terminal: `codesign --verify --deep --strict --verbose=2 "desktop/dist/Lil Bro Keep-darwin-arm64/Lil Bro Keep.app"` (or `-x64`). *Expect:* "valid on disk". *Record* the output of `codesign -dv "…/Lil Bro Keep.app" 2>&1 | grep -i authority` (it should show your certificate's name, or nothing for ad-hoc).
- [ ] **L3. Start it.** Copy the app to Applications and double-click. *Expect:* it opens, with no "damaged" or "cannot be opened" message. *Record* the exact message if there is one (and whether right-click, Open gets past it).
- [ ] **L4. Name and icon.** *Expect:* Finder, the Dock and the menu bar (macOS), or the taskbar and window title (Windows), say "Lil Bro Keep" and show the notebook icon.
- [ ] **L5. Same data as `npm start`?** *Record* whether the built app shows the same folder, remembered unlock and settings as `npm start` did (it should, if both use the same data folder: `~/Library/Application Support/Lil Bro Keep` on macOS, `%APPDATA%\Lil Bro Keep` on Windows), or starts fresh.
- [ ] **L6. The Keychain after a rebuild (macOS).** Switch on remembered unlock, quit, then build **again** with the same certificate and start the new app. *Expect:* no new Keychain permission question and no passphrase (the 36 hours are still running). *Record* what happens with an ad-hoc build for comparison.
- [ ] **L7. Camera and microphone.** In the built app use the camera and microphone buttons. *Expect:* macOS asks **Lil Bro Keep** (with the explanation text) and then both work. (Windows: the privacy settings for camera and microphone must allow desktop apps.)
- [ ] **L8. Windows.** Build and start `lil-bro-keep.exe`. *Record* whether SmartScreen warns (a locally built app usually does not), and whether the icon is the notebook (a cross-built one has the default icon). Re-run section J on the built app: remembered unlock works, and the setting's text mentions that other programs running as you could read the key.
- [ ] **L9. Updating.** Rebuild, replace the app, start. *Expect:* your folder, settings and remembered unlock are still there.
- [ ] **L10. Quit.** Cmd+Q / Alt+F4 quits completely (no process left in Activity Monitor / Task Manager), and starting it again works.

Notes:

---

## M. Re-arranging checklist items (AGENTS 5.2)

The tests drive a mouse, a simulated finger and the keyboard in a headless browser. These need a real device and a real screen reader.

- [ ] **M1. Mouse.** Open a checklist with 5 or more items. Drag an item by the six dots at the far left to another place. *Expect:* the item dims where it is, a small chip follows the pointer, a line shows where it will land, and dropping puts it there; ticked items stay ticked. Press Escape in the middle of a drag: nothing moves.
- [ ] **M2. Touch screen** (a real phone or tablet, in the browser or the desktop app on a touch laptop). Press the dots and move **without waiting**. *Expect:* the item moves with your finger; the page does not scroll under it. Then swipe on an item's **text**: *expect* the list scrolls and nothing is dragged.
- [ ] **M3. A long list.** With 30 or more items, drag one towards the bottom edge of the open note and hold. *Expect:* the note scrolls and the item can be dropped far down.
- [ ] **M4. Feel.** Is the handle easy to find and to hit with a finger (24 pixels wide)? Is it too faint (it is lighter until you point at it)? *Record* what you would change.
- [ ] **M5. Keyboard.** Tab to a handle (it is the first stop on each item). *Expect:* a focus ring. Up and Down move the item one place; focus stays on it.
- [ ] **M6. Screen reader** (VoiceOver or NVDA). *Expect:* the handle is announced as a button named "Move item up or down (drag, or press the Up and Down arrow keys)", and after each move it says "Moved to position N of M".
- [ ] **M7. Saved.** Re-arrange, close the note, reopen it, and (in folder mode) check the note's page in the folder: *expect* the new order.
- [ ] **M8. Other places.** A card in the main grid has no handle; a single-item list hides its handle; the order also survives importing/exporting.

Notes:

---

## N. The settings tabs (AGENTS 9)

- [ ] **N1. Look.** Open Settings with a folder connected. *Expect:* three tabs, Storage / Security / Advanced, the selected one underlined; each tab shows only its own settings; the dialog does not feel crowded. *Record* anything that looks cramped, and whether the dialog jumping in height between tabs bothers you.
- [ ] **N2. Where things are.** *Expect:* Storage: the folder and its choose/change button. Security: Encryption, then Locking (idle lock; on the desktop app, remembered unlock). Advanced: Rescan, Rewrite stylesheet, Disconnect. *Record* anything you looked for on the wrong tab first.
- [ ] **N3. With no folder** (browser storage only). *Expect:* no tab bar, just the storage settings.
- [ ] **N4. Phone.** On a phone-sized window or a real phone: the three tabs fit, and every tab fits the screen (scroll inside the dialog if it must).
- [ ] **N5. Keyboard.** Tab to the tab bar, use the left and right arrows, Home and End. *Expect:* focus and selection move together; Tab then goes into the shown tab's controls.
- [ ] **N6. Screen reader.** *Expect:* it announces a tab list called "Settings sections", each tab with "selected" or not (for example "Security, tab, 2 of 3"), and the panel's content after you move into it.

Notes:

---

## O. Collapsed sidebar tooltips (AGENTS 2.2)

- [ ] **O1. Hover.** Collapse the sidebar with the menu button. Hover a label's checkbox, All notes, Trash, Import, Export, Settings. *Expect:* after the browser's usual short wait, a tooltip with the name. *Record* how long the wait is, and whether you would want a faster one (a custom tooltip is possible).
- [ ] **O2. Renames and Lock.** Rename a label, then hover it again: the new name. With encryption on, hover the lock icon: its tooltip says Lock or Unlock encrypted notes, as it did before.
- [ ] **O3. Open sidebar.** Open the sidebar again and hover the same buttons. *Expect:* no tooltips (the text is beside the icon).
- [ ] **O4. Looks.** *Expect:* the collapsed sidebar looks exactly as before: icons in the same places.
- [ ] **O5. Screen reader.** With the sidebar collapsed, move through the sidebar. *Expect:* each checkbox is read with its label's name ("Work, checkbox, not checked"), not as an unnamed checkbox.
- [ ] **O1b. Only one tooltip.** Each hover shows **one** tooltip, the plain one with the name. *Expect no* second, dark rounded box (there once was one reading "1"). The dark boxes are only for the toolbar buttons in an open note (pin, bold, trash and so on).
- [ ] **O6. Keyboard.** Tab through the collapsed sidebar. *Record* that no tooltip appears on focus (only on hover); say if that matters to you.

Notes:

---

## Result

| Section | Passed | Failed | Skipped |
|---|---|---|---|
| A Folder picker and restart | | | |
| B Password prompt | | | |
| C Two devices and sync | | | |
| D Real Takeout | | | |
| E Camera | | | |
| F Microphone | | | |
| G Touch | | | |
| H Screen reader | | | |
| I Desktop app (stage 1) | | | |
| J Remembered unlock (stage 3) | | | |
| K Notes folder (stage 2) | | | |
| L Built apps (stage 4) | | | |
| M Checklist item handle | | | |
| N Settings tabs | | | |
| O Collapsed sidebar tooltips | | | |

Anything that failed or looked wrong:
