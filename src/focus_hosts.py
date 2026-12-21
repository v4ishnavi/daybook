#!/usr/bin/python3
"""The only part of Daybook that runs as root. Adds blocked sites to /etc/hosts and takes them out again.

Daybook starts it through pkexec and talks to it over stdin: "block a.com b.com" or "unblock".
When stdin closes (focus ended, Daybook quit or crashed) or the computer shuts down, it unblocks and exits.
"""
import os, re, signal, socket, subprocess, sys, threading, time

HOSTS = "/etc/hosts"
BACKUP = HOSTS + ".daybook-backup"
START, END = "# >>> daybook focus >>>", "# <<< daybook focus <<<"
OURS = re.compile(r"\n" + re.escape(START) + r"\n.*?" + re.escape(END) + r"\n", re.S)
SITE = re.compile(r"(?=.{4,253}$)([a-z0-9]([a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z][a-z0-9-]*[a-z0-9]")


def put(sites):
    """Rewrite only Daybook's own section. An empty list restores the file exactly as it was.

    The file is changed in place, as nano does. Swapping in a new file would be hidden from sandboxed
    browsers (Ubuntu's Firefox snap) that hold on to the old one. A backup covers a power cut mid-write.
    """
    with open(HOSTS, "rb") as f:
        old = f.read()
    clean = OURS.sub("", old.decode("utf-8", "surrogateescape"))
    new = clean
    if sites:
        rows = "".join("127.0.0.1 %s\n::1 %s\n" % (s, s) for s in sites)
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
    def leave(*_):
        raise SystemExit(0)
    for s in (signal.SIGTERM, signal.SIGINT, signal.SIGHUP):
        signal.signal(s, leave)
    try:
        for line in sys.stdin:
            words = line.split()
            if not words:
                continue
            try:
                if words[0] == "block":
                    sites = [w for w in words[1:] if SITE.fullmatch(w)]
                    ips = addresses(sites)
                    put(sites)
                    print("blocked", flush=True)
                    cut(ips)
                elif words[0] == "unblock":
                    put([])
                    print("unblocked", flush=True)
            except BrokenPipeError:
                break
            except OSError as e:
                print("error", e, flush=True)
    finally:
        for s in (signal.SIGTERM, signal.SIGINT, signal.SIGHUP):
            signal.signal(s, signal.SIG_IGN)
        put([])


if __name__ == "__main__":
    main()
