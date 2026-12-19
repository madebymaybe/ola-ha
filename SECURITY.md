# Security policy

This project is intended for a trusted local network. The telemetry API uses
plain HTTP on port `8765`; do not expose it to the internet or forward the
port from your router.

The API key grants access to vehicle telemetry. Keep it private, rotate it by
clearing and reinitializing the Android service when necessary, and do not
paste live keys into issues, logs, screenshots, or public repositories. Do not
post API keys, pairing codes, relay private keys, backup files, logs, or
screenshots with real device data in public issues.

## Reporting a vulnerability

Please report security issues privately through GitHub's private vulnerability
reporting:

https://github.com/madebymaybe/ola-ha/security/advisories/new

Do not open a public issue for a security problem, and never post credentials,
pairing codes, relay private keys, backup files, logs, or screenshots with
real device data publicly. Include only the minimum detail needed to reproduce
the issue in the private report.

## Non-security bugs

For bugs and other issues that are not security-sensitive, use the public
issue tracker: https://github.com/madebymaybe/ola-ha/issues
