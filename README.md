# KAVACH (ಕವಚ)

**Karnataka AI-based Verification & Alerting for Court Honour**

*Proactive Bilingual Compliance & Contempt-Risk Shield for the Bangalore Development Authority*

Review English and Kannada orders, verify directions and dates, assign work to officers, and track compliance through the register, alerts and oversight dashboard.

## Try a sample in your browser

From the repository root in Windows PowerShell with Python 3.13 and Node.js with npm installed, run

```powershell
.\bda-prototype\start-staging.ps1 -Demo
```

Open [Court order review](http://127.0.0.1:8780/) and select **Try sample order**. The launcher installs dependencies and starts a local Python server. Press Ctrl+C in the terminal to stop it.

Demo mode uses an unauthenticated SQLite register for public and synthetic orders. For signed-in review, court search, evidence storage, officer assignments and MFA, follow the [staging setup](bda-prototype/STAGING.md). The two modes use separate databases.

## Verify the application

```powershell
.\bda-prototype\start-staging.ps1 -Test
```

See the [verification report](bda-prototype/STAGING-VERIFICATION.md) for the browser rehearsal, data sources and limits of the staging environment.
