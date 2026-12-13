# Deploy Angel One live service on Google Cloud Run

This deploys only the separate read-only Angel One backend. It does not change the NSE EOD GitHub Actions workflow or GitHub Pages build.

## Why Cloud Run

Cloud Run supports WebSockets. Its WebSocket request timeout is at most 60 minutes, so clients must reconnect. A persistent upstream Angel One collector needs an instance kept running with CPU allocated. This configuration uses one minimum and one maximum instance, instance CPU allocation, and a 60-minute request timeout. It is a paid, continuously provisioned configuration; set a Google Cloud budget alert before deploying.

## 1. Create Google Cloud project and billing

1. Open https://console.cloud.google.com/
2. Create or select a Google Cloud project.
3. Link a billing account. Cloud Run, Cloud Build, Artifact Registry and Secret Manager may incur charges.
4. Choose region `asia-south1` (Mumbai) unless your latency/compliance requirements suggest another region.

## 2. Enable required APIs

Enable:
- Cloud Run API
- Cloud Build API
- Artifact Registry API
- Secret Manager API
- Cloud Resource Manager API

## 3. Create Artifact Registry repository

In Artifact Registry, create a Docker repository:
- Name: `nse-investment`
- Region: `asia-south1`
- Format: Docker

## 4. Store Angel One credentials privately

In Secret Manager create these four secrets (exact IDs):
- `angel-api-key`
- `angel-client-code`
- `angel-pin`
- `angel-totp-secret`

Add each value using the Google Cloud Console secret editor. The TOTP secret is the authenticator seed, not a six-digit OTP. Do not add any credential to GitHub repository files, Actions variables, build substitutions, frontend JavaScript, or chat.

Grant the Cloud Run runtime service account Secret Manager Secret Accessor access to these four secrets. Grant the Cloud Build deployment service account permission to deploy Cloud Run and act as the runtime service account, and permission to push to the Artifact Registry repository.

## 5. Connect GitHub to Cloud Build

1. Open Cloud Build → Triggers.
2. Connect the GitHub repository `Bharath2212-dec/NSE-Investment-Intelligence`.
3. Create a trigger for branch `feature/angelone-live-feed`.
4. Configuration: Cloud Build configuration file, path `cloudbuild.yaml`.
5. Use the substitutions in that file. Default region is `asia-south1`.

The build deploys a private Cloud Run service (`--no-allow-unauthenticated`). Do not make it public just to get the first deployment working. We will add an authenticated browser-to-backend path before connecting it to the public GitHub Pages frontend.

## 6. Verify service

After a successful Cloud Build deployment, open Cloud Run → `nse-angel-live` → Logs and Revisions. Check startup logs and the service health endpoint from an authenticated Cloud Shell session.

Expected status once Angel One credentials and API access are valid:
- `authenticated: true`
- `connected: true`
- `subscribed` greater than zero
- `last_message_at` updates during market activity

If login fails, confirm API access, client code, PIN, TOTP seed and the current Angel One SmartAPI requirements. Never print secret values into logs.

## Cost and reliability notes

- This is not a guaranteed free deployment. Minimum one instance with CPU always allocated can incur charges while idle. Set a billing budget and alerts.
- Cloud Run may restart instances; the application must reconnect to Angel One and refresh authentication as needed.
- Cloud Run WebSocket clients must reconnect at least once per hour due to the 60-minute request timeout.
- The initial collector is limited to the configured watchlist. Do not subscribe to the entire NSE universe until subscription limits and actual feed coverage are validated.
- Market events are event-driven; a security does not necessarily emit a new tick every second.
- The service is private until an authenticated browser integration is implemented. No trading/order endpoints are included.
