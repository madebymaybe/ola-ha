# Security policy

This project is intended for a trusted local network. The telemetry API uses
plain HTTP on port `8765`; do not expose it to the internet or forward the
port from your router.

The API key grants access to vehicle telemetry. Keep it private, rotate it by
clearing and reinitializing the Android service when necessary, and do not
paste live keys into issues, logs, screenshots, or public repositories.

To report a security issue, please avoid publishing credentials or detailed
exploit steps in a public issue. Contact the repository maintainers privately
if a private contact channel is configured; otherwise open an issue containing
only a minimal, non-sensitive description asking for a private follow-up.
