# CWVA Server — Installation & Deployment Options

Maintained in `~/cwva-py/`. Applies to any cwva-compatible server instance.

---

## Overview

Three deployment options are available, ranked by fit for ongoing production use:

| Option | Best for | Update method |
|---|---|---|
| **Git clone** | Production, ongoing development | `git pull` |
| **rsync** | Pushing uncommitted work, hosts without GitHub access | re-run rsync |
| **zip** | One-time transfer only | re-zip and re-upload |

---

## The CWVA Dashboard: part of every deployment

A deployment is cwva-py **plus** the [CWVA dashboard](https://github.com/visualartsdna-org/cwva-dashboard). cwva-py publishes the
collection; the dashboard is where records are created, checked, reviewed and
published, with history. It is a separate repository, usually checked out at
`~/cwva-py/dashboard`, and runs on your own computer (port 8100, `localhost` only),
never on the public server. Follow its [START_HERE.md](https://github.com/visualartsdna-org/cwva-dashboard/blob/main/START_HERE.md).

Its Monitoring page refreshes cwva-py with the phrase in `~/.secrets.rson`, as
`cwva_cmd.py` does, so the phrase must match the server's. Set the server address
in the dashboard's `instances.targets` to your cwva-py port. It needs cwva-py 5.1.8
or later, and 5.2.0 for a collection under its own domain.

---

## Option 1 — Git Clone (Recommended)

The project is on GitHub, so this is the normal path. Gives version history,
rollback, and one-command updates.

### Initial deployment

```bash
# On the target server (GCP Debian or WSL)
git clone https://github.com/visualartsdna-org/cwvaServer-py.git ~/cwva-py/main
cd ~/cwva-py/main
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt

# Create config from template
cp config/serverCwva.example.rson config/serverCwva.rson
# Edit config/serverCwva.rson for this environment

# Set environment variables
export GCP_BUCKET=your-bucket-name
export ANTHROPIC_API_KEY=your-anthropic-key

# Run
.venv/bin/python main.py -cfg config/serverCwva.rson
```

An existing installation that runs under another Python can keep it; use that
interpreter in the commands here.

### Updating

```bash
git pull && sudo systemctl restart cwva
```

---

## Option 2 — rsync (Uncommitted Work, Restricted Hosts)

Fast and incremental — only changed files transfer. Safe to re-run;
never overwrites rson config files on the target.

### Initial deployment

```bash
# From WSL development machine
rsync -av --exclude='*.rson' \
          --exclude='__pycache__' \
          --exclude='*.pyc' \
          --exclude='/stage/' \
          --exclude='/temp/' \
          ~/cwva-py/main/ user@gcp-instance:~/cwva-py/main/
```

Then on the target server:

```bash
cd ~/cwva-py/main
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
cp config/serverCwva.example.rson config/serverCwva.rson
# Edit config/serverCwva.rson for this environment
export GCP_BUCKET=your-bucket-name
export ANTHROPIC_API_KEY=your-anthropic-key
.venv/bin/python main.py -cfg config/serverCwva.rson
```

### Updating

Re-run the rsync command — only changed files are transferred:

```bash
rsync -av --exclude='*.rson' \
          --exclude='__pycache__' \
          --exclude='*.pyc' \
          --exclude='/stage/' \
          --exclude='/temp/' \
          ~/cwva-py/main/ user@gcp-instance:~/cwva-py/main/
sudo systemctl restart cwva
```

---

## Option 3 — Zip (Simple, Not Recommended for Updates)

Works for a one-time transfer but updating requires re-zipping and
re-uploading the whole project every time.

### Create zip (on WSL)

```bash
cd ~/cwva-py
zip -r cwva-main.zip main/ \
    --exclude "*.rson" \
    --exclude "*__pycache__*" \
    --exclude "*.pyc" \
    --exclude "main/stage/*" \
    --exclude "main/temp/*"
```

### Deploy

```bash
# Copy to target
scp cwva-main.zip user@gcp-instance:~/

# On target server
cd ~
unzip cwva-main.zip
cd ~/cwva-py/main
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
cp config/serverCwva.example.rson config/serverCwva.rson
# Edit config/serverCwva.rson for this environment
export GCP_BUCKET=your-bucket-name
export ANTHROPIC_API_KEY=your-anthropic-key
.venv/bin/python main.py -cfg config/serverCwva.rson
```

---

## Production: systemd Service

Run the server as a managed systemd service so it starts automatically
on boot and restarts on crash. Applies to any deployment option.

### Create the service file

```bash
sudo nano /etc/systemd/system/cwva.service
```

```ini
[Unit]
Description=CWVA Python Server
After=network.target

[Service]
User=your-user
WorkingDirectory=/home/your-user/cwva-py/main
Environment=GCP_BUCKET=your-bucket-name
Environment=ANTHROPIC_API_KEY=your-anthropic-key
ExecStart=/home/your-user/cwva-py/main/.venv/bin/python main.py -cfg config/serverCwva.rson
Restart=on-failure
StandardOutput=append:/home/your-user/cwva-py/main/cwva.log
StandardError=append:/home/your-user/cwva-py/main/cwva_err.log

[Install]
WantedBy=multi-user.target
```

### Enable and start

```bash
sudo systemctl daemon-reload
sudo systemctl enable cwva
sudo systemctl start cwva
sudo systemctl status cwva
```

### Common commands

```bash
sudo systemctl start cwva       # start
sudo systemctl stop cwva        # stop
sudo systemctl restart cwva     # restart (e.g. after git pull)
sudo systemctl status cwva      # check running status
journalctl -u cwva -f           # follow systemd journal
```

---

## Config and Secrets

### serverCwva.rson

Never committed to git. Created from `config/serverCwva.example.rson`
on each new deployment. Key fields to update per environment.

`metacontent/model/` and `metacontent/vocab/` are populated automatically
from `referenceModel` on first startup — no action needed for most deployments.
Advanced users can optionally clone `cwvaMetacontent` into `~/cwva-py/metacontent/`
for version control or participation in ontology development.

```json
{
  "port": 80,
  "host": "http://your-server-ip-or-domain:80",
  "dir": ".",
  "model":      "/home/user/cwva-py/metacontent/model",
  "vocab":      "/home/user/cwva-py/metacontent/vocab",
  "data":       "/home/user/cwva-py/content/data",
  "tags":       "/home/user/cwva-py/content/tags",
  "documents":  "/home/user/cwva-py/content/documents",
  "images":     "/home/user/cwva-py/content/images",
  "thumbnails": "/home/user/cwva-py/thumbnails",
  "domain":     "http://visualartsdna.org",
  "sparql":     true,
  "agentUrl":   "http://localhost:8090"
}
```

### ~/.secrets.rson

Token phrase for `/cmd` authentication. Never committed.
Must exist on every server and on any machine running `cwva_cmd.py`.

```json
{
  "secrets": {
    "phrase": "your-secret-phrase"
  }
}
```

### Environment variables

Set in the shell before running, or in the `[Service]` section of
the systemd unit file:

| Variable | Purpose |
|---|---|
| `GCP_BUCKET` | GCP bucket name for TTL/image/document sync |
| `ANTHROPIC_API_KEY` | Anthropic API key (only needed if `agentUrl` configured) |

---

## Admin Tool

`~/cwva-py/main/tools/cwva_cmd.py` — standalone utility for server administration.
No dependency on the server codebase. Reads `~/.secrets.rson` for token generation.

```bash
# With explicit host and port
python ~/cwva-py/main/tools/cwva_cmd.py refresh  -H http://192.168.1.71 -p 8081
python ~/cwva-py/main/tools/cwva_cmd.py cestfini -H https://visualartsdna.org
python ~/cwva-py/main/tools/cwva_cmd.py status   -H http://192.168.1.71 -p 8081

# With config file
python ~/cwva-py/main/tools/cwva_cmd.py refresh --cfg ~/cwva-py/main/config/serverCwva.rson

# With env var (set once per session)
export CWVA_CFG=~/cwva-py/main/config/serverCwva.rson
python ~/cwva-py/main/tools/cwva_cmd.py refresh
python ~/cwva-py/main/tools/cwva_cmd.py status
```

---

## Monitoring

**Outside:** a GCP Uptime Check on `/status` (HTTPS, every 5 minutes, 10s
timeout) with an email alert. `/status` does not touch the data store, so it
does not detect an empty or failing gallery.

**On the host:** `tools/vmwatch.py`, from cron.

1. Add SMTP settings to `~/.secrets.rson`, beside the `secrets` section (for
   Gmail, use an app password):
   ```json
   "smtp": {"host": "smtp.gmail.com", "port": 587, "user": "you@example.com",
            "password": "<app password>", "to": "you@example.com"}
   ```
   Keep the file private: `chmod 600 ~/.secrets.rson`
2. Optional: `pip install py-spy`, so diagnostics snapshots include thread
   stacks (it may need elevated ptrace permission).
3. Run `--dry-run`, then `--test-email`.
4. `crontab -e`, using the directory that holds this repo (`~/cwva-py` on the current production VM):
   ```
   */10 * * * * cd ~/cwva-py/main && mkdir -p log && python3 tools/vmwatch.py >> log/vmwatch.log 2>&1
   ```

It reads `out.log` and `err.log` in the repo directory, as `start.s` writes
them. The systemd unit above writes `cwva.log` and `cwva_err.log` instead; set
its paths to `out.log` and `err.log` if you use vmwatch. Diagnostics snapshots
are written next to the state file (default: the home directory).

---

## After a Deployment

- The footer shows the expected version.
- `out.log` has `Data load complete … N triples`, with N as expected.
- `grep '\[sync\]' err.log` prints nothing.
- Exactly one server process: `pgrep -af main.py`

Do not deploy `v5.1.2`: it starts with an empty data store.

---

## Recommended Deployment Path

1. **New deployments**: `git clone` (Option 1)
2. **Updates**: `git pull && sudo systemctl restart cwva`
3. **rsync/zip**: only for hosts that cannot reach GitHub, or to move
   work-in-progress that is not yet committed

---

*Last updated: November 2026*
