# How to Download Your OAuth2 Client Secret JSON

## Your Client ID
```
142373879135-a5sqbdk9457ovfqe8fhn4i89tu66ejna.apps.googleusercontent.com
```

## Step-by-Step Instructions

### Step 1: Open Google Cloud Console
1. Go to [Google Cloud Console](https://console.cloud.google.com)
2. You should be logged in with your Google account
3. If not, click "Sign in" and use your Google credentials

### Step 2: Select Your Project
At the top of the page, you'll see a **project dropdown**:
```
┌─────────────────────────────────┐
│  Select a project               │  ← Click here
└─────────────────────────────────┘
```

Look for a project that matches:
- Your property name, OR
- "airbnb-bot", "vrbo-bot", "property-sync", OR
- Project ID containing "142373879135" (your project number)

If you don't see it:
- Check if you need to scroll down in the project list
- The project may be in a different organization/folder

**Once selected, you should see the project name at the top**

### Step 3: Navigate to Credentials
1. In the left sidebar, click **APIs & Services** → **Credentials**

You should now see a page that says "Credentials" with several sections:
```
┌─ OAuth 2.0 Client IDs
│  ├─ Desktop application
│  ├─ Web application
│  ├─ Mobile application
│  └─ etc.
│
├─ API Keys
│
├─ Service Accounts
│
└─ etc.
```

### Step 4: Find Your Client ID

Look for the **OAuth 2.0 Client IDs** section. You should see entries like:

```
┌─────────────────────────────────────────────────┐
│ Type: Desktop application                       │
│ Name: (may be blank or have a name)             │
│ Client ID: 142373879135-a5sqbdk9457ovfqe8fhn... │  ← This is yours!
│ Created: [date]                                 │
└─────────────────────────────────────────────────┘
```

**If you don't see any Desktop application entries:**
- You may need to create one (see Section B below)
- Or your credentials may be under "Web application"

### Step 5: Download the JSON

1. Click on the **Desktop application** entry (the one with your Client ID)
2. A details panel will open on the right side
3. Look for a **Download button** (⬇️) at the top right of the panel
4. Click it to download the JSON file

The file will be named something like:
```
client_secret_142373879135-a5sqbdk9457ovfqe8fhn4i89tu66ejna.apps.googleusercontent.com.json
```

### Step 6: Rename and Place the File

1. Rename the downloaded file to:
   ```
   gmail_client_secret.json
   ```

2. Move it to the project root directory:
   ```
   /Users/andregranadeiro/Library/CloudStorage/OneDrive-IESEG/Property sync/gmail_client_secret.json
   ```

**Verify it's in the right place:**
```bash
ls -la "/Users/andregranadeiro/Library/CloudStorage/OneDrive-IESEG/Property sync/gmail_client_secret.json"
# Should show the file exists
```

---

## Section B: If You Don't Have a Desktop Application Credential

If you don't see a "Desktop application" OAuth 2.0 Client ID, you'll need to create one:

### Create OAuth2 Credentials

1. In the **Credentials** page, click **Create Credentials** (blue button, top)
2. Select **OAuth Client ID**
3. You may be asked to configure a consent screen first:
   - Click "Configure Consent Screen"
   - Choose **External** user type
   - Fill in required fields (app name, user support email, etc.)
   - Click **Save and Continue**
   - Scopes: Add `gmail.readonly` (or search for it)
   - Click **Save and Continue**
   - Add test users if needed (your own email)
   - Click **Back to Credentials**

4. Back on the Credentials page, click **Create Credentials** again
5. Choose **OAuth Client ID**
6. Select **Desktop application** as the Application Type
7. Name it something like "Property Bot" (optional)
8. Click **Create**
9. A dialog will appear with your Client ID and Secret
10. Click **Download** (⬇️) to get the JSON file

---

## Section C: If You Still Can't Find It

### Option 1: Check Your Project
Make sure you're in the right Google Cloud project:
- The project should have Gmail API enabled
- Check the project name/ID at the top of the page
- Your Client ID should be: `142373879135-a5sqbdk9457ovfqe8fhn4i89tu66ejna.apps.googleusercontent.com`

### Option 2: Enable the Gmail API
Sometimes the credentials exist but Gmail API isn't enabled:
1. Go to **APIs & Services** → **Enabled APIs & Services**
2. Search for "Gmail API"
3. Click it and click **Enable**
4. Go back to Credentials and try again

### Option 3: List All Projects
You may have the credential in a different Google Cloud project:
1. At the top, click the **project selector** dropdown
2. Look through all projects
3. Check each one for your Client ID (142373879135-...)

---

## What the Downloaded File Should Look Like

Once you have the JSON file, open it in a text editor. It should contain something like:

```json
{
  "installed": {
    "client_id": "142373879135-a5sqbdk9457ovfqe8fhn4i89tu66ejna.apps.googleusercontent.com",
    "project_id": "your-project-id",
    "auth_uri": "https://accounts.google.com/o/oauth2/auth",
    "token_uri": "https://oauth2.googleapis.com/token",
    "auth_provider_x509_cert_url": "https://www.googleapis.com/oauth2/v1/certs",
    "client_secret": "GOCSPX-...",
    "redirect_uris": ["http://localhost"]
  }
}
```

**Key things to verify:**
- ✓ Top-level key is `"installed"` (not `"web"`)
- ✓ `client_id` matches your Client ID
- ✓ Has `client_secret` field (not empty)
- ✓ `token_uri` is `https://oauth2.googleapis.com/token`

---

## Next Steps Once You Have the File

1. Save it as `gmail_client_secret.json` in the project root
2. Run the test script to verify:
   ```bash
   cd "/Users/andregranadeiro/Library/CloudStorage/OneDrive-IESEG/Property sync"
   python test_gmail_oauth.py
   ```
3. Run the setup script:
   ```bash
   GMAIL_OAUTH_CLIENT_SECRET_JSON=./gmail_client_secret.json python setup_gmail_auth.py
   ```

---

## Still Stuck?

If you're still having trouble finding the credentials:

1. **Screenshot the Google Cloud Console** (you can share what you see)
2. **Check if this is the right Google account** (the one that owns the property listings)
3. **Verify the project exists** — search for project ID `142373879135`
4. **Create new credentials** using Section B above if needed

The credentials MUST be in the same Google Cloud project where your Client ID `142373879135-...` was created.
