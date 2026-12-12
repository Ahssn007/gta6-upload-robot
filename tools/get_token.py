"""Backup way to get the refresh token on your own PC (the setup guide's main way needs no install).

  pip install google-auth-oauthlib
  python tools/get_token.py client_secret.json

A browser opens: sign in to the Google account that owns the channel and allow access.
The refresh token is printed. Paste it into GitHub > Settings > Secrets as GOOGLE_REFRESH_TOKEN.
Never send it to anyone.
"""
import sys

from google_auth_oauthlib.flow import InstalledAppFlow

SCOPES = [
    "https://www.googleapis.com/auth/drive",
    "https://www.googleapis.com/auth/youtube.upload",
    "https://www.googleapis.com/auth/youtube.force-ssl",
    "https://www.googleapis.com/auth/yt-analytics.readonly",
]

flow = InstalledAppFlow.from_client_secrets_file(sys.argv[1], SCOPES)
creds = flow.run_local_server(port=0, access_type="offline", prompt="consent")
print("\nGOOGLE_REFRESH_TOKEN =", creds.refresh_token)
