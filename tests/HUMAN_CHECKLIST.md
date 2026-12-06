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

**Before you start:** use **desktop Chrome**. Use a scratch notes folder inside a synced folder (for example `Dropbox/Keep-Test`), never your real notes. Have a throwaway passphrase ready (about five random words).

---

## A. Real folder picker and remembering the folder (AGENTS 1.5, 3.5)

The tests attach a private browser file system and replace the stored-handle lookup, so the real path is never exercised.

- [ ] **A1. Choose a folder.** Settings → Choose notes folder… → pick a new empty sub-folder of your synced folder. *Expect:* the set-up encryption dialog comes first; after you finish it, the app offers to copy your notes in or start empty.
- [ ] **A2. Chrome refuses protected folders.** Try Documents, Desktop or Downloads themselves. *Expect:* Chrome refuses them, and the app does not break or lose the notes it already has.
- [ ] **A3. Remembered across a restart.** Add a note, close Chrome completely, reopen `index.html`. *Expect:* the app finds the remembered folder, asks for the passphrase (or shows the *Click anywhere to reconnect* banner with a saved copy of your notes), and the note is there.
- [ ] **A4. Reconnect after permission is dropped.** In Chrome's site settings for the page, revoke the folder permission, reload. *Expect:* the saved copy shows with the reconnect banner (or the full-page Reconnect prompt if there is no saved copy). One click reconnects.
- [ ] **A5. Disconnect.** Settings → Disconnect. *Expect:* the app restarts with the two welcome notes, and **the folder's files are untouched** (check in Finder / Explorer).
- [ ] **A6. Files on disk look right.** Open the folder. *Expect:* `index.html`, `styles.css`, `vault.json`, `actions.log`, numbered sub-folders of notes, and attachments as `.enc` files. Open one note page in a browser: only dates, colour and pin state are readable.

Notes:

---

## B. Browser's "save this password?" prompt (AGENTS 6.2, 5.x encryption dialogs)

The page cannot write to a keychain; it only gives the browser a normal password form to offer to save.

- [ ] **B1. After set-up.** Set up encryption with a passphrase. *Expect:* Chrome offers to save a password, and the **recovery key is not offered** for saving.
- [ ] **B2. Autofill on unlock.** Accept the offer, lock, then unlock. *Expect:* Chrome can fill in the passphrase. The hidden username field does not show or take focus.
- [ ] **B3. Decline.** Repeat B1 and choose *Never*. *Expect:* nothing else breaks, and the dialogs still work.
- [ ] **B4. Change passphrase.** Settings → Encryption → Change passphrase. *Expect:* Chrome offers to **update** the saved password, not add a second one.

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

Anything that failed or looked wrong:
