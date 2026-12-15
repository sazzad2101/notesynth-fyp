"""
The "?" button (3 Nov 2026), just above the bug button on every screen: what each feature on THIS page does,
written for whoever is looking (student, lecturer or admin). The long "this does that" lines that used to sit on
the pages themselves live here now, so the pages stay clean and the explanation is always one click away.

To change a help text: edit HELP below. Keys are (role, page) or (role, page, sub-view).
"""
import streamlit as st

# ------------------------------------------------------------------ students (class reps see the same, plus "rep")
STUDENT = {
    "classes": """**My classes**
- **Join a class:** type the join code from your lecturer or class rep. The lecturer or a class rep approves you.
- **Open** a class to write your notes for each week and read the class notes.
- **Archive** only hides a class from your list; it keeps running. **Back in Active** brings it back.
- When a lecturer **ends** a class it becomes read-only and is kept for one year. Your own notes stay yours.""",

    ("class", "personal"): """**Personal** - your own notebook page for each week
- Pick a week, click the page and write. It saves by itself.
- **Formatting:** **B** bold, *I* italic, **H** heading, **•** list - or type `# ` for a heading and `- ` for a list.
- **Keep something private:** select the text and right-click (on a phone or tablet: tap **Options**), then
  **Don't share this**. Private text stays on your page and never reaches the class notes.
- **Photo** (on the page): puts a photo of your handwritten notes where your cursor is - you can also paste or
  drag one in - and you keep writing below it. **Hover** it (on a phone or tablet: **press and hold**) to see the
  text NoteSynth read from it; that text goes into the class notes by itself. **Click** it (or hold) to correct a
  misread word or remove the photo. Backspace next to a photo marks it; a second Backspace removes it.
- **⇪ Add a PDF or Word file:** its text goes into your page, where you can edit it - typed text, handwriting
  (tablet notes, scans) or both. For lecture slides you wrote on, tick **keep only what I wrote** to leave the
  printed slide text out.
- **Long files (6 pages or more):** you first choose which pages go to which week or topic (NoteSynth suggests
  ranges from headings like "Lecture 3"); only those pages are read. **Files on this page** lets you remove one.
- **⚙** changes the paper (plain, ruled, squared and more) - only for you, and only in this class. **⋯** stops
  sharing the whole page, or deletes it.
- Personal remarks ("so tired today") are left out of the class notes automatically.""",

    ("class", "synth"): """**Synthesised** - the class notes for the week, combined from everyone's shared notes
- That includes the text read from photos on everyone's pages, and from PDF and Word files they added.
- Every sentence was checked against what students wrote. Nothing is added from outside, and names are never shown.
- **Yellow:** classmates' notes disagree here. Both versions are shown; NoteSynth doesn't pick a side.
- **Dotted underline:** only one student wrote this down.
- **Flag** something that isn't a real note (wrong page, a joke): select it, right-click (on a phone: tap
  **Options**), **Flag this**. Your class rep looks at it. A point that's simply wrong is a disagreement - don't flag it.
- **Drawings:** diagrams and sketches in classmates' photos and files (an anatomy diagram, a floor plan, a graph)
  appear next to the point they belong to. They're found automatically; doodles are left out. Only the drawing is
  shown, never the rest of anyone's page. **Drawn by 3 students** means three classmates drew the same thing.
  **Click a drawing** to see it bigger, look at the other students' versions, or flag it (badly cut out, not about this
  class). A drawing is shown with a little of the page around it so labels at the edge aren't cut off; the rest of
  the page is never shown to anyone. Your own drawing: click it and choose **Don't use my drawing** to take it out
  (Settings → Use my drawings in the class notes switches off all of them).
- The notes update by themselves; **Update class notes** checks for classmates' latest changes right now. While
  they're being combined, the words glow; it takes about a minute.""",

    ("class", "tasks"): """**Tasks** - what your lecturer posted for each week (readings, exercises, deadlines).
- New tasks are counted on the tab. Hand work in through your university's usual system.""",

    ("class", "questions"): """**Ask** - ask your lecturer anonymously
- Your lecturer never sees who asked. Answers come back here.
- **Reword my question** (on by default) rewrites it in plain neutral English so your writing style can't give you
  away. You see the reworded version before it's sent and can change it.
- **Answered for the whole class:** answers your lecturer gave everyone - including answers to points where the
  class notes disagree.
- A question that may contain inappropriate words is shown hidden to others (eye icon). You always see your own.
- You can delete your own question.""",

    ("class", "liveqa"): """**Live Q&A** - the live question sessions of this class, saved after each lecture
- Every question is kept, still anonymous: answered in class, answered by your lecturer in writing, or not answered.
  Answers your lecturer marked **important** are in the amber box with a star. Hidden and inappropriate questions
  aren't kept.
- Newest session first; each shows the week or topic it was about (or just the date). **Important answers only**
  shows only the answers marked important.""",

    ("class", "qol"): """**QoL (quality of learning)** - for each topic your lecturer lists, say whether you **got it** or
**still have issues**.
- It's anonymous: your lecturer only sees how many chose each answer. Change your answer any time.""",

    "notes": """**Personal notes** - your own private notes app: lists, to-dos, ideas, anything.
- They don't belong to a class: nothing here goes into class notes, study aids or search, and nobody else sees them.
- **New note** starts one; **Pin** keeps it at the top; **Find a note** searches them.
- The time on each card is when you last changed it.""",

    "search": """**Search** - one box across your classes
- **Class notes:** what everyone in a class can read.
- **My class pages:** your own pages, including the lines you keep private (only you see those) and the text read
  from your photos and files.
- **Ask:** your own anonymous questions, and answers your lecturer gave the whole class.
- Personal notes are searched in Personal notes. Choose a class and what to look in with the two boxes.""",

    "study": """**Study aids** - made from your class's checked notes only, nothing from outside the class
- **Key points:** the points that matter most for revision, picked from your class's checked notes only and each
  checked against them. Points the class disagrees on are listed separately with both versions, as students wrote
  them - check your slides or ask your lecturer.
- **Flashcards:** question first, answer on click. Every answer is checked against the notes.
- **Summary:** a short summary; each sentence is checked against the notes.
- Choose one week or all weeks. **Ask** looks across every week of the class; only you see your questions and
  answers. Got a bigger question? Ask **NoteGenie** in the sidebar.
- There's a daily limit on AI use per account; it starts again the next day.""",

    "genie": """**NoteGenie** - answers questions from your class's checked notes only, and says which weeks it used
- **New chat** starts a conversation; follow-up questions remember the last few turns.
- Ask about a week ("What are the main ideas of Week 2?") or anything across the class.
- If the notes don't cover it, NoteGenie says so - then **Ask your lecturer anonymously**.
- Only you can see your chats. Rename or delete them from the chat's menu.
- There's a daily limit on AI use per account (it keeps NoteSynth's costs safe); it starts again the next day.""",

    "live": """**Live questions** - ask during a lecture without putting your hand up
- Questions are anonymous - nobody sees who asked. One question every few seconds per person. Classmates can press
  **Me too** on a question they also want answered.
- When your lecturer marks a question answered, say whether the answer helped.
- **Pulse check:** when your lecturer asks "Got it? / Lost?", answer anonymously; you can change your answer while
  it's open.
- Your lecturer can answer out loud (**Answered in class**) or **type** an answer; one marked **important** is in the
  amber box with a star. When the session ends the questions are saved (never who asked): **Past sessions** below, and the class's
  **Live Q&A** tab.
- **Notifications:** turn them on to be told when your lecturer starts live questions (Settings → Notifications).""",

    "downloads": """**Download Centre** - everything you can download, in one place
- **Classes:** one or several. **Include:** **My notes** (your own pages, with photos; your "Don't share" lines are
  included but marked [private]), **Synthesised** (the combined class notes as you see them - no names; points classmates disagree on are
  highlighted in light red, with the different versions under them), **Live Q&A** (the
  saved live sessions and typed answers), **Ask** (your questions to the lecturer and answers for the whole class).
- **Weeks / Topics:** all, or choose some. Live sessions with no week or topic are included when you choose All.
- **Format:** PDF (to read or print), Word (to edit) or Markdown (for Notion, Obsidian...; a ZIP when there are
  pictures). **Prepare and Download** makes ONE file and saves it to your Downloads.""",

    "rep": """**Manage classes** (class rep)
- **Join code:** give it to classmates; make a new one if it leaks. **Show full screen** shows it with a QR code.
- **Waiting to join:** approve or decline classmates who used the code.
- **Weeks / Topics:** organise the class by weeks or by topics, rename them and add new ones. Student counts are how many classmates wrote notes that week - never who.
- **Flagged:** points classmates flagged as not real notes (a photo of the wrong page, a joke, something from
  another class). **Remove** rebuilds that week without it (the writer keeps it on their own page); **Keep** leaves
  it. Nobody is told who wrote or flagged it.
  Flagged **drawings** show the picture; **Remove** takes the drawing out of the class notes straight away.""",
}

