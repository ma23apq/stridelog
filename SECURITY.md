# Security

**Do not expose StrideLog to a network or the internet yet.** The JSON API needs
a token, but the web dashboard has **no login**, so anyone who can open it can see
and delete your activities.

API tokens are stored only as hashes. Revoke a token if it may have leaked. Tokens
travel in plain text over HTTP, so use them remotely only over HTTPS.

Location history is sensitive. It is stored unencrypted in
`instance/stridelog.sqlite`.

To report a vulnerability, use GitHub's private vulnerability reporting on this
repository if it is enabled; otherwise open an issue asking for a private contact,
without including details.
