# Privacy Policy — Polyspan

Polyspan is open-source software that each user runs on their own computer to send and track their own
outreach email. It is not a hosted service: the project's maintainers do not receive, store or process any
user's data.

## What the app accesses
When you sign in with Google, Polyspan asks for access to:

- **Gmail (send and read-only):** to send your own emails, and to read reply and delivery-failure messages so
  their status can be recorded.
- **Google Sheets:** to read your own spreadsheet of contacts and to write a status value (such as
  "EMAIL_SENT") back into it.

## What happens to the data
- All processing happens on your own computer.
- Data is stored only in your own Google account and on your computer, including Windows Credential Manager.
- The app does **not** sell, share, transfer or disclose Google user data to anyone, and it does not use it
  for advertising or to train any model.
- Optional open and click tracking uses a small image and redirect link served from an address you control.
  It records only that a message was opened or a link was clicked, with a de-identified hash of the visitor,
  not the visitor's name or address. Tracking is off by default.

## Retention and deletion
Data stays until you delete it. You can revoke the app's access at any time at
https://myaccount.google.com/permissions and run `python run.py sign-out` to remove the saved Windows credential. Delete any local files (`data/`, `logs/`, `token.json`).

## Google API Services User Data Policy
Polyspan's use and transfer of information received from Google APIs adheres to the
[Google API Services User Data Policy](https://developers.google.com/terms/api-services-user-data-policy),
including the Limited Use requirements.

## Contact
Questions: open an issue at https://github.com/GEARdHAX/polyspan/issues
