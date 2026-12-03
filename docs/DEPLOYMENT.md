# Deploying with HTTPS

This guide puts StrideLog on [PythonAnywhere](https://www.pythonanywhere.com),
which gives each web app an HTTPS address and keeps files such as the SQLite
database. It was followed on a free account on the main (US) system on
1 December 2026: the login page, the locked API and a token request all worked
over HTTPS.

## Before you start

- Your location history will be stored on someone else's server. If you only use
  the app on your own computer, you do not need this guide.
- On 29 November 2026 the
  [free account page](https://help.pythonanywhere.com/pages/FreeAccountsFeatures/)
  listed one web app that expires after one month, 512 MiB of disk and 100 CPU
  seconds. Extend the app from the **Web** tab before it expires. Check the page
  for current limits.

Replace `USERNAME` below with your PythonAnywhere username. On the EU system the
address is `USERNAME.eu.pythonanywhere.com`.

## 1. Install the code

In a **Bash console**:

```bash
git clone https://github.com/ma23apq/stridelog.git
cd stridelog
mkvirtualenv --python=/usr/bin/python3.13 stridelog
pip install -r requirements.txt python-dotenv
```

If Python 3.13 is not offered, use 3.11 or newer, and the same version in step 3.

## 2. Configure it

```bash
cd ~/stridelog
python -c "import secrets; print('STRIDELOG_SECRET_KEY=' + secrets.token_hex(32))" > .env
echo "STRIDELOG_PUBLIC_HOSTS=USERNAME.pythonanywhere.com" >> .env
chmod 600 .env
flask --app stridelog password set
```

Never commit `.env` or share its contents.

## 3. Create the web app

On the **Web** tab:

1. Add a new web app and choose **Manual configuration**.
2. Set **Virtualenv** to `stridelog`.
3. Open the **WSGI configuration file** and replace its contents with:

```python
import os
import sys

from dotenv import load_dotenv

project = "/home/USERNAME/stridelog"
sys.path.insert(0, project)
load_dotenv(os.path.join(project, ".env"))

from stridelog import create_app

application = create_app()
```

4. Under **Static files**, map URL `/static/` to
   `/home/USERNAME/stridelog/stridelog/static`.
5. Turn on
   [**Force HTTPS**](https://help.pythonanywhere.com/pages/ForcingHTTPS).
6. Reload the web app.

## 4. Check it

- Opening your `https://` address shows the login page.
- `https://USERNAME.pythonanywhere.com/api/goal` returns a 401 error.
- With a token from `flask --app stridelog token create phone`, the API responds.

Always give clients the `https://` address. A token sent to an `http://` address
has already travelled unencrypted before any redirect.

## Updating

```bash
cd ~/stridelog
workon stridelog
git pull
pip install -r requirements.txt
```

Then reload the web app. Back up `instance/stridelog.sqlite` first.

## If something fails

Read the **error log** linked from the Web tab.

| Message | Fix |
| ------- | --- |
| Set a password first | Run step 2's password command |
| needs STRIDELOG_SECRET_KEY | Check `.env` and the project path |
| 400 Bad Request | Check `STRIDELOG_PUBLIC_HOSTS` matches the address |
