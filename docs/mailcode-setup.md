# mailcode setup (one-time, you do this)

`scripts/mailcode.py` reads Outlook through Microsoft Graph and prints only a
verification code. Nothing opens your inbox in a browser. Claude never signs
in for you, and never sees your password or the tokens.

## 1. Register a personal app in Entra

1. Go to portal.azure.com and open **Microsoft Entra ID → App registrations →
   New registration**.
2. Name: `mailcode`. Supported account types: **Personal Microsoft accounts
   only**. Leave Redirect URI empty. Click Register.
3. Open **Authentication**. Under Advanced settings, set **Allow public client
   flows** to **Yes**. Save.
4. Open **API permissions → Add a permission → Microsoft Graph → Delegated
   permissions**. Add **Mail.Read**. If `offline_access` is listed, add it too.
   Do not add any other permission.
5. On **Overview**, copy the **Application (client) ID**.

## 2. Save the client id

Save it in a file outside the repo (the id is not a secret, but keep the file
private anyway):

```
mkdir -p ~/.config/mailcode
printf '{"client_id": "PASTE-CLIENT-ID-HERE"}\n' > ~/.config/mailcode/config.json
chmod 600 ~/.config/mailcode/config.json
```

## 3. Sign in once

```
python3 scripts/mailcode.py login
```

It prints two lines, `Open: <url>` and `Code: <code>`. Open the URL in any
browser, enter the code, and sign in with your outlook.com account. Approve
Mail.Read when Microsoft asks. The script then stores the tokens at
`~/.config/mailcode/token.json` (mode 600). Refresh is automatic. If the
refresh token ever expires, run `login` again.

## 4. Test with a real verification email

Start an application that sends a code, such as a Greenhouse or Ashby
"verify your email" step, then within a minute run:

```
python3 scripts/mailcode.py code --sender greenhouse --since 10m --wait 120
```

Stdout is only the code, for example `482913`. Exit codes: 0 code printed,
1 error, 2 no code before `--wait` ran out. Use `--sender ashby`, `lever` or
`workday` for other ATS senders. Anything else is taken as an exact domain.

## Notes

- Magic links are not extracted. A `--links` flag is not implemented (off
  until you decide).
- To revoke access, delete `~/.config/mailcode/token.json` and remove the app
  under your Microsoft account's app permissions (account.live.com/consent/Manage).
