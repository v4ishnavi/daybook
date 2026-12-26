![Daybook: a calendar that asks what you actually did today](docs/banner.png)

A colourful calendar that lives on your Ubuntu desktop, asks what you *actually* did today, and yells at you to sleep at 1 am. 😴

![The Daybook board](docs/board.png)

## 🚀 Get it

You need Ubuntu 22.04 or newer.

1. Download [`daybook-install.sh`](daybook-install.sh) (open it, then click the download button).
2. Run this in a terminal:

   ```
   bash ~/Downloads/daybook-install.sh
   ```

Done! It opens by itself every time you log in. 🎉

## 🌈 What's inside

![Six cards: Receipt, Deep focus, Study music, To-dos, Calendar, Bedtime](docs/features.png)

| | |
| --- | --- |
| 🧾 **Receipt** | Write down all 24 hours. Your memory lies, the receipt doesn't. |
| 🍅 **Deep focus** | 50 minutes on, 10 minutes off. Instagram, YouTube, Netflix and friends are blocked. It rings when time's up, and **+10 minutes** buys you more. |
| 🗞️ **What's new today?** | A few points on AI safety, AI for science, AI for maths and AI policy, straight from the labs or from your own Google Doc. Off limits during focus. |
| 🎧 **Study music** | One click, one lofi video. It still plays while YouTube is blocked. |
| ✅ **To-dos** | Type to add, tick when done, press **×** to delete. |
| 📅 **Calendar** | Exercise fills half the circle, your receipt fills the other half. Miss a day and it shouts **YOU CAN'T MISS 2 DAYS!** |
| 📊 **Insights** | See what you keep avoiding, why, and how much you actually focused. |
| 📝 **Google Doc** | Each morning, yesterday's receipt, finished to-dos and random thoughts land in your Google Doc. |
| 🌙 **Bedtime** | After 1 am the whole board says GO TO SLEEP DUMMY, and offers a 10-minute lock you can't escape. 🔒 |

## 📸 See it all

### 🧾 The receipt

All 24 hours, plus the thing you avoided and how it made you feel.

![The daily receipt, with 24 hours to fill in](docs/receipt.png)

### 📊 Insights

Your habits, in colour.

![The Insights page, with charts of what you avoid and where your hours go](docs/insights.png)

### 🍅 Deep focus

A little pep talk before it blocks all distracting websites for a session of deep focus.

![The deep focus pop-up, with a quote and a button to restart Firefox](docs/focus.png)

### 🗞️ What's new today?

Break-time news in five columns: AI safety, science, maths, policy, and LessWrong & blogs. **Read more** explains it simply, **Save for later** sends it to your random thoughts, the tick box removes it, **Refresh** looks for more, and **Mark all as read** clears the lot.

![The news page, with columns by topic](docs/news.png)

### 🌙 Bedtime

It is not asking. Hit **Lock distractions for 10 min** and the scrolling stops, no take-backs.

![The sleep screen, which says GO TO SLEEP DUMMY](docs/sleep.png)

*Everything in these pictures is made up.*

## 🍅 Deep focus in 4 steps

1. Click **Deep focus** and type your password in Ubuntu's box.
2. Work. All distracting websites are inaccessible. 
3. 🔔 Ding! Take your break, see **What's new today?**, or grab **10 more minutes**.
4. Double-click to stop. Quitting before 2 sessions? You have to write down why. 👀

> [!TIP]
> Pick your own sites to block in `~/.local/share/daybook/data/blocked-sites.txt`.

## 🔒 Your stuff stays yours

No account, no server. Everything you write is saved on your own computer. It only goes to Google Docs if you connect your own doc. The news is fetched from the labs' websites, and nothing about you is sent.

## 📖 Want more?

The [**full README**](docs/FULL-README.md) covers everything: how each part works, what deep focus can't block, how to change things, and how to uninstall.

---

## more things to add 
- calisthenics / physio plan with a checklist (as the phsyotherapist mentioned)
- seperate goal setting for physio and working out // changing the halves to thirds.
- add more study music!

Inspired by [The Art of Being DISGUSTINGLY Locked In](https://www.youtube.com/watch?v=2Ps4v7b1lt0) by The Angry Explainer, made by claude. 💛
