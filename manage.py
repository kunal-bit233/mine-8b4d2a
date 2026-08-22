#!/usr/bin/env python3
"""
Deploy and update the Fit plan app.

  python manage.py deploy --yes                     one-time setup + publish
  python manage.py deploy                           dry run: show what it WOULD do
  python manage.py deploy --yes --repo my-kitchen   choose the repo name
  python manage.py update "Added fish options"      after editing content.json
  python manage.py preview                          serve locally on :8099

Options for deploy:
  --yes            actually publish (without it, nothing is pushed)
  --repo NAME      repo name (default: kitchen-<random>)
  --name  "..."    git commit author name  (default: your gh username)
  --email "..."    git commit email        (default: <user>@users.noreply.github.com)

Refuses to publish from a work GitHub account. Switch with `gh auth switch` first.
"""
import json, os, random, string, subprocess, sys

# Windows consoles default to cp1252 and choke on en-dashes / half symbols
try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

HERE = os.path.dirname(os.path.abspath(__file__))
CONTENT = os.path.join(HERE, "content.json")
BLOCKED = ("addverb",)          # never publish from these accounts


def run(args, check=True, quiet=False):
    r = subprocess.run(args, cwd=HERE, capture_output=True, text=True,
                       encoding="utf-8", errors="replace")
    if check and r.returncode:
        sys.exit(f"\n! failed: {' '.join(args)}\n{r.stdout}{r.stderr}")
    if not quiet and r.stdout.strip():
        print(r.stdout.strip())
    return r


def account():
    r = run(["gh", "api", "user", "--jq", ".login"], check=False, quiet=True)
    if r.returncode:
        sys.exit("! gh is not logged in. Run:  gh auth login")
    return r.stdout.strip()


def guard(acct):
    if any(b in acct.lower() for b in BLOCKED):
        sys.exit(
            f"\n  STOPPED. gh is signed in as '{acct}' - that looks like your work account.\n"
            f"  This app should not live on an employer-owned GitHub org.\n\n"
            f"  Switch to your personal account first:\n"
            f"      gh auth switch\n"
            f"      gh api user --jq .login\n"
        )


def load():
    with open(CONTENT, encoding="utf-8") as f:
        return json.load(f)


def save(d):
    # ensure_ascii=False keeps the en-dashes and the half symbols intact
    with open(CONTENT, "w", encoding="utf-8") as f:
        json.dump(d, f, indent=2, ensure_ascii=False)
        f.write("\n")


def today():
    from datetime import date
    return date.today().isoformat()


def ensure_git_identity(acct, name=None, mail=None):
    """Repo-local identity only - never touches your global/work git config."""
    have_n = run(["git", "config", "--local", "user.name"], check=False, quiet=True).stdout.strip()
    have_m = run(["git", "config", "--local", "user.email"], check=False, quiet=True).stdout.strip()
    if have_n and have_m and not (name or mail):
        print(f"  commits as  : {have_n} <{have_m}>")
        return
    name = name or have_n or acct
    mail = mail or have_m or f"{acct}@users.noreply.github.com"
    if any(b in mail.lower() for b in BLOCKED):
        sys.exit(f"  ! '{mail}' is a work email. Pass --email with a personal one.")
    run(["git", "config", "--local", "user.name", name], quiet=True)
    run(["git", "config", "--local", "user.email", mail], quiet=True)
    print(f"  commits as  : {name} <{mail}>   (this folder only)")


def commit(msg):
    run(["git", "add", "-A"])
    r = run(["git", "commit", "-m", msg], check=False, quiet=True)
    both = r.stdout + r.stderr
    if r.returncode and "nothing to commit" not in both:
        sys.exit(f"! commit failed\n{both}")
    return r.returncode == 0


def cmd_deploy(repo, yes, name, mail):
    acct = account()
    guard(acct)
    if not repo:
        repo = "kitchen-" + "".join(random.choice("0123456789abcdef") for _ in range(6))

    print(f"  account     : {acct}")
    print(f"  repo        : {repo}  (public - required for free GitHub Pages)")
    print(f"  url         : https://{acct}.github.io/{repo}/")

    if not yes:
        print("\n  DRY RUN - nothing was pushed.")
        print("  To publish for real, add --yes :")
        print(f"      python manage.py deploy --yes --repo {repo}")
        return

    if not os.path.isdir(os.path.join(HERE, ".git")):
        run(["git", "init", "-b", "main"], quiet=True)
    ensure_git_identity(acct, name, mail)
    run(["gh", "auth", "setup-git"], check=False, quiet=True)
    commit("Food plan app")
    run(["gh", "repo", "create", repo, "--public",
         "--source=.", "--remote=origin", "--push"])

    r = run(["gh", "api", "-X", "POST", f"repos/{acct}/{repo}/pages",
             "-f", "source[branch]=main", "-f", "source[path]=/"],
            check=False, quiet=True)
    if r.returncode and "already exists" not in (r.stdout + r.stderr).lower():
        print("  note: enable Pages by hand - Settings > Pages > branch main, folder /")

    print(f"\n  Published. Live in ~60s at:\n\n      https://{acct}.github.io/{repo}/\n")
    print("  A 404 for the first minute is normal - Pages is still building.")
    print("  Next: INSTALL.md, step 2 (the Safari part).")
    print('  To change the food later:  python manage.py update "what changed"')


def cmd_update(msg):
    acct = account()
    guard(acct)
    ensure_git_identity(acct)
    d = load()
    d["version"] = int(d.get("version", 1)) + 1
    d["updated"] = today()
    d["whatsNew"] = msg
    save(d)
    print(f"  content.json -> v{d['version']}, {d['updated']}")
    commit(f"Update: {msg}")
    run(["git", "push"])
    print(f'\n  Pushed. Her app shows "{msg}" next time she opens it (~60s).')


def cmd_preview():
    import http.server, socketserver, functools, webbrowser
    os.chdir(HERE)
    h = functools.partial(http.server.SimpleHTTPRequestHandler)
    with socketserver.TCPServer(("127.0.0.1", 8099), h) as srv:
        print("  http://127.0.0.1:8099/   (Ctrl+C to stop)")
        webbrowser.open("http://127.0.0.1:8099/")
        try:
            srv.serve_forever()
        except KeyboardInterrupt:
            print("\n  stopped")


def flag(a, key):
    return a[a.index(key) + 1] if key in a and len(a) > a.index(key) + 1 else None


if __name__ == "__main__":
    a = sys.argv[1:]
    if not a:
        sys.exit(__doc__)
    if a[0] == "deploy":
        cmd_deploy(flag(a, "--repo"), "--yes" in a, flag(a, "--name"), flag(a, "--email"))
    elif a[0] == "update":
        rest = [x for x in a[1:] if not x.startswith("--")]
        if not rest:
            sys.exit('  need a message:  python manage.py update "Added fish options"')
        cmd_update(" ".join(rest))
    elif a[0] == "preview":
        cmd_preview()
    else:
        sys.exit(__doc__)