LECTURER = {
    "teach": """**My classes** - one card per class (22 Nov: everything about a class is one click from here).
- The tags say what is waiting: **questions**, **join requests**, members from **another university**, topics students
  keep asking about, and **Live now**.
- **Open** shows the class with its tabs. **Start live** opens its Live tab with this week chosen. **Join code** shows
  the code (with **Full screen** for the projector and **New code**). **Answer questions** and **Join requests** go
  straight to them.
- **Create a class** at the top.
- **Ended:** classes you ended (read-only, kept for one year).""",

    ("teach", "overview"): """**Overview** (one class)
- **Taking part:** the share of students who wrote notes in the latest week with notes.
- **Charts:** taking part, what the class notes hold, and disagreements over the weeks. Hover a bar for the numbers.
- **Weeks worth checking:** weeks where few students contributed, or where points came from only one student - a
  point that didn't land, or a minor one.
- **Where your class does not agree:** both versions with how many students wrote each. **Answer for the whole
  class** posts your answer to every student (Ask tab → Answered for the whole class), with nobody shown as
  having asked. NoteSynth can't tell which side is right.
- You see class-wide figures and disagreements only - never students' notes, who wrote what, or who hasn't written.""",
    ("teach", "questions"): """**Questions** (this class)
- **Waiting for you:** anonymous questions from students. You never see who asked. Type an answer and choose
  **This student only** or **The whole class**, then **Send answer**.
- **Report or delete:** **Report and hide** an abusive question (repeated reports pause that account's anonymous
  questions); **Restrict** stops whoever asked from asking more for 1-3 weeks (you still won't know who);
  **Delete for good** removes it.
- **Restricted askers:** each restriction with **Lift now**. **Hidden by you:** reported questions, with **Unhide**.
- **Topics needing attention:** what students keep asking NoteGenie, grouped into topics. A topic appears only when
  at least 3 different students asked; examples are reworded and carry no names. **Mark as retaught** takes it off.
- You never see any student's own NoteGenie chat.""",
    ("teach", "live"): """**Live questions** (lecturer)
- **Start live questions** for a class (for this lecture - they turn off by themselves after 3 hours); enrolled
  students get a notification and can ask anonymously.
- **Show on projector** opens the questions full screen in a new tab (hidden questions stay hidden there).
- **Start live questions:** choose the week or topic the lecture is about, or tick **No week or topic** - then the
  date says when it was.
- Questions are sorted by **Me too** votes. **Answered in class** marks one you answered out loud; **Type answer**
  writes the answer - students see it at once. Tick **Mark as important** for the answers that matter most: they get
  the amber box with a star, and students can filter to them. Either way students can say whether the
  answer helped.
- **Past sessions:** when a session ends its questions are saved, still anonymous (hidden and inappropriate ones
  are not). You can add or edit a typed answer later. Students find them here and in the class's **Live Q&A** tab.
- **Pulse check:** ask "Got it? / Lost?" and see the split - anonymous.
- **Restrict** stops whoever asked a question for the rest of the session or 1-3 weeks; you never learn who.
- **End live questions** saves the session (questions, Me-too counts, answers, pulse checks) - never who asked.""",
    ("teach", "classwork"): """**Classwork** - opens on this week
- **Instructions for this week** ("Read chapter 3 before Thursday's lab").
- **New task:** an assignment, a class task or a question, with an optional due date. Post only: students hand work
  in through the university's usual system. **All weeks** lists every task.""",
    ("teach", "qol"): """**QoL** (quality of learning)
- **Results:** for each week's sub-topics, how many students marked **Got it**, **Still have issues**, or didn't answer.
  Counts only, never who.
- **Set up sub-topics and schedule:** list a few sub-topics per week, and choose when Week 1 opens (each next week opens
  7 days later), or open a week by hand with **Open now**. Classes organised by topic open each topic by hand.""",
    ("teach", "settings"): """**Class settings**
- **Members and access:** the **join code** (Full screen, New code), **class reps** (up to 3: they approve join
  requests, name the weeks and review flagged notes - you never read students' notes), whether students from **other
  universities** may ask to join, **waiting to join** (Approve / Decline), members, and removed students (Unblock).
- **Weeks / Topics:** organised by weeks or by topics, the titles, and **Add a week**.
- **Hand over or end:** offer the class to a colleague (it moves with everything in it once they accept), or **End
  class** (read-only for everyone, kept for one year).""",
    "todo": """**To do** - everything waiting for you, across all your classes
- **Anonymous questions:** answer right here (this student only, or the whole class). **More options** (report,
  restrict, delete) opens the class's Questions tab.
- **Asking to join a class:** Approve or Decline.
- **Colleagues waiting for lecturer approval** (at your university) and **classes offered to you** by a colleague.
- **Worth a look:** topics students keep asking about, and members from another university. These don't count in the
  number next to To do.""",
    "downloads": """**Download Centre** - the class report
- **Report:** taking part each week, weeks worth checking, where the class disagrees (with the answers you posted),
  QoL results, topics needing attention, every live session with its questions and typed answers, and your tasks.
  Everything is ticked; untick what you don't need.
- Class-wide figures only - never a student's notes, name or per-student number.
- **Format:** PDF, Word or Markdown. **Numbers (.csv)** gives the figures per week as a spreadsheet (Excel, Numbers).""",
}


