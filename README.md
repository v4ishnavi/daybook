# Daybook

A calendar that lives on your Ubuntu desktop and asks what you actually did today. At 1 am it tells you to go to sleep.

![The Daybook board on the desktop](docs/board.png)

Inspired by [The Art of Being DISGUSTINGLY Locked In](https://www.youtube.com/watch?v=2Ps4v7b1lt0) by The Angry Explainer, made by claude. 

## Set up

You need Ubuntu 22.04 or newer.

1. Download [`daybook-install.sh`](daybook-install.sh) (open it, then click the download button).
2. Open a terminal and run:

   ```
   bash ~/Downloads/daybook-install.sh
   ```

That's it. It may ask for your password once, to install Ubuntu's web display library. Daybook then opens by itself every time you log in.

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

**When you sit down:** answer the check-in. Is your phone away? Is there a book near you? What are you working on? Then put today's tasks on the yellow note.

**During the day:** click today on the calendar and fill in the receipt, hour by hour. A reminder comes every 3 hours, and clicking it opens the board.

![The daily receipt](docs/receipt.png)

**At 5:30 pm:** do 15 minutes of exercise. The timer ticks the goal off when it finishes.

**Before bed:** write down one thing you avoided and how you felt.

**After 1 am:** go to sleep, dummy. The board comes back at 7 am, when the new day starts.

![The sleep screen](docs/sleep.png)

### How a day gets coloured in

- The **left half** fills when you exercise.
- The **right half** fills when your sheet is done: at least 3 hours logged and one complete "I avoided" line.
- Do both and the circle is full. Full days in a row make a streak.

### Insights

The Insights page shows what you avoid most, how you felt, where your hours go, and what tends to go together. "Export CSV" saves every day to your Downloads folder, one row per day.

![The Insights page](docs/insights.png)

*The screenshots use made-up data.*

## How it works

| File | What it does |
| --- | --- |
| `src/ui.html` | The whole board: layout, colours, timers, insights. Plain HTML, CSS and JavaScript |
| `src/daybook.py` | The desktop window (GTK and WebKit). It keeps the board behind your other windows, saves your entries, and sends notifications |
| `build.py` | Packs the source and fonts into `daybook-install.sh` |

The board checks the clock every second. That is what changes the colours, starts the new day at 7 am, sends reminders and shows the sleep screen. There is no server, and nothing is sent anywhere.

Your entries are saved as plain JSON files in `~/.local/share/daybook/data`. Copy that folder to back them up.

### Change it

The times, the hours needed for a full sheet, and the quotes are at the top of the script in `src/ui.html`. After editing, run:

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

Gabarito, Shantell Sans, DM Mono and Dela Gothic One are used under the SIL Open Font License. Their licences are in `fonts/`.

**things i wanna add**
- launch to a study music youtube video
- a deep focus mode which shuts down/ blocks distracting websites (from /hosts/) and launches a pomodoro timer. 
