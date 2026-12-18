# KAVACH (ಕವಚ)

**Karnataka AI-based Verification & Alerting for Court Honour**

*Proactive Bilingual Compliance & Contempt-Risk Shield for the Bangalore Development Authority*

Review English and Kannada orders, verify directions and dates, assign work to officers, and track compliance through the register, alerts and oversight dashboard.

## Try a sample in your browser

You need Python 3.10+ (3.13 recommended) and Node.js with npm.

**Windows (PowerShell), from the repository root:**

```powershell
.\bda-prototype\start-staging.ps1 -Demo
```

**macOS / Linux:**

```bash
./bda-prototype/start-staging.sh --demo
```

Open [Court order review](http://127.0.0.1:8780/) and select **Try sample order**. KAVACH reads a synthetic two-page order and lists four candidate directions, with the source wording highlighted on the page. **Try scanned Kannada sample** runs local OCR on a scanned English-and-Kannada order. Use the **English / ಕನ್ನಡ** switch at the top to change the interface language. The launcher installs dependencies and starts a local Python server. Press Ctrl+C in the terminal to stop it.

**Open public BDA orders** shows Karnataka High Court judgments after you build the local archive with `python bda-prototype/public_orders.py`, which downloads public judgments and needs internet access. Until then that tab says it is empty.

Demo mode uses an unauthenticated SQLite register for public and synthetic orders. For signed-in review, court search, evidence storage, officer assignments and MFA, follow the [staging setup](bda-prototype/STAGING.md). The two modes use separate databases.

## Verify the application

```powershell
.\bda-prototype\start-staging.ps1 -Test      # Windows
```

```bash
./bda-prototype/start-staging.sh --test        # macOS / Linux
```

See the [verification report](bda-prototype/STAGING-VERIFICATION.md) for the browser rehearsal, data sources and limits of the staging environment.