ADMIN = {
    "approvals": """**Lecturer approvals** - requests for lecturer access across all universities
- People ask from **Create account -> Lecturer access**, with no password. Each request shows the university,
  department, the backup email (confirmed with a code) and **View staff ID** (the photo is deleted once approved).
  **Approve** asks you to confirm first.
- Approving emails an **activation link** to both their university and backup email (works once, for 7 days). They
  choose a password from it and are signed in. Until then the request shows **Not activated yet** under Approved;
  **Resend link** sends a new one (they can also use "Forgot password?"). Declining tells both addresses.
- Once a university has one verified lecturer, that lecturer can approve colleagues at the same university.
  **Approved by** shows that chain. Every decision is recorded, and access can be withdrawn later.
- **Declined** keeps the reason; **Reconsider** puts a request back under Waiting. **Withdraw access** removes lecturer
  status.""",
    "verify": """**Email verification**
- Students whose 6-digit confirmation code never arrived (some university mail systems block it). They see
  **Request manual verification** after pressing "I haven't received my code" twice.
- Each request shows the name, email, university and the student ID number they typed. **View student ID** opens the
  photo of their card - check that it matches.
- **Approve** (asks you to confirm) confirms the account: they can sign in straight away, and the photo is deleted.
  **Decline** can give a reason the student sees; they can send a new request. **Reconsider** puts a declined
  request back under Waiting.""",
    "universities": """**Universities** - which email addresses can sign up, and which university each belongs to
- Each university's classes, notes and searches are kept separate; nobody at one university sees anything from
  another, unless a lecturer lets students from other universities join a class.
- New students from universities in the world list are put in their university automatically; it appears here the
  first time someone signs up from it.
- **Needs review:** sign-ups from email domains in neither list. **Add university** lets them sign up; **Reject**
  dismisses the request.
- **Edit** renames a university or changes its email domains (a domain also covers its sub-domains).""",
    "usage": """**Usage** - storage first, then a few numbers, then each university
- **Storage used by NoteSynth:** notebook photos and files, the database, profile pictures, staff and student ID photos,
  data exports and bug screenshots, measured on the server's disk (at most every 10 minutes). The bar shows each part
  of the whole disk and how much is free. To do warns you when the disk is more than 80% full.
- **Storage, last 8 weeks:** one point per week, kept from the day this page was first opened.
- **Model spend:** class-notes builds only, from token counts at DeepSeek's list price.
- **By university:** click a row to open that university. Storage there is its people's files (the shared database is
  not split by university).""",
    "emails": """**Emails** - every email NoteSynth sent in the last 90 days, by university
- One row per university with its email count, the last one and how many failed. **Show emails** opens its list,
  with filters for the kind and status and a search by address. **View** shows the email as it was sent.
- Codes and links are never stored (they show as [code hidden] / [link hidden]), so nobody can use them from here.
- **Sent** means the email server (Brevo) accepted it. Whether it reached the inbox is shown only in Brevo.""",
    "activity": """**Activity** - who is using NoteSynth (system administrator only)
- **Active users:** registered users with a device active in the last 15 minutes, one row per device: device and
  browser, how they signed in, IP address (and the one they signed in from, if it changed), approximate place and time
  zone. **Devices** shows all of that person's devices - signed in now, earlier ones and failed sign-ins - and
  **Sign out** ends one device straight away.
- **Guest activity:** visitors who aren't signed in, each with an anonymous label (Guest 4F2A), the page they're on
  now and the pages before it.
- **Past activity:** earlier sign-ins (90 days), failed sign-ins (30 days) and guest visits (30 days). A guest who then
  signed up or signed in shows who they became.
- **Possible password guessing:** one IP address with 10+ failed sign-ins on 3+ accounts in the last hour.
- Only sign-in and visit details - never anyone's notes, questions or chats. Places are approximate (often the
  internet provider's city). Visitors are told on the home page and the sign-up page.""",
    "todo": """**To do** - only what needs you. When it's empty, nothing does.
- **Lecturer approvals:** one row per university with how many are waiting. **Check and approve** opens that
  university's requests: **Staff ID** shows the photo, **Approve** asks you to confirm first, **Decline** can keep a
  reason. Approving emails an activation link to both their emails. A verified lecturer at that university can also
  approve colleagues.
- **Email verification requests:** students whose code never arrived sent their student ID; **Check** opens them.
- **Unknown email domains:** sign-ups from domains in no list. **Add university** lets them sign up; **Reject**
  dismisses it.
- **Emails that failed to send:** **Send again** makes a fresh code, reset or activation link (the old one was never
  stored); **Dismiss** removes it from To do. It stays in System -> Emails.
- **Bug reports** and a **storage** warning past 80% also appear here.""",
    "unis": """**Universities** - which email addresses can sign up, and everything about one university
- New students from universities in the world list are put in their university automatically; it appears here the
  first time someone signs up from it. **Add a university** for one that isn't in the list.
- **Open** a university: **Overview** (storage, people, active in the last 7 days, spend), **People** (lecturers with
  who approved them, **Devices**, **Resend link**, **Withdraw access**, and declined requests with **Reconsider**;
  students with their classes and last active), **Classes**, **Emails** (that university's email log) and
  **Settings** (name and email domains; a domain also covers its sub-domains).
- Names, emails and classes only - never anyone's notes, questions or chats.""",
    "bugs": """**Bug reports** - what people reported with the bug button, with the page they were on and their browser.
Only you (the system administrator) see these.""",
}

