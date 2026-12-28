# Cloud sync sources

Google Drive, OneDrive, MEGA and S3 support browsing, analysis, one-way copy and writable destinations. Two-way sync requires writable access on both sides. Anonymous S3 remains read-only. File-manager writes to cloud sources remain unavailable.

Cloud transfers require checksum verification. Publication uses a unique staging object, verified copies and immutable copy requests. Provider APIs do not universally support atomic no-clobber operations, so avoid concurrent external writers in the same folder. Failed publication can leave staging or conflict copies for recovery. Review these before removing them.

One-way jobs can monitor cloud sources through polling. Polls run at most once per minute per job, with a quiet period and backoff after errors. Scans are limited to 2,000 folders, 20,000 entries and 45 seconds. Incomplete scans never trigger a sync. Changes that preserve both size and modification time cannot be detected. Monitoring is process-local and establishes a new baseline after restart.

Google Drive and OneDrive folder links can be resolved in the source editor using an existing authorized cloud configuration. Google Drive resource keys are supported. OneDrive resolution uses Microsoft Graph with the supplied access token and requires access to the shared folder. Public MEGA links and arbitrary download URLs are unsupported. Link resolution does not create public links or grant access.

## Setup

The Docker image includes rclone 1.70.3 from the official rclone image. Direct installations must install a trusted rclone build with the `drive`, `onedrive`, `mega` and `s3` backends on the server PATH. Some distribution packages omit MEGA. Check `rclone help backends` before configuring a source. Run `rclone config` on a trusted machine to configure the relevant backend. Follow the [rclone remote setup guide](https://rclone.org/remote_setup/) for headless hosts. Use credentials with only the necessary read permissions.

For Google Drive and OneDrive, choose **Connect account** in Sync sources. If the OAuth application is not configured, a built-in administrator can enter the registered client ID and secret in the setup dialog. The dialog shows the exact redirect URI to register. Save the configuration, then select Connect account again. Non-administrators must ask an administrator to configure the application. The provider opens its own consent page. The connection remains on the server and its credentials are encrypted when the source is saved. Reconnect if consent is revoked or the refresh token expires. The source editor also supports existing configurations.

Set `CINK_PUBLIC_URL` to the externally reachable origin of Cink Stor, without a path. Use HTTPS except for local loopback development. Register the following exact web redirect URIs with the respective provider, replacing the example origin.

| Provider | Redirect URI | Server environment variables |
| --- | --- | --- |
| Google Drive | `https://cink.example/api/cloud/oauth/gdrive/callback` | `CINK_GDRIVE_CLIENT_ID`, `CINK_GDRIVE_CLIENT_SECRET` |
| OneDrive | `https://cink.example/api/cloud/oauth/onedrive/callback` | `CINK_ONEDRIVE_CLIENT_ID`, `CINK_ONEDRIVE_CLIENT_SECRET` |

For Google, create a Web application OAuth client, enable the Drive API and configure the consent screen. Drive access supports reading and writing; external applications may require Google verification. Testing-mode consent can expire. For Microsoft, register a confidential web application in Microsoft Entra, add the web redirect URI and configure delegated Microsoft Graph permissions `Files.ReadWrite.All` and `User.Read`. The flow requests `offline_access` for refresh. Tenant consent policies may require an administrator. Use a registration that supports the account types you intend to connect.

The setup dialog encrypts the client secret using the existing credential key. Alternatively, keep client secrets in the server environment or your deployment secret manager. Environment credentials take precedence over the saved configuration. The supplied Compose file passes these variables to the application container. Recreate the container after changes. Do not commit secrets or expose them in browser configuration. The public origin must match the URL used to access Cink Stor and the registered redirect exactly. For HTTPS deployments, configure `CINK_ALLOWED_HOSTS` with the public hostname, enable `CINK_SECURE_COOKIE`, and trust only your reverse proxy in `CINK_TRUSTED_PROXIES`. Configure reverse proxy access logs to omit query strings on OAuth callback routes, which carry short-lived authorization codes.

For existing JSON configurations and providers that require them, enter a single JSON object containing only the fields below. Use the values from the corresponding rclone configuration, omitting its section name and `type`. The examples contain placeholders. Treat the entire object as a secret. Keep it out of shell history, logs and shared files. Cink Stor encrypts it with the existing credential key. rclone receives a temporary private configuration file during use, which is removed on close. Protect the application temporary directory and host backups.

| Provider | Required fields | Optional fields |
| --- | --- | --- |
| Google Drive | `token` | `client_id`, `client_secret`, `root_folder_id`, `resource_key` |
| OneDrive | `token`, `drive_id`, `drive_type` | `client_id`, `client_secret`, `root_folder_id` |
| MEGA | `user`, `pass` | None |
| S3 | `provider`, `access_key_id`, `secret_access_key` | `region`, `endpoint`, `session_token` |

For a public S3 bucket, use `{"provider":"AWS","anonymous":"true"}` and optionally set `region`. Anonymous mode rejects credentials and remains read-only. The bucket must permit public listing and reads.

The OAuth `token` is the JSON **string** from rclone configuration, including its refresh token. OneDrive `drive_type` is `personal`, `business` or `documentLibrary`. Configure the drive with rclone first to obtain its drive ID when using manual configuration. Refreshed tokens are saved to the encrypted connection when the session closes, provided the saved credential has not changed. The MEGA account form accepts your password and obscures it for rclone on the server. The legacy JSON `pass` field expects an obscured value from `rclone config`; obscuring alone does not encrypt a password. MEGA's rclone backend supports a 2FA code, but codes expire and cannot reliably support unattended sync. Use an account suitable for unattended access and review its security requirements before configuring it. For S3, use `AWS` or the rclone provider name and set an HTTPS endpoint for compatible services. Custom endpoints receive the supplied credentials and must be trusted.

Examples of the JSON shape

```json
{"provider":"AWS","access_key_id":"EXAMPLE","secret_access_key":"EXAMPLE","region":"us-east-1"}
```

```json
{"token":"{\"access_token\":\"EXAMPLE\",\"token_type\":\"Bearer\",\"refresh_token\":\"EXAMPLE\",\"expiry\":\"2030-01-01T00:00:00Z\"}"}
```

Set the folder path relative to the configured drive root. For S3, use `/bucket-name/prefix` and grant list and object-read access, plus write and delete access for destinations. Other destinations require provider write permissions. Test the connection before saving. Select a folder, create a job and analyze it before syncing. Duplicate names in a cloud folder stop listing because path-based jobs cannot safely distinguish them.

Provider setup references [Google Drive](https://rclone.org/drive/), [OneDrive](https://rclone.org/onedrive/), [MEGA](https://rclone.org/mega/), [S3](https://rclone.org/s3/).
