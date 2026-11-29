# Security

**The dashboard is open until you set a password.** Set one before anyone else can
reach the app, and do not expose it to the internet without HTTPS:

```bash
flask --app stridelog password set
```

Setting `STRIDELOG_PUBLIC_HOSTS` turns on public mode: it requires a long secret
key, closes the dashboard until a password is set and sends cookies only over
HTTPS. See [deployment](docs/DEPLOYMENT.md).

The JSON API always needs a token. After five wrong passwords, logins pause for
five minutes. This limit is shared by all visitors and resets on restart.
Logging out clears the cookie in that browser; changing the password ends every
session.

API tokens are stored only as hashes. Revoke a token if it may have leaked. Tokens
travel in plain text over HTTP, so use them remotely only over HTTPS.

Location history is sensitive. It is stored unencrypted in
`instance/stridelog.sqlite`.

To report a vulnerability, use GitHub's private vulnerability reporting on this
repository if it is enabled; otherwise open an issue asking for a private contact,
without including details.