COMMON = {
    "settings": """**Settings**
- **Theme colour:** buttons, the open tab and the selected week. In dark mode each colour is the same shade, only
  brighter, so it stays easy to read on black.
- **Background:** what sits behind the glass - one for light mode, one for dark mode (switch Dark mode to choose the
  other one).
- **Dark mode:** also in the menu under your picture (top-right).
- **App font:** NoteSynth's own words - menus, tabs, buttons, headings. **Notes font:** everything you study - your
  notebook, the class notes, tasks and questions.
- **Back to the default look:** the first fonts, colour and backgrounds. Light or dark stays as it is.
- **Live question notifications** (students): be told on this device when live questions start in one of your
  classes. Turn it on separately on each device you use.
- **Use my drawings in the class notes** (students): on by default - diagrams and sketches in your photos and files
  are found automatically and shown next to the point they belong to (only the drawing, never the rest of your page
  or your name). Switch it off to keep all your drawings out; to take out just one, click it in the class notes.""",
    "profile": """**Profile & security**
- **Profile picture:** press **Add photo** (or your picture) to choose a photo from this device. It's cropped to a
  square, and only you see it - other students never see who wrote what.
- **Password:** changing it signs your other devices out. Forgot it? Sign out and use **Forgot password?** on the
  sign-in page. **Two-step verification:** add an authenticator app code when signing in, and keep
  the recovery codes somewhere safe. **Passkeys:** sign in with Touch ID, your phone or a security key - no password and no app code (your device and
  your fingerprint or PIN are already two steps). You can add one for each device.
- **Confirm your email** (only if that box appears): press **Send me a code** and type the 6-digit code from the
  email. Forgot your password? Use **Forgot password?** on the sign-in page: we email a one-time link (1 hour).
- **Devices → Signed in:** every device signed in to your account - phone, tablet or computer, browser, IP address
  and its approximate place, the device's time zone, and when it was last active. **Sign out** any device you don't
  recognise (it's signed out straight away), or **Sign out all other devices**. Then change your password. Times are
  in your own time zone; IP places are approximate (often the internet provider's city); an iPad may show as a
  Computer.
- **Devices → Failed attempts:** sign-ins to your account that didn't get through in the last 30 days, and where they
  stopped: wrong password, the robot check, wrong two-step code, stopped at two-step verification (someone had your
  password), wrong email code, or a passkey that wasn't accepted. A wrong password now and then is usually just you;
  if you see attempts you don't recognise, change your password and turn on two-step verification.
- When your account is signed in on a **new device**, we email you the time, IP, device and a map.
- **Download my data:** a copy of everything in your account as one ZIP (notes with photos, files, personal notes,
  chats, questions, your classes' notes, account details; open "Open me.html" inside to read it in a browser). For
  your safety the download link is **emailed** to you - it's never shown in NoteSynth - and works for 7 days and 3
  downloads. This page only shows whether it's being prepared or has been sent (it usually takes a minute). Can't
  find the email? Check your spam folder.
- **Delete my account** (at the bottom): we email you a 6-digit code; once you type it and confirm, your account is
  deleted in **7 days**. Until then everything works and a red banner shows the date with **Cancel deletion**. We
  email a reminder the day before, and a last email when it's done. Everything in the account is erased for good;
  your notes leave the class notes. Lecturers: hand your classes to a colleague first (the class → Class settings → Hand over or end), or they end
  and stay read-only for the students.""",
    "waiting": """**Lecturer access** - your request is waiting for the administrator or a verified lecturer at your
university. Add or change your staff ID photo here while you wait. Only the administrator and verified lecturers at
  your university see it, and it's deleted once you're approved.""",
}


