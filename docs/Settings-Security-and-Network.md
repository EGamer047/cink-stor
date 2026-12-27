# Settings security and network

## Network

Network settings contain the global sync bandwidth limit, lifetime sync usage
and, when enabled by the deployment, the API performance view.

The global limit is an aggregate KiB/s budget for app-managed sync payloads.
Set it to zero for unlimited transfer speed. Job-specific limits and schedules
still apply. Concurrent jobs share the global budget. Protocol overhead,
provider metadata requests, external clients and file-manager operations are
outside the budget. Server-side copies already in progress cannot be throttled
by the application. New syncs use streaming when the global limit is active
where supported.

Infrastructure administrators can set `CINK_API_PERFORMANCE_ENABLED` in the
application environment. It defaults to `true` for existing deployments.
Use `false` to disable request sampling and the performance endpoint and hide
the performance panel. Accepted enabled values are `true`, `1`, `yes` and
`on`, ignoring case.

Lifetime usage includes completed and interrupted sync payloads. API
performance shows bounded, process-local route-template timings and status
counts. It excludes request bodies, query strings and actual resource paths.

## Security

Security settings show configured resource access policies for jobs,
directories, sources and mounts. Default access is omitted from the overview.
Use the existing resource editor to change a policy.

Administrators can create custom roles and assign them to users. Each
application area and settings tab can be granted read or write access. Write
includes read. Unassigned permissions deny access. Resource access policies
remain an additional restriction. The built-in administrator, network and
general roles retain their existing behavior. Role and account administration
remain reserved for built-in administrators.

Security write access permits managing resource policies only where the user
also has write access to that resource area and can already access the
resource. Administrator-owned policies and global security controls remain
protected. Sensitive credential changes require re-entering the credential
when its destination changes.

Reassign users and remove resource-policy references before deleting a custom
role. Changes to a role revoke affected sessions so users sign in again with
the new permissions.
