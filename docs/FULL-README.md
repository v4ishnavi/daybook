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

Quitting Daybook or shutting down also unblocks the sites. If the power goes out during a session, the button says **Unblock sites** the next time Daybook opens.

### How a day gets coloured in

- The **left half** fills when you exercise.
- The **right half** fills when your sheet is done: at least 3 hours logged and one complete "I avoided" line.
- Do both and the circle is full. Full days in a row make a streak.

### Insights

The Insights page shows what you avoid most, how you felt, where your hours go, and what tends to go together. "Export CSV" saves every day to your Downloads folder, one row per day.

![The Insights page](insights.png)

*The screenshots use made-up data.*

## How it works

| File | What it does |
| --- | --- |
| `src/ui.html` | The whole board: layout, colours, timers, insights. Plain HTML, CSS and JavaScript |
| `src/daybook.py` | The desktop window (GTK and WebKit). It keeps the board behind your other windows, saves your entries, and sends notifications |
| `src/focus_hosts.py` | The only part that runs as root, and only during deep focus. It adds the blocked sites to `/etc/hosts` and takes them out again |
| `build.py` | Packs the source and fonts into `daybook-install.sh` |

The board checks the clock every second. That is what changes the colours, starts the new day at 7 am, sends reminders and shows the sleep screen. There is no server, and your entries are never sent anywhere.

Your entries are saved as plain JSON files in `~/.local/share/daybook/data`. Copy that folder to back them up.

### Change it

The times, the hours needed for a full sheet, and the quotes are at the top of the script in `src/ui.html`. The focus and break lengths are at the top of `src/daybook.py`. After editing, run:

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