def _text(user) -> str:
    page = st.session_state.get("page") or st.session_state.get("_home_page") or ""
    if page in COMMON and page != "waiting":
        return COMMON[page]
    role = user.get("role")
    if role == "admin":                                   # 6 Dec: System -> the help for the tab that is open
        if page == "sys":
            tab = st.session_state.get("vt-sys") or st.session_state.get("_last-vt-sys") or "usage"
            return ADMIN.get(tab, "")
        if page == "todo" and str(st.session_state.get("adm_sub") or "").startswith("approve"):
            return ADMIN["approvals"]
        if page == "todo" and st.session_state.get("adm_sub") == "manual":
            return ADMIN["verify"]
        return ADMIN.get(page, "")
    if role == "lecturer":
        if user.get("lecturer_status") != "approved":
            return COMMON["waiting"]
        cid = st.session_state.get("dash_class")
        if page == "teach" and cid:                       # 22 Nov: one class - the help for the tab that is open
            tab = st.session_state.get(f"vt-cw-{cid}") or st.session_state.get(f"_last-vt-cw-{cid}") or "overview"
            return LECTURER.get(("teach", tab), LECTURER[("teach", "overview")])
        return LECTURER.get(page, "")
    if page == "class":
        cid = st.session_state.get("class_id")
        v = st.session_state.get(f"seg-{cid}") or st.session_state.get(f"_last-seg-{cid}") or "personal"
        return STUDENT.get(("class", v), STUDENT[("class", "personal")])
    return STUDENT.get(page, "")


def help_button(user):
    """The "?" just above the bug button. Shows nothing when a page has no help text."""
    text = _text(user)
    if not text:
        return
    with st.container(key="ns-help"):
        with st.popover(":material/help:"), st.container(key="ns-helptext"):
            st.markdown(text)
