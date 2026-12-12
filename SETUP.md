# One-time setup (channel owner)

These steps need the channel owner's own Google and GitHub accounts, so only Ahsan can do them.
They take about 20 minutes. Keep every ID, secret and token private: they go only into GitHub's
Secrets page, never into a chat or a message.

## 1. Verify the channel with your phone

Open https://www.youtube.com/verify while signed in to the channel and follow the steps.
This allows videos longer than 15 minutes and custom thumbnails.

## 2. Make a Google Cloud project

1. Open https://console.cloud.google.com and sign in with the same Google account as the channel.
2. Create a new project, for example **GTA6 Upload Robot**.
3. In **APIs & Services > Library**, enable these three: **YouTube Data API v3**, **YouTube Analytics API**,
   **Google Drive API**.

## 3. Set up the sign-in screen

1. Go to **APIs & Services > OAuth consent screen** (also called **Google Auth Platform**).
2. Choose **External**, give the app a name (for example "GTA6 Upload Robot") and your own email.
3. Under **Audience**, press **Publish app** so it's "In production". Otherwise Google ends the
   robot's sign-in every 7 days.

## 4. Make the robot's login keys

1. Go to **APIs & Services > Credentials > Create credentials > OAuth client ID**.
2. Type: **Web application**.
3. Under **Authorized redirect URIs**, add `https://developers.google.com/oauthplayground`
4. Save. Keep the **Client ID** and **Client secret** open for step 5 and 6.

## 5. Give the robot permission

1. Open https://developers.google.com/oauthplayground
2. Press the gear icon (top right), tick **Use your own OAuth credentials**, paste the Client ID and secret.
3. In **Step 1**, paste these four lines into the box at the bottom, then press **Authorize APIs**:
   ```
   https://www.googleapis.com/auth/drive
   https://www.googleapis.com/auth/youtube.upload
   https://www.googleapis.com/auth/youtube.force-ssl
   https://www.googleapis.com/auth/yt-analytics.readonly
   ```
4. Sign in with the channel's Google account and pick the channel.
   Google shows "Google hasn't verified this app" because it's your own new app:
   press **Advanced**, then **Go to GTA6 Upload Robot**, then **Allow**.
5. In **Step 2**, press **Exchange authorization code for tokens** and copy the **Refresh token**.

If the channel is a Brand Account (a separate channel inside your Google account), repeat step 5
once more choosing your personal account instead, and keep that second refresh token for
`DRIVE_REFRESH_TOKEN` below.

## 6. Put the keys into GitHub

In the robot's GitHub repository: **Settings > Secrets and variables > Actions > New repository secret**.

| Name | Value |
| --- | --- |
| `GOOGLE_CLIENT_ID` | Client ID from step 4 |
| `GOOGLE_CLIENT_SECRET` | Client secret from step 4 |
| `GOOGLE_REFRESH_TOKEN` | Refresh token from step 5 |
| `DRIVE_REFRESH_TOKEN` | Only for a Brand Account channel, the second token |

## 7. Ask Google to allow public uploads

Uploads from a new app stay private until Google audits it. Search for
**"YouTube API Services Audit and Quota Extension Form"**, and submit it from the same Google account.
Claude can draft the answers. Until it's approved, each video needs switching to public in YouTube Studio.
