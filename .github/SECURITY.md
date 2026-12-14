# Security Policy

## Reporting a vulnerability

Please do not report security issues in public issues, pull requests, or
discussions.

Report them privately through GitHub instead:
**[Report a vulnerability](https://github.com/asilvamaia/meu-karaoke/security/advisories/new)**
(Security tab -> Report a vulnerability), or by email to
**alemaia@alemaia.com.br**.

Please include:

- the version or commit affected (desktop app, installer, or website)
- how Meu Karaokê was run (flags, platform, and whether it was reachable beyond
  the local network, e.g. through `--url` and a reverse proxy)
- steps to reproduce, or a proof of concept
- what an attacker can do with it

## What to expect

Meu Karaokê is an open-source project maintained independently (based on
upstream [PiKaraoke](https://github.com/vicwomg/pikaraoke)), so these are aims
rather than guarantees:

- an acknowledgement within 7 days
- a fix, or an agreed plan, within 90 days
- credit in the advisory and release notes, unless you would rather not be named

Please give us the chance to ship a fix before disclosing publicly. If a
vulnerability also affects upstream PiKaraoke, we will coordinate disclosure
with upstream maintainers.

## Supported versions

Fixes go into the latest release only. Windows users are encouraged to install
via the [Microsoft Store](https://apps.microsoft.com/detail/9PDDSRM6Z3PV) for
automatic signed updates.

## Scope

Meu Karaokê is often reachable by anyone who can scan the QR code on the local
network, and sometimes from the internet through a reverse proxy, so issues that
a guest without the admin password can trigger are in scope.

Running with no admin password makes every visitor on the local network an admin
by design. That alone is not a vulnerability, but bypassing admin authentication
when a password *is* set is.

Official website & privacy policy: <https://meukaraoke.app.br/privacidade>
