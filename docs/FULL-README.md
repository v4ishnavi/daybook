# Daybook: the full README

[← Back to the short one](../README.md)

A calendar that lives on your Ubuntu desktop and asks what you actually did today. At 1 am it tells you to go to sleep.

![The Daybook board on the desktop](board.png)

Inspired by [The Art of Being DISGUSTINGLY Locked In](https://www.youtube.com/watch?v=2Ps4v7b1lt0) by The Angry Explainer, made by claude.

## Set up

You need Ubuntu 22.04 or newer.

1. Download [`daybook-install.sh`](../daybook-install.sh) (open it, then click the download button).
2. Open a terminal and run:

   ```
   bash ~/Downloads/daybook-install.sh
   ```

That's it. It may ask for your password once, to install the parts of Ubuntu it needs. Daybook then opens by itself every time you log in.

| To do this | Do this |
| --- | --- |
| Bring it to the front | Open "Daybook" from the app menu |
| Update it | Run the newest installer again. Your entries are kept |
| Remove it | `bash daybook-install.sh --uninstall`. Your entries are kept |

## Why use it

- **You see where the day went.** Writing down each hour is harder to fool than your memory.
- **You notice why you avoid things.** "Today I avoided ___ because I felt ___" turns procrastination into something you can look at.
- **It is already there.** It sits on your desktop, so there is no app to remember to open.
- **It stays yours.** It works offline, with no account. Everything is saved on your computer.
- **it has space for the visionboard** 

## How to use it

**When you sit down:** answer the check-in. Is your phone away? Is there a notebook near you? What are you working on? Then put today's tasks on the yellow note.

| On the to-do note | Do this |
| --- | --- |
| Add a task | Type on the empty line, then press Enter |
| Tick it off | Click its box |
| Delete it | Point at the task and click the **×** on its right. Clearing the text works too |

At 7 am, anything you didn't finish moves to the new day's list by itself. Finished to-dos stay with the day you did them.

**During the day:** click today on the calendar and fill in the receipt, hour by hour. It has all 24 hours, from 7 am to 6 am the next morning. A reminder comes every 3 hours, and clicking it opens the board.

![The daily receipt](receipt.png)

**At 5:30 pm:** do 15 minutes of exercise. The timer ticks the goal off when it finishes.

**Before bed:** write down one thing you avoided and how you felt.

**After 1 am:** go to sleep, dummy. The board comes back at 7 am, when the new day starts.

![The sleep screen](sleep.png)

### Study music

The **Study music** button next to the date plays [this YouTube video](https://youtu.be/NNf9d4RfLkE?si=18b9EeOaBebI6frq) in your browser, on a page with nothing else on it. It keeps working during deep focus, when the rest of YouTube is blocked. To use another video, change `MUSIC` at the top of the script in `src/ui.html`.

### Deep focus

The **Deep focus** button starts a pomodoro timer: 50 minutes with distracting websites blocked, then a 10 minute break with everything open, over and over until you stop it.

- **To start:** click it and enter your password in the box Ubuntu shows. You are asked once per session. Daybook never sees the password.
- **If Firefox is open:** Daybook offers to close it and open it again with the same tabs, so distracting pages that were already open stop working. It never does this without asking. Private windows, downloads and half-written forms are lost, so finish those first.
- **When time is up:** it rings, and a pop-up comes to the front of your screen. At the end of a session you can start your break, see **What's new today?** or keep going for **10 more minutes**. During a session, **+10 minutes** under the button adds 10 minutes too.
- **If you ignore a pop-up:** it closes by itself after 2 minutes, so the board never stays locked.
- **To stop:** double-click it. Before you have finished 2 sessions, you have to write down why. The reason is kept with that day.
- **To choose the sites:** edit `~/.local/share/daybook/data/blocked-sites.txt`, one site per line. Instagram, WhatsApp Web, Substack, Facebook, X, Reddit, TikTok, YouTube, Netflix, Prime Video, JioHotstar, SonyLIV and more are there to begin with.

Good to know:

- It blocks websites on this computer, not apps on your phone.
- Each Substack newsletter has its own address, so add the ones you read, like `somebody.substack.com`.
- YouTube videos embedded in other websites, like course pages, may still play.
- Prime Video is blocked at `primevideo.com`. Videos inside the Amazon shop still play, because blocking those would block the whole shop. Add `amazon.in` if you want that.
- A tab that was already open may keep showing its page until you reload it.
- A VPN or proxy can get around the block.
- If a site still opens in Firefox, set **Settings > Privacy & Security > DNS over HTTPS** to Off, then clear the DNS cache at `about:networking#dns`.

Quitting Daybook or shutting down also unblocks the sites, except during the bedtime lock.

### What's new today?

The **What's new today?** button opens a page of news in five columns: AI safety, AI for science, AI for maths, AI policy, and LessWrong & blogs. It is on the board under **Study music**, and in the pop-up at the end of a focus session. It is switched off during focus, and the page closes by itself when your break ends.

![The news page](news.png)

| To do this | Click |
| --- | --- |
| See a simple explanation and the link | **Read more**. If a story has no explanation, this opens the post |
| Keep a story for later | **Save for later**. The title, source, excerpt, explanation and link move to Random thoughts |
| Look for new stories now | **Refresh** |
| Remove one story | The tick box at its top right |
| Clear the list | **Mark all as read** |

New stories are added to the list until you clear them. Each column scrolls and drops stories after two weeks. In a small window, scroll sideways to reach the last one. Anything you ticked, saved or marked as read stays gone, even if the same link is added again.

#### Where the news comes from

Out of the box, it reads the feeds of METR, Anthropic, OpenAI, Google DeepMind, Google Research, Microsoft Research, the UK AI Security Institute, Epoch AI, Mistral and NVIDIA. The LessWrong & blogs column reads the Alignment Forum, LessWrong, Redwood Research, the AI Futures Project, Zvi Mowshowitz and Import AI. From LessWrong it only takes frontpage posts about AI with at least 75 karma. New arXiv papers fill in when there is little maths news. Anthropic and the UK institute have no feed of their own, so it uses the ones made by [the Alan Turing Institute](https://github.com/alan-turing-institute/ai-rss-feeds).

- **No AI and no key.** Titles and summaries are the authors' own words, so these stories have no simple explanation. Labs' posts are sorted into topics by keywords, so one can land in the wrong column or be missed.
- **Up to 3 new stories per topic** each time it looks, and at most 2 from the same source.
- **Light on your connection.** Nothing is fetched until you open the news. Each feed is asked at most every 4 hours, or every 5 minutes if you click **Refresh**, and one that hasn't changed isn't downloaded again.
- **If a source fails,** its name shows at the bottom of the page. The others still work.

To change the sources, topics or number of stories, edit the top of `src/news.py`.

#### Use your own Google Doc

You can fill the page from a Google Doc instead, for example one that a scheduled ChatGPT task adds to. No API or script is needed.

1. Make a new Google Doc just for news. Click **Share** and set **Anyone with the link** to **Viewer**. Don't use the doc your days go to, because that one is private.
2. Have one line added per story, in this order:
   ```
   Category | Date | Source | Title | Original excerpt | Simple explanation | URL
   ```
3. In the news, click **News from a Google Doc**, paste the doc's link and click **Save**.

Lines that don't fit are skipped, so check that:

- The category contains `safety`, `science`, `math`, `policy` or `blog`.
- The date looks like `2026-12-26`.
- Each story is on one line of plain text, not in a table, with no `|` inside the text.
- The URL starts with `https://`.

<details>
<summary>A prompt for a scheduled ChatGPT task</summary>

Connect Google Drive in ChatGPT first, and run the task once by hand to check that it really writes to the doc.

```
Search for news from the last 24 hours on AI safety, AI for science, AI for maths and AI policy. Prefer original posts from labs, research groups, governments and regulators. Pick at most 3 per topic, and skip any link already in the doc.

Add them to the end of this Google Doc: [LINK]
One line per story, plain text, not a table, exactly like this:
Category | Date | Source | Title | Original excerpt | Simple explanation | URL

Category is safety, science, math or policy. Date looks like 2026-12-26. Original excerpt is one or two short sentences from the post. Simple explanation is 2 or 3 sentences in plain words on what it means. URL is the full link. Never use the | character or a line break inside a story. Don't change existing lines. If there is nothing new, add nothing.
```

</details>

<details>
<summary>Add LessWrong and blogs to that prompt</summary>

Paste this under the prompt above, and fill in the two links under "My taste".

```
ALSO ADD A FIFTH SECTION: LessWrong, the Alignment Forum and independent AI blogs.
The rules above still hold (same doc, same line format, skip links already in the doc), except where this section says otherwise. For these lines, Category is always: blog

Look back 7 days, not 24 hours, because good essays take a few days to surface. Pick 0 to 3. Zero is a good answer: never add something just to fill the section.

Where to look
- LessWrong (frontpage and curated) and the Alignment Forum
- Redwood Research, AI Futures Project, METR, Epoch AI, Anthropic's Alignment Science blog
- Zvi Mowshowitz, Import AI, Dwarkesh Patel, Helen Toner, Anton Leicht
- Anyone else, however unknown, if the piece is good enough. Follow links from the posts above to find them.

How to choose
Open and read each candidate before judging it. Never judge from a title, a search snippet or someone else's summary. If you can't open it, leave it out. Then ask: would a sharp, busy researcher send this to a friend and say "read this one"? Pick it only if it does at least one of these well:
- makes a specific claim that could turn out to be wrong, and argues for it
- shows a new result, experiment or dataset, and is honest about its limits
- gives a way of thinking that will still be useful in a year
- disagrees strongly with a popular view, including the usual LessWrong view, after stating that view fairly
- explains something hard more clearly than anything before it

Between two good ones, prefer the original over the commentary, the concrete over the sweeping, and the surprising over the agreeable. Karma and comments are hints, not proof: a quiet post can win and a popular one can lose.

Leave out
- link roundups and weekly digests, unless one part is an original argument worth reading alone. If so, say which part in the explanation
- launch posts, funding, job ads, event notices, course and fellowship announcements
- hot takes on this week's drama, vague doom or hype, and posts about the community itself
- long posts with one small idea, and text that reads as if AI wrote it
- anything on LessWrong that isn't about AI
- a story already in another section today, or the same piece posted on a second site. Link to the original

Across the picks: at most one per author, and don't choose three that argue the same thing. If you can, include one technical piece and one about strategy or ideas.

How to fill in the line
- Source: the author, then the site, like: Jane Doe, LessWrong. Keep it under 40 characters
- Date: the day the post was published
- Original excerpt: the one or two short sentences that carry the main claim, copied word for word. Not the introduction
- Simple explanation: 3 or 4 plain sentences: what it claims, the best reason to believe it, the strongest objection or weak spot, and who should read it. Explain any jargon. No praise words like "fascinating" or "must-read"

My taste (use this to break ties)
- More like: [PASTE 2 OR 3 LINKS TO POSTS YOU LOVED]
- Less like: [PASTE 1 OR 2 LINKS TO POSTS THAT BORED YOU]

Before writing, look at your picks once more and drop any you wouldn't defend.
```

</details>

Daybook only reads this doc and never changes it. It looks at most every 15 minutes, or straight away when you click **Refresh**. What you have read is remembered on your computer, so nothing needs to be deleted from the doc. While the doc is in use, the built-in feeds are paused so you don't get the same story twice. If it goes a day without changes, they take over until it changes again. To disconnect it, clear the link and click **Save**.

### Bedtime lock

After 1 am, the sleep screen has a **Lock distractions for 10 min** button. It shows the same pop-up and quote as deep focus, then blocks the same sites for 10 minutes. There is no way to stop it early: double-clicking does nothing, and quitting Daybook doesn't end it. Shutting down the computer does.

### You can't miss 2 days

If yesterday's circle isn't full, **YOU CAN'T MISS 2 DAYS!** shows under the calendar. It goes away once today's circle is full.

### Google Doc

Daybook can add each finished day to your own Google Doc, under the date: the receipt, what you avoided, the to-dos you finished and your random thoughts. A day is sent the morning after, or the next time Daybook is open and online.

1. Click **Google Doc** at the top right of the board.
2. Open your doc, then choose **Extensions > Apps Script**.
3. Paste the script that Daybook shows. It contains a private key, so only your Daybook can write to the doc.
4. Click **Deploy > New deployment**, choose **Web app**, and set **Who has access** to **Anyone**. Allow access when Google asks. It warns that the app isn't verified because you wrote it: choose **Advanced**, then **Go to** your project.
5. Paste the **Web app URL** into Daybook and click **Connect**.

If you fill in or change a day after it was sent, Daybook sends it again a few seconds after you close its receipt, and the old entry in the doc is replaced.

If you set this up before 25 December, update the script once so it can replace entries: click **Google Doc**, copy the script again and paste it over the old one. Then choose **Deploy > Manage deployments**, click the pencil, set **Version** to **New version** and click **Deploy**. The link stays the same. Back in Daybook, click **Save** in the Google Doc window.

Days from before you connected are not sent. To stop, click **Google Doc**, then **Stop sending to Google Docs**. If the power goes out during a session, the button says **Unblock sites** the next time Daybook opens.

### How a day gets coloured in

- The **left half** fills when you exercise.
- The **right half** fills when your sheet is done: at least 3 hours logged and one complete "I avoided" line.
- Do both and the circle is full. Full days in a row make a streak.

### Insights

The Insights page shows what you avoid most, how you felt, where your hours go, and what tends to go together. The **Deep focus** card counts your sessions, minutes focused, extra 10 minutes, bedtime locks, and why you stopped early. "Export CSV" saves every day to your Downloads folder, one row per day.

![The Insights page](insights.png)

*The screenshots use made-up data.*

## How it works

| File | What it does |
| --- | --- |
| `src/ui.html` | The whole board: layout, colours, timers, insights. Plain HTML, CSS and JavaScript |
| `src/daybook.py` | The desktop window (GTK and WebKit). It keeps the board behind your other windows, saves your entries, and sends notifications |
| `src/news.py` | Fetches the news, sorts it into topics and remembers it |
| `src/focus_hosts.py` | The only part that runs as root, and only during deep focus. It adds the blocked sites to `/etc/hosts` and takes them out again |
| `build.py` | Packs the source and fonts into `daybook-install.sh` |

The board checks the clock once a minute, or once a second while a timer runs, to save battery. That is what changes the colours, starts the new day at 7 am, sends reminders and shows the sleep screen. There is no server. The news is the only thing Daybook fetches by itself, and only when you open it. Your entries only leave your computer if you connect a Google Doc.

Your entries are saved as plain JSON files in `~/.local/share/daybook/data`. Copy that folder to back them up.

### Change it

The times, the hours needed for a full sheet, and the quotes are at the top of the script in `src/ui.html`. The focus, break, extra-time and bedtime-lock lengths are at the top of `src/daybook.py`. After editing, run:

```
python3 build.py
bash daybook-install.sh
```

To see the board at another time of day:

```
pkill -f daybook.py
DAYBOOK_NOW=2026-12-22T01:30 python3 ~/.local/share/daybook/daybook.py

```

## Fonts

Gabarito, Shantell Sans, DM Mono and Dela Gothic One are used under the SIL Open Font License. Their licences are in [`fonts/`](../fonts).
