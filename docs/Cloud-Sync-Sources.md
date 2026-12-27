# Cloud sync sources

Google Drive, OneDrive, MEGA and S3 can be used as read-only sources for local or supported remote destinations. Browse folders, test access, analyze and run one-way copy jobs through the existing workspace. Cloud destinations, two-way sync, shared public links and cloud change monitoring are unavailable in this increment. The file manager can read cloud files and rejects writes to these sources.

## Setup

The Docker image includes rclone 1.70.3 from the official rclone image. Direct installations must install a trusted rclone build with the `drive`, `onedrive`, `mega` and `s3` backends on the server PATH. Some distribution packages omit MEGA. Check `rclone help backends` before configuring a source. Run `rclone config` on a trusted machine to configure the relevant backend. Follow the [rclone remote setup guide](https://rclone.org/remote_setup/) for headless hosts. Use credentials with only the necessary read permissions.

In Sync sources, select the provider and enter a single JSON object containing only the fields below in Cloud configuration JSON. Use the values from the corresponding rclone configuration, omitting its section name and `type`. The examples contain placeholders. Treat the entire object as a secret. Keep it out of shell history, logs and shared files. Cink Stor encrypts it with the existing credential key. rclone receives a temporary private configuration file during use, which is removed on close. Protect the application temporary directory and host backups.

| Provider | Required fields | Optional fields |
| --- | --- | --- |
| Google Drive | `token` | `client_id`, `client_secret`, `root_folder_id` |
| OneDrive | `token`, `drive_id`, `drive_type` | `client_id`, `client_secret` |
| MEGA | `user`, `pass` | None |
| S3 | `provider`, `access_key_id`, `secret_access_key` | `region`, `endpoint`, `session_token` |

For a public S3 bucket, use `{"provider":"AWS","anonymous":"true"}` and optionally set `region`. Anonymous mode rejects credentials and remains read-only. The bucket must permit public listing and reads.

The OAuth `token` is the JSON **string** from rclone configuration, including its refresh token. OneDrive `drive_type` is `personal`, `business` or `documentLibrary`. Configure the drive with rclone first to obtain its drive ID. Refreshed tokens are saved to the encrypted connection when the session closes, provided the saved credential has not changed. For MEGA, `pass` is the obscured value produced by `rclone config`; obscuring alone does not encrypt a password. For S3, use `AWS` or the rclone provider name and set an HTTPS endpoint for compatible services. Custom endpoints receive the supplied credentials and must be trusted.

Examples of the JSON shape

```json
{"provider":"AWS","access_key_id":"EXAMPLE","secret_access_key":"EXAMPLE","region":"us-east-1"}
```

```json
{"token":"{\"access_token\":\"EXAMPLE\",\"token_type\":\"Bearer\",\"refresh_token\":\"EXAMPLE\",\"expiry\":\"2030-01-01T00:00:00Z\"}"}
```

Set the folder path relative to the configured drive root. For S3, use `/bucket-name/prefix` and grant list and object-read access to that bucket and prefix. Test the connection before saving. Select a folder, create a job and analyze it before syncing. Duplicate names in a cloud folder stop listing because path-based jobs cannot safely distinguish them. Public MEGA links are unsupported.

Provider setup references [Google Drive](https://rclone.org/drive/), [OneDrive](https://rclone.org/onedrive/), [MEGA](https://rclone.org/mega/), [S3](https://rclone.org/s3/).
