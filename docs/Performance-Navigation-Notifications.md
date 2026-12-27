# Runtime memory, navigation and notifications

## Memory measurements

The App details page reports the container working set, total charged memory,
file cache and process RSS. On cgroup v2 it also reports anonymous memory,
inactive file cache and reclaimable slab. Container working set subtracts
inactive file cache from the total. These values are not interchangeable.
Collect samples before a run, during analysis and sync, and after cooldown.
Repeated runs are needed to establish sustained growth.

Mirror scans now store source membership in a temporary SQLite index with a
bounded page cache and spool the removal plan to a temporary file. This
reduces Python heap growth for large trees. Allow temporary disk space for the
index and plan. A failed scan prevents removal. Two-way sync still keeps
folder metadata in memory and needs separate profiling for very large trees.

A synthetic 100,000-path membership test on Windows measured 11.63 MiB peak
Python allocations for a set and 0.14 MiB for the index. SQLite native
allocations and filesystem cache are excluded from tracemalloc. Elapsed times
were 0.23 and 0.59 seconds respectively. This is a microbenchmark and does
not establish savings for an idle container or a complete sync.

## Navigation

Workspace links retain the application shell when changing pages. Navigation
links prefetch their page code on pointer or keyboard focus. The loading state
is announced to assistive technology. Browser history and direct page URLs
remain available. Same-page links retain normal navigation behavior for query
parameters consumed on mount.

## Notifications

Configure integrations in Settings → Notifications. Select events and enable
each destination individually, save it, then use Send test. Telegram and
Gotify configurations remain supported.

- Discord and Slack use channel webhooks. Enter the webhook URL in the secret field.
- Microsoft Teams uses a Workflows webhook URL.
- ntfy uses a topic, optional server URL and optional access token.
- Pushover uses an application token and user or group key.
- Email uses an authenticated SMTP server with TLS. Port 465 uses implicit TLS;
  other ports require STARTTLS.

Webhook URLs and passwords are stored as encrypted secrets. Self-hosted
Gotify and ntfy URLs and SMTP hosts are administrator-configured network
destinations. Restrict network access to trusted servers. Test messages are
sent to the configured destination. Delivery history omits credentials.
