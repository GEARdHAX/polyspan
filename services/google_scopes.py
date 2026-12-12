"""OAuth scope constants shared with read-only sign-in checks, without initializing logging."""

SCOPES = ['https://www.googleapis.com/auth/gmail.send', 'https://www.googleapis.com/auth/spreadsheets']
READ_SCOPE = 'https://www.googleapis.com/auth/gmail.readonly'
SCOPES_WITH_READ = SCOPES + [READ_SCOPE]
