#!/usr/bin/python3
"""The only part of Daybook that runs as root. Adds blocked sites to /etc/hosts and takes them out again.

Daybook starts it through pkexec and talks to it over stdin: "block a.com b.com", "hold SECONDS" or "unblock".
When stdin closes (focus ended, Daybook quit or crashed) or the computer shuts down, it unblocks and exits.
"hold" is the bedtime lock: until then, unblocking and quitting Daybook are refused. Shutting down still unblocks.
"""
import os, re, signal, socket, subprocess, sys, threading, time

HOSTS = "/etc/hosts"
BACKUP = HOSTS + ".daybook-backup"
START, END = "# >>> daybook focus >>>", "# <<< daybook focus <<<"
OURS = re.compile(r"\n" + re.escape(START) + r"\n.*?" + re.escape(END) + r"\n", re.S)
HOLD = re.compile(r"^# hold until (\d+)$", re.M)
SITE = re.compile(r"(?=.{4,253}$)([a-z0-9]([a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z][a-z0-9-]*[a-z0-9]")


def put(sites, hold=0):
    """Rewrite only Daybook's own section. An empty list restores the file exactly as it was.

    The file is changed in place, as nano does. Swapping in a new file would be hidden from sandboxed
    browsers (Ubuntu's Firefox snap) that hold on to the old one. A backup covers a power cut mid-write.
    """
    with open(HOSTS, "rb") as f:
        old = f.read()
    clean = OURS.sub("", old.decode("utf-8", "surrogateescape"))
    new = clean
    if sites:
        rows = "# hold until %d\n" % hold if hold > time.time() else ""
        rows += "".join("127.0.0.1 %s\n::1 %s\n" % (s, s) for s in sites)
        new += "\n%s\n%s%s\n" % (START, rows, END)
    data = new.encode("utf-8", "surrogateescape")
    if data != old:
        with open(BACKUP, "wb") as f:
            f.write(clean.encode("utf-8", "surrogateescape"))
            f.flush()
            os.fsync(f.fileno())
        with open(HOSTS, "r+b") as f:
            f.write(data)
            f.truncate()
            f.flush()
            os.fsync(f.fileno())
    if not sites and os.path.exists(BACKUP):
        os.unlink(BACKUP)


def now_held():
    """Sites and hold time already in the file, so a second copy of this helper respects a lock."""
    with open(HOSTS, encoding="utf-8", errors="replace") as f:
        found = re.search(re.escape(START) + r"\n(.*?)" + re.escape(END), f.read(), re.S)
    if not found:
        return [], 0
    hold = HOLD.search(found.group(1))
    sites = [line.split()[1] for line in found.group(1).splitlines() if line.startswith("127.0.0.1 ")]
    return sites, int(hold.group(1)) if hold else 0


def addresses(sites):
    """Look the sites up before blocking them, so tabs that are already connected can be cut off."""
    found = set()

    def look(site):
        try:
            found.update(a[4][0] for a in socket.getaddrinfo(site, 443, type=socket.SOCK_STREAM))
        except OSError:
            pass
    threads = [threading.Thread(target=look, args=(s,), daemon=True) for s in sites]
    for t in threads:
        t.start()
    stop = time.monotonic() + 3
    for t in threads:
        t.join(max(0, stop - time.monotonic()))
    return [a for a in list(found) if a not in ("0.0.0.0", "::", "127.0.0.1", "::1")]


def cut(ips):
    if not ips:
        return
    rule = " or ".join("dst [%s]" % a if ":" in a else "dst " + a for a in ips)
    try:
        subprocess.run(["/usr/bin/ss", "-K", "-tu", rule], stdout=subprocess.DEVNULL,
                       stderr=subprocess.DEVNULL, timeout=5)
    except (OSError, subprocess.SubprocessError):
        pass  # the sites are still blocked; open tabs just take longer to notice


def main():
    stopping = []

    def leave(*_):
        stopping.append(1)  # shutting down: don't wait out a bedtime lock
        raise SystemExit(0)

    def shutdown(*_):
        stopping.append(1)
    for s in (signal.SIGTERM, signal.SIGINT, signal.SIGHUP):
        signal.signal(s, leave)
    sites, hold = now_held()
    try:
        for line in sys.stdin:
            words = line.split()
            if not words:
                continue
            try:
                if words[0] == "block":
                    sites = [w for w in words[1:] if SITE.fullmatch(w)]
                    ips = addresses(sites)
                    put(sites, hold)
                    print("blocked", flush=True)
                    cut(ips)
                elif words[0] == "hold" and len(words) == 2 and words[1].isdigit():
                    hold = max(hold, int(time.time()) + min(int(words[1]), 3600))
                    put(sites, hold)
                    print("held", flush=True)
                elif words[0] == "unblock":
                    if time.time() < hold:
                        print("held", flush=True)
                    else:
                        sites = []
                        put([])
                        print("unblocked", flush=True)
            except BrokenPipeError:
                break
            except OSError as e:
                print("error", e, flush=True)
    finally:
        for s in (signal.SIGTERM, signal.SIGINT, signal.SIGHUP):
            signal.signal(s, shutdown)
        while time.time() < hold and not stopping:  # Daybook quit during a bedtime lock: wait it out
            time.sleep(1)
        put([])


if __name__ == "__main__":
    main()
