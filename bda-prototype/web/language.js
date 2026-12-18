(() => {
  const kannadaLabels = new Map(Object.entries({
    'Court order review': 'ನ್ಯಾಯಾಲಯದ ಆದೇಶ ಪರಿಶೀಲನೆ',
    'Choose PDFs': 'ಪಿಡಿಎಫ್ ಆಯ್ಕೆಮಾಡಿ',
    'Calendar': 'ಕ್ಯಾಲೆಂಡರ್',
    'Karnataka AI-based Verification & Alerting for Court Honour': 'ನ್ಯಾಯಾಲಯದ ಗೌರವಕ್ಕಾಗಿ ಕರ್ನಾಟಕದ ಎಐ ಆಧಾರಿತ ಪರಿಶೀಲನೆ ಮತ್ತು ಎಚ್ಚರಿಕೆ ವ್ಯವಸ್ಥೆ',
    'Proactive Bilingual Compliance & Contempt-Risk Shield for the Bangalore Development Authority': 'ಬೆಂಗಳೂರು ಅಭಿವೃದ್ಧಿ ಪ್ರಾಧಿಕಾರಕ್ಕಾಗಿ ದ್ವಿಭಾಷಾ ನ್ಯಾಯಾಲಯ ಆದೇಶ ಪಾಲನೆ ಮತ್ತು ನ್ಯಾಯಾಂಗ ನಿಂದನೆಯ ಅಪಾಯದ ಮುನ್ನೆಚ್ಚರಿಕೆ ವ್ಯವಸ್ಥೆ',
    'Advanced OCR settings': 'ಸುಧಾರಿತ OCR ಸೆಟ್ಟಿಂಗ್‌ಗಳು',
    'Authenticator code (MFA accounts)': 'ದೃಢೀಕರಣ ಕೋಡ್ (MFA ಖಾತೆಗಳು)',
    'Document settings': 'ದಾಖಲೆ ಸೆಟ್ಟಿಂಗ್‌ಗಳು',
    'Order source': 'ಆದೇಶದ ಮೂಲ',
    'Reference number': 'ಉಲ್ಲೇಖ ಸಂಖ್ಯೆ',
    'Enter your BDA account and authenticator code.': 'ನಿಮ್ಮ ಬಿಡಿಎ ಖಾತೆ ಮತ್ತು ದೃಢೀಕರಣ ಕೋಡ್ ನಮೂದಿಸಿ.',
    'Pilot sign-in': 'ಪ್ರಾಯೋಗಿಕ ವ್ಯವಸ್ಥೆಗೆ ಪ್ರವೇಶ',
    'Use the account created for this local pilot.': 'ಈ ಪ್ರಾಯೋಗಿಕ ವ್ಯವಸ್ಥೆಗಾಗಿ ರಚಿಸಿದ ಖಾತೆಯನ್ನು ಬಳಸಿ.',
    'Username': 'ಬಳಕೆದಾರರ ಹೆಸರು',
    'Password': 'ಗುಪ್ತಪದ',
    'Sign in': 'ಪ್ರವೇಶಿಸಿ',
    'Sign out': 'ನಿರ್ಗಮಿಸಿ',
    'Review order': 'ಆದೇಶ ಪರಿಶೀಲಿಸಿ',
    'Case register': 'ಪ್ರಕರಣಗಳ ನೋಂದಣಿ',
    'Alerts': 'ಎಚ್ಚರಿಕೆಗಳು',
    'Compliance overview': 'ಅನುಪಾಲನೆ ಅವಲೋಕನ',
    'Deadline alerts': 'ಗಡುವಿನ ಎಚ್ಚರಿಕೆಗಳು',
    'Inbox': 'ಸ್ವೀಕೃತ ಸೂಚನೆಗಳು',
    'Show': 'ತೋರಿಸಿ',
    'Unacknowledged': 'ಸ್ವೀಕೃತಿ ದೃಢೀಕರಿಸದ ಸೂಚನೆಗಳು',
    'All current notices': 'ಎಲ್ಲ ಪ್ರಸ್ತುತ ಸೂಚನೆಗಳು',
    'Case': 'ಪ್ರಕರಣ',
    'Notice and recipient': 'ಸೂಚನೆ ಮತ್ತು ಸ್ವೀಕರಿಸುವವರು',
    'Verified date': 'ಪರಿಶೀಲಿಸಿದ ದಿನಾಂಕ',
    'Acknowledgment': 'ಸ್ವೀಕೃತಿ',
    'Open public BDA orders': 'ಸಾರ್ವಜನಿಕ ಬಿಡಿಎ ಆದೇಶಗಳನ್ನು ತೆರೆಯಿರಿ',
    'Source evidence': 'ಮೂಲ ದಾಖಲೆ',
    'Reviewed direction': 'ಪರಿಶೀಲಿಸಿದ ನಿರ್ದೇಶನ',
    'Register direction': 'ನಿರ್ದೇಶನವನ್ನು ನೋಂದಾಯಿಸಿ',
    'Case reference': 'ಪ್ರಕರಣದ ಉಲ್ಲೇಖ',
    'Responsible wing': 'ಜವಾಬ್ದಾರಿಯುತ ವಿಭಾಗ',
    'Responsible officer': 'ಜವಾಬ್ದಾರಿಯುತ ಅಧಿಕಾರಿ',
    'Executive compliance brief': 'ಅನುಪಾಲನೆಯ ಕಾರ್ಯನಿರ್ವಾಹಕ ಸಾರಾಂಶ',
    'Language': 'ಭಾಷೆ',
  }));

  const entries = `
Bangalore Development Authority|ಬೆಂಗಳೂರು ಅಭಿವೃದ್ಧಿ ಪ್ರಾಧಿಕಾರ
BDA Legal Cell|ಬಿಡಿಎ ಕಾನೂನು ಕೋಶ
Local workspace|ಸ್ಥಳೀಯ ಕಾರ್ಯಸ್ಥಳ
Local document processing|ಸ್ಥಳೀಯ ದಾಖಲೆ ಸಂಸ್ಕರಣೆ
Optional external AI|ಐಚ್ಛಿಕ ಬಾಹ್ಯ ಎಐ
Legal Cell Reviewer|ಕಾನೂನು ಕೋಶದ ಪರಿಶೀಲಕರು
Wing Officer|ವಿಭಾಗದ ಅಧಿಕಾರಿ
commissioner|ಆಯುಕ್ತರು
Navigation|ಮುಖ್ಯ ಮೆನು
Workspace|ಕಾರ್ಯಸ್ಥಳ
Upload an order to identify directions, property details and deadlines for verification.|ನಿರ್ದೇಶನಗಳು, ಆಸ್ತಿ ವಿವರಗಳು ಮತ್ತು ಗಡುವುಗಳನ್ನು ಪರಿಶೀಲಿಸಲು ಆದೇಶವನ್ನು ಅಪ್‌ಲೋಡ್ ಮಾಡಿ.
Drop court orders here|ನ್ಯಾಯಾಲಯದ ಆದೇಶಗಳನ್ನು ಇಲ್ಲಿ ಹಾಕಿ
English or Kannada PDFs · 20 MB and 100 pages per file|ಇಂಗ್ಲಿಷ್ ಅಥವಾ ಕನ್ನಡ PDF · ಪ್ರತಿ ಕಡತಕ್ಕೆ 20 MB ಮತ್ತು 100 ಪುಟಗಳ ಮಿತಿ
PDF upload|PDF ಅಪ್‌ಲೋಡ್
Certified copy|ಪ್ರಮಾಣೀಕೃತ ಪ್ರತಿ
High Court export|ಹೈಕೋರ್ಟ್‌ನಿಂದ ಪಡೆದ ಪ್ರತಿ
eCourts export|eCourts ಪ್ರತಿ
eOffice export|eOffice ಪ್ರತಿ
(optional)|ಐಚ್ಛಿಕ
Receipt or file number|ಸ್ವೀಕೃತಿ ಅಥವಾ ಕಡತ ಸಂಖ್ಯೆ
Read scanned pages with local OCR|ಸ್ಕ್ಯಾನ್ ಮಾಡಿದ ಪುಟಗಳನ್ನು ಸ್ಥಳೀಯ OCR ಮೂಲಕ ಓದಿ
Read every page as an image|ಪ್ರತಿ ಪುಟವನ್ನೂ ಚಿತ್ರವಾಗಿ ಓದಿ
Specific page|ನಿರ್ದಿಷ್ಟ ಪುಟ
Recent directions|ಇತ್ತೀಚಿನ ನಿರ್ದೇಶನಗಳು
Find a Bengaluru High Court judgment|ಬೆಂಗಳೂರು ಪೀಠದ ತೀರ್ಪು ಹುಡುಕಿ
Find disposed cases|ಇತ್ಯರ್ಥವಾದ ಪ್ರಕರಣಗಳನ್ನು ಹುಡುಕಿ
Public archive matches|ಸಾರ್ವಜನಿಕ ಸಂಗ್ರಹದ ಫಲಿತಾಂಶಗಳು
Review selected order|ಆಯ್ದ ಆದೇಶ ಪರಿಶೀಲಿಸಿ
Public court PDF link|ಸಾರ್ವಜನಿಕ ನ್ಯಾಯಾಲಯದ PDF ಕೊಂಡಿ
Import PDF|PDF ಆಮದು ಮಾಡಿ
Find orders|ಆದೇಶಗಳನ್ನು ಹುಡುಕಿ
Judgment year|ತೀರ್ಪಿನ ವರ್ಷ
Karnataka High Court|ಕರ್ನಾಟಕ ಉಚ್ಚ ನ್ಯಾಯಾಲಯ
Previous reviews for this PDF|ಈ PDF ನ ಹಿಂದಿನ ಪರಿಶೀಲನೆಗಳು
Export review JSON|ಪರಿಶೀಲನೆಯ JSON ಪಡೆಯಿರಿ
Suggested Kannada readings · check against the original|ಸೂಚಿತ ಕನ್ನಡ ಪದಗಳು · ಮೂಲದೊಂದಿಗೆ ಪರಿಶೀಲಿಸಿ
Original ↗|ಮೂಲ ಪ್ರತಿ ↗
Zoom|ಹಿಗ್ಗಿಸಿ
Manual review needed|ಹಸ್ತಚಾಲಿತ ಪರಿಶೀಲನೆ ಅಗತ್ಯ
Check the complete order for directions and deadlines.|ನಿರ್ದೇಶನ ಮತ್ತು ಗಡುವುಗಳಿಗಾಗಿ ಸಂಪೂರ್ಣ ಆದೇಶ ಪರಿಶೀಲಿಸಿ.
Open original PDF|ಮೂಲ PDF ತೆರೆಯಿರಿ
Candidate direction|ಪರಿಶೀಲಿಸಬೇಕಾದ ನಿರ್ದೇಶನ
Deadline wording|ಗಡುವಿನ ಪಠ್ಯ
Source excerpts|ಮೂಲ ಪಠ್ಯದ ಭಾಗಗಳು
Project a date|ದಿನಾಂಕ ಅಂದಾಜಿಸಿ
Wording from the order|ಆದೇಶದಲ್ಲಿನ ಪಠ್ಯ
Save review|ಪರಿಶೀಲನೆ ಉಳಿಸಿ
Verified due date|ಪರಿಶೀಲಿಸಿದ ಗಡುವು
Add to register|ನೋಂದಣಿಗೆ ಸೇರಿಸಿ
Public judgments|ಸಾರ್ವಜನಿಕ ತೀರ್ಪುಗಳು
Verified register|ಪರಿಶೀಲಿತ ನೋಂದಣಿ
e-Office architecture ↗|ಇ-ಕಚೇರಿ ವಿನ್ಯಾಸ ↗
Disposed writ petitions|ಇತ್ಯರ್ಥವಾದ ರಿಟ್ ಅರ್ಜಿಗಳು
Disposed writ appeals|ಇತ್ಯರ್ಥವಾದ ರಿಟ್ ಮೇಲ್ಮನವಿಗಳು
Eight-week wording|ಎಂಟು ವಾರಗಳ ಉಲ್ಲೇಖ
Projected date passed|ಅಂದಾಜು ಗಡುವು ಮೀರಿದೆ
Layout mentions|ಬಡಾವಣೆಗಳ ಉಲ್ಲೇಖ
Distinct cases mentioning each layout. A judgment may cite several layouts or earlier cases.|ಪ್ರತಿ ಬಡಾವಣೆಯನ್ನು ಉಲ್ಲೇಖಿಸಿದ ಪ್ರಕರಣಗಳ ಸಂಖ್ಯೆ. ಒಂದೇ ತೀರ್ಪಿನಲ್ಲಿ ಹಲವು ಬಡಾವಣೆಗಳ ಉಲ್ಲೇಖ ಇರಬಹುದು.
Case, survey, site or wording|ಪ್ರಕರಣ, ಸರ್ವೆ, ನಿವೇಶನ ಅಥವಾ ಪಠ್ಯ
Search public orders|ಸಾರ್ವಜನಿಕ ಆದೇಶಗಳನ್ನು ಹುಡುಕಿ
Order category|ಆದೇಶದ ಪ್ರಕಾರ
All orders|ಎಲ್ಲ ಆದೇಶಗಳು
Official downloads|ಅಧಿಕೃತ ಪ್ರತಿಗಳು
Writ petitions|ರಿಟ್ ಅರ್ಜಿಗಳು
Writ appeals|ರಿಟ್ ಮೇಲ್ಮನವಿಗಳು
Eight-week directions|ಎಂಟು ವಾರಗಳ ನಿರ್ದೇಶನಗಳು
Kannada text|ಕನ್ನಡ ಪಠ್ಯ
Show more orders|ಹೆಚ್ಚಿನ ಆದೇಶಗಳನ್ನು ತೋರಿಸಿ
Archive PDF ↗|ಸಂಗ್ರಹದ PDF ↗
Manual reading required|ಹಸ್ತಚಾಲಿತ ಪರಿಶೀಲನೆ ಅಗತ್ಯ
Open for verification →|ಪರಿಶೀಲನೆಗೆ ತೆರೆಯಿರಿ →
Unverified preview only|ಪರಿಶೀಲಿಸದ ಪೂರ್ವವೀಕ್ಷಣೆ
Eight weeks · verify trigger date|ಎಂಟು ವಾರಗಳು · ಆರಂಭದ ದಿನಾಂಕ ಪರಿಶೀಲಿಸಿ
Track verified directions, officer assignments and action taken. Deadline labels use India Standard Time.|ಪರಿಶೀಲಿತ ನಿರ್ದೇಶನಗಳು, ನಿಯೋಜಿತ ಅಧಿಕಾರಿಗಳು ಮತ್ತು ಕೈಗೊಂಡ ಕ್ರಮಗಳನ್ನು ಗಮನಿಸಿ. ಗಡುವಿಗೆ ಭಾರತೀಯ ಪ್ರಮಾಣಿತ ಸಮಯ ಅನ್ವಯಿಸುತ್ತದೆ.
Directions|ನಿರ್ದೇಶನಗಳು
All directions|ಎಲ್ಲ ನಿರ್ದೇಶನಗಳು
Search cases, directions or officers|ಪ್ರಕರಣ, ನಿರ್ದೇಶನ ಅಥವಾ ಅಧಿಕಾರಿ ಹುಡುಕಿ
Overdue or due within 7 days|ಗಡುವು ಮೀರಿದ ಅಥವಾ 7 ದಿನಗಳಲ್ಲಿ ಬಾಕಿ
Date unconfirmed|ದಿನಾಂಕ ದೃಢಪಟ್ಟಿಲ್ಲ
Legal decision pending|ಕಾನೂನು ನಿರ್ಧಾರ ಬಾಕಿ
Closed|ಮುಕ್ತಾಯ
No registered directions yet. Review an order to add one.|ನೋಂದಾಯಿತ ನಿರ್ದೇಶನಗಳಿಲ್ಲ. ಸೇರಿಸಲು ಆದೇಶ ಪರಿಶೀಲಿಸಿ.
Case and direction|ಪ್ರಕರಣ ಮತ್ತು ನಿರ್ದೇಶನ
Wing and officer|ವಿಭಾಗ ಮತ್ತು ಅಧಿಕಾರಿ
Due date|ಗಡುವು
Status|ಸ್ಥಿತಿ
Export to e-Office / eFile JSON|ಇ-ಕಚೇರಿ / eFile JSON ಪಡೆಯಿರಿ
Case compliance report|ಪ್ರಕರಣದ ಪಾಲನಾ ವರದಿ
Verified direction|ಪರಿಶೀಲಿತ ನಿರ್ದೇಶನ
Record an action|ಕ್ರಮ ದಾಖಲಿಸಿ
Action|ಕ್ರಮ
Recorded by|ದಾಖಲಿಸಿದವರು
Assigned officer|ನಿಯೋಜಿತ ಅಧಿಕಾರಿ
Legal Cell decision|ಕಾನೂನು ಕೋಶದ ನಿರ್ಧಾರ
Decision|ನಿರ್ಧಾರ
Comply|ಪಾಲಿಸಿ
Seek extension|ಕಾಲಾವಕಾಶ ಕೋರಿರಿ
File appeal|ಮೇಲ್ಮನವಿ ಸಲ್ಲಿಸಿ
Wing|ವಿಭಾಗ
Deadline priority|ಗಡುವಿನ ಆದ್ಯತೆ
Direction type|ನಿರ್ದೇಶನದ ಪ್ರಕಾರ
Case age|ಪ್ರಕರಣದ ಅವಧಿ
Contempt risk|ನ್ಯಾಯಾಂಗ ನಿಂದನೆಯ ಅಪಾಯ
Priority|ಆದ್ಯತೆ
Generate compliance brief|ಪಾಲನೆಯ ಸಾರಾಂಶ ರಚಿಸಿ
No directions match this view.|ಈ ಆಯ್ಕೆಗೆ ಹೊಂದುವ ನಿರ್ದೇಶನಗಳಿಲ್ಲ.
In-app reminders and overdue escalations for verified due dates. Dates use India Standard Time.|ಪರಿಶೀಲಿತ ಗಡುವುಗಳ ಜ್ಞಾಪನೆಗಳು ಮತ್ತು ಗಡುವು ಮೀರಿದ ಸೂಚನೆಗಳು. ಭಾರತೀಯ ಪ್ರಮಾಣಿತ ಸಮಯ ಅನ್ವಯಿಸುತ್ತದೆ.
No current deadline notices.|ಪ್ರಸ್ತುತ ಗಡುವಿನ ಸೂಚನೆಗಳಿಲ್ಲ.
All current notices have been acknowledged.|ಎಲ್ಲ ಸೂಚನೆಗಳ ಸ್ವೀಕೃತಿ ದೃಢಪಟ್ಟಿದೆ.
Previous|ಹಿಂದಿನ
Next|ಮುಂದಿನ
Close|ಮುಚ್ಚಿ
Mon|ಸೋಮ
Tue|ಮಂಗಳ
Wed|ಬುಧ
Thu|ಗುರು
Fri|ಶುಕ್ರ
Sat|ಶನಿ
Sun|ಭಾನು
Compliance calendar|ಪಾಲನೆ ಕ್ಯಾಲೆಂಡರ್
← Compliance overview|← ಪಾಲನೆಯ ಅವಲೋಕನ
e-Office integration|ಇ-ಕಚೇರಿ ಸಂಪರ್ಕ
Outbound REST request|ಹೊರಹೋಗುವ REST ವಿನಂತಿ
BDA register|ಬಿಡಿಎ ನೋಂದಣಿ
Approved gateway|ಅನುಮೋದಿತ ಗೇಟ್‌ವೇ
Proposed status webhook|ಪ್ರಸ್ತಾವಿತ ಸ್ಥಿತಿ ವೆಬ್‌ಹುಕ್
Gateway|ಗೇಟ್‌ವೇ
BDA legal records|ಬಿಡಿಎ ಕಾನೂನು ದಾಖಲೆಗಳು
Legal Cell|ಕಾನೂನು ಕೋಶ
Payload mapping|ದತ್ತಾಂಶ ಹೊಂದಾಣಿಕೆ
Verified starting event date|ಪರಿಶೀಲಿಸಿದ ಆರಂಭದ ದಿನಾಂಕ
Calendar arithmetic only. Check the order and counting rules before saving.|ಇದು ಕ್ಯಾಲೆಂಡರ್ ಲೆಕ್ಕ ಮಾತ್ರ. ಉಳಿಸುವ ಮೊದಲು ಆದೇಶ ಮತ್ತು ಲೆಕ್ಕದ ನಿಯಮಗಳನ್ನು ಪರಿಶೀಲಿಸಿ.
Preview date|ದಿನಾಂಕದ ಪೂರ್ವವೀಕ್ಷಣೆ
Use projected date|ಅಂದಾಜು ದಿನಾಂಕ ಬಳಸಿ
I checked the direction and deadline wording on the original PDF pages.|ಮೂಲ PDF ಪುಟಗಳಲ್ಲಿ ನಿರ್ದೇಶನ ಮತ್ತು ಗಡುವಿನ ಪಠ್ಯವನ್ನು ಪರಿಶೀಲಿಸಿದ್ದೇನೆ.
Review decision|ಪರಿಶೀಲನೆಯ ನಿರ್ಧಾರ
Pending review|ಪರಿಶೀಲನೆ ಬಾಕಿ
Direction verified|ನಿರ್ದೇಶನ ಪರಿಶೀಲಿಸಲಾಗಿದೆ
Needs more context|ಹೆಚ್ಚಿನ ಮಾಹಿತಿ ಅಗತ್ಯ
Dismissed|ತಿರಸ್ಕರಿಸಲಾಗಿದೆ
Verified due date, if known|ತಿಳಿದಿದ್ದರೆ ಪರಿಶೀಲಿಸಿದ ಗಡುವು
Review note|ಪರಿಶೀಲನಾ ಟಿಪ್ಪಣಿ
Record the date trigger, assumption or correction|ಆರಂಭದ ಘಟನೆ, ಊಹೆ ಅಥವಾ ತಿದ್ದುಪಡಿ ದಾಖಲಿಸಿ
Add to case register|ಪ್ರಕರಣಗಳ ನೋಂದಣಿಗೆ ಸೇರಿಸಿ
Fill suggested case & routing fields|ಸೂಚಿತ ಪ್ರಕರಣ ಮತ್ತು ವಿಭಾಗದ ವಿವರಗಳನ್ನು ಭರ್ತಿ ಮಾಡಿ
No directions match this filter.|ಈ ಆಯ್ಕೆಗೆ ಹೊಂದುವ ನಿರ್ದೇಶನಗಳಿಲ್ಲ.
Staging design · No live submissions|ಪರೀಕ್ಷಾ ವಿನ್ಯಾಸ · ನೇರ ಸಲ್ಲಿಕೆ ಇಲ್ಲ
Legal Cell verifies the direction and records the officer’s action.|ಕಾನೂನು ಕೋಶ ನಿರ್ದೇಶನವನ್ನು ಪರಿಶೀಲಿಸಿ ಅಧಿಕಾರಿ ಕೈಗೊಂಡ ಕ್ರಮವನ್ನು ದಾಖಲಿಸುತ್ತದೆ.
Export the subject, direction, deadline, latest action and PDF hash.|ವಿಷಯ, ನಿರ್ದೇಶನ, ಗಡುವು, ಇತ್ತೀಚಿನ ಕ್ರಮ ಮತ್ತು PDF ಹ್ಯಾಶ್ ರಫ್ತು ಮಾಡಿ.
Operator sends HTTPS POST with a bearer token and idempotency key.|ನಿರ್ವಾಹಕರು ಬೇರರ್ ಟೋಕನ್ ಮತ್ತು ಪುನರಾವರ್ತನೆ ತಡೆಯುವ ಕೀಲಿಯೊಂದಿಗೆ HTTPS POST ಕಳುಹಿಸುತ್ತಾರೆ.
Map agency identifiers, create an eFile or attach a Draft for Approval.|ಸಂಸ್ಥೆಯ ಗುರುತುಗಳನ್ನು ಹೊಂದಿಸಿ, ಇ-ಕಡತ ರಚಿಸಿ ಅಥವಾ ಅನುಮೋದನೆಗಾಗಿ ಕರಡು ಸೇರಿಸಿ.
Return file number, approval status and event ID.|ಕಡತ ಸಂಖ್ಯೆ, ಅನುಮೋದನೆಯ ಸ್ಥಿತಿ ಮತ್ತು ಘಟನೆಯ ಗುರುತನ್ನು ಹಿಂದಿರುಗಿಸಿ.
Verify sender and signature. Reject duplicate events.|ಕಳುಹಿಸಿದವರ ಗುರುತು ಮತ್ತು ಸಹಿ ಪರಿಶೀಲಿಸಿ. ಪುನರಾವರ್ತಿತ ಘಟನೆಗಳನ್ನು ತಿರಸ್ಕರಿಸಿ.
Match case and direction IDs. Record the receipt and timestamp.|ಪ್ರಕರಣ ಮತ್ತು ನಿರ್ದೇಶನದ ಗುರುತುಗಳನ್ನು ಹೊಂದಿಸಿ. ಸ್ವೀಕೃತಿ ಮತ್ತು ಸಮಯ ದಾಖಲಿಸಿ.
Review the response and evidence before closing a direction.|ನಿರ್ದೇಶನವನ್ನು ಮುಕ್ತಾಯಗೊಳಿಸುವ ಮೊದಲು ಪ್ರತಿಕ್ರಿಯೆ ಮತ್ತು ಸಾಕ್ಷ್ಯ ಪರಿಶೀಲಿಸಿ.
Missing dates and actions are null. The bridge records HTTP acceptance only. NIC field mapping, agency credentials and incoming webhook processing remain pending.|ದಿನಾಂಕ ಅಥವಾ ಕ್ರಮ ಇಲ್ಲದಿದ್ದರೆ ಮೌಲ್ಯ null. HTTP ಸ್ವೀಕೃತಿ ಮಾತ್ರ ದಾಖಲಾಗುತ್ತದೆ. NIC ಕ್ಷೇತ್ರ ಹೊಂದಾಣಿಕೆ, ಪ್ರವೇಶ ವಿವರಗಳು ಮತ್ತು ವೆಬ್‌ಹುಕ್ ಸಂಸ್ಕರಣೆ ಬಾಕಿ ಇವೆ.
Arkavathy|ಅರ್ಕಾವತಿ
Banashankari|ಬನಶಂಕರಿ
Nadaprabhu Kempegowda|ನಾಡಪ್ರಭು ಕೆಂಪೇಗೌಡ
All|ಎಲ್ಲ
Land Acquisition|ಭೂಸ್ವಾಧೀನ
Engineering|ಎಂಜಿನಿಯರಿಂಗ್
Town Planning|ನಗರ ಯೋಜನೆ
Estate / Allotment|ಆಸ್ತಿ / ಹಂಚಿಕೆ
Finance|ಹಣಕಾಸು
Highlighted source wording|ಮೂಲ ಪಠ್ಯ ಗುರುತಿಸಲಾಗಿದೆ
Highlighted OCR lines · verify against the scan|OCR ಸಾಲುಗಳನ್ನು ಗುರುತಿಸಲಾಗಿದೆ · ಸ್ಕ್ಯಾನ್‌ನೊಂದಿಗೆ ಪರಿಶೀಲಿಸಿ
Generate a grounded operational summary for the current filtered scope in English or Kannada.|ಆಯ್ಕೆ ಮಾಡಿದ ಪ್ರಕರಣಗಳ ಕಾರ್ಯಾಚರಣೆಯ ಸಾರಾಂಶವನ್ನು ಇಂಗ್ಲಿಷ್ ಅಥವಾ ಕನ್ನಡದಲ್ಲಿ ರಚಿಸಿ.
Priority uses verified due dates. Contempt risk scores overdue days, verified contempt links, pending Legal Cell decisions and case age transparently. Recurring layouts count distinct cases in the filtered results.|ಪರಿಶೀಲಿತ ಗಡುವಿನ ಆಧಾರದಲ್ಲಿ ಆದ್ಯತೆ ನೀಡಲಾಗುತ್ತದೆ. ಗಡುವು ಮೀರಿದ ದಿನಗಳು, ನಿಂದನೆ ಪ್ರಕರಣಗಳ ಸಂಬಂಧ, ಬಾಕಿ ನಿರ್ಧಾರಗಳು ಮತ್ತು ಪ್ರಕರಣದ ಅವಧಿಯಿಂದ ಅಪಾಯ ಅಂದಾಜಿಸಲಾಗುತ್ತದೆ. ಪ್ರತಿ ಬಡಾವಣೆಗೆ ಪ್ರತ್ಯೇಕ ಪ್ರಕರಣಗಳ ಸಂಖ್ಯೆ ತೋರಿಸಲಾಗಿದೆ.
No verified deadlines this month.|ಈ ತಿಂಗಳಲ್ಲಿ ಪರಿಶೀಲಿತ ಗಡುವುಗಳಿಲ್ಲ.
Rule-based review complete. Verify each candidate against the original order.|ನಿಯಮ ಆಧಾರಿತ ಪರಿಶೀಲನೆ ಪೂರ್ಣಗೊಂಡಿದೆ. ಪ್ರತಿ ನಿರ್ದೇಶನವನ್ನು ಮೂಲ ಆದೇಶದೊಂದಿಗೆ ಪರಿಶೀಲಿಸಿ.
No deadline wording detected for this item.|ಈ ನಿರ್ದೇಶನದಲ್ಲಿ ಗಡುವಿನ ಉಲ್ಲೇಖ ಕಂಡುಬಂದಿಲ್ಲ.
Verify when this trigger occurred.|ಆರಂಭದ ಘಟನೆ ನಡೆದ ದಿನಾಂಕವನ್ನು ಪರಿಶೀಲಿಸಿ.
No directions have been assigned to you.|ನಿಮಗೆ ಯಾವುದೇ ನಿರ್ದೇಶನ ನಿಯೋಜಿಸಲಾಗಿಲ್ಲ.
Loading compliance overview…|ಪಾಲನೆಯ ಅವಲೋಕನ ಲೋಡ್ ಆಗುತ್ತಿದೆ…
Review queue|ಪರಿಶೀಲನಾ ಪಟ್ಟಿ
Original PDF|ಮೂಲ PDF
Neutral citation|ತಟಸ್ಥ ಉಲ್ಲೇಖ
Order date|ಆದೇಶದ ದಿನಾಂಕ
Layout|ಬಡಾವಣೆ
Survey numbers|ಸರ್ವೆ ಸಂಖ್ಯೆಗಳು
Site numbers|ನಿವೇಶನ ಸಂಖ್ಯೆಗಳು
Extracted case & property identifiers|ಪ್ರಕರಣ ಮತ್ತು ಆಸ್ತಿಯ ವಿವರಗಳು
Source-cited suggestions · verify against the original order|ಮೂಲ ಪುಟದ ವಿವರಗಳು · ಮೂಲ ಆದೇಶದೊಂದಿಗೆ ಪರಿಶೀಲಿಸಿ
Engine confidence is a reading aid. Verify names, numbers and dates on the PDF.|OCR ವಿಶ್ವಾಸ ಮಟ್ಟ ಮಾರ್ಗದರ್ಶನಕ್ಕಾಗಿ ಮಾತ್ರ. ಹೆಸರುಗಳು, ಸಂಖ್ಯೆಗಳು ಮತ್ತು ದಿನಾಂಕಗಳನ್ನು PDF ನಲ್ಲಿ ಪರಿಶೀಲಿಸಿ.
No candidates detected.|ನಿರ್ದೇಶನಗಳು ಕಂಡುಬಂದಿಲ್ಲ.
Loading deadlines…|ಗಡುವುಗಳು ಲೋಡ್ ಆಗುತ್ತಿವೆ…
Verify the responsible party|ಜವಾಬ್ದಾರಿಯುತ ಪಕ್ಷವನ್ನು ಪರಿಶೀಲಿಸಿ
Check the condition and date trigger|ಷರತ್ತು ಮತ್ತು ಆರಂಭದ ದಿನಾಂಕ ಪರಿಶೀಲಿಸಿ
Quoted wording. Check whether the order adopts it.|ಉಲ್ಲೇಖಿತ ಪಠ್ಯ. ಈ ಆದೇಶದಲ್ಲಿ ಅದನ್ನು ಅಂಗೀಕರಿಸಲಾಗಿದೆಯೇ ಎಂದು ಪರಿಶೀಲಿಸಿ.
Earlier order referenced. Verify whether it applies to this case.|ಹಿಂದಿನ ಆದೇಶದ ಉಲ್ಲೇಖ. ಈ ಪ್ರಕರಣಕ್ಕೆ ಅದು ಅನ್ವಯಿಸುತ್ತದೆಯೇ ಎಂದು ಪರಿಶೀಲಿಸಿ.
Verify before assigning.|ನಿಯೋಜಿಸುವ ಮೊದಲು ಪರಿಶೀಲಿಸಿ.
Pending|ಬಾಕಿ
Verified|ಪರಿಶೀಲಿಸಲಾಗಿದೆ
Other direction|ಇತರೆ ನಿರ್ದೇಶನ
No specific wing keyword detected; Legal Cell review required|ನಿರ್ದಿಷ್ಟ ವಿಭಾಗ ಕಂಡುಬಂದಿಲ್ಲ. ಕಾನೂನು ಕೋಶದ ಪರಿಶೀಲನೆ ಅಗತ್ಯ
Final court disposition|ನ್ಯಾಯಾಲಯದ ಅಂತಿಮ ತೀರ್ಪು
Appeal|ಮೇಲ್ಮನವಿ
Seek Extension|ಕಾಲಾವಕಾಶ ಕೋರಿರಿ
Needs context|ಹೆಚ್ಚಿನ ಮಾಹಿತಿ ಅಗತ್ಯ
Open directions|ಬಾಕಿ ನಿರ್ದೇಶನಗಳು
Overdue|ಗಡುವು ಮೀರಿದೆ
Critical / High risk|ಅತಿ ಹೆಚ್ಚು / ಹೆಚ್ಚಿನ ಅಪಾಯ
Due today|ಇಂದು ಗಡುವು
Due in 7 days|7 ದಿನಗಳಲ್ಲಿ ಗಡುವು
Needs verified date|ದಿನಾಂಕ ಪರಿಶೀಲನೆ ಬಾಕಿ
With linked contempt petition|ನಿಂದನೆ ಅರ್ಜಿ ಸಂಬಂಧಿತ
All wings|ಎಲ್ಲ ವಿಭಾಗಗಳು
All priorities|ಎಲ್ಲ ಆದ್ಯತೆಗಳು
All types|ಎಲ್ಲ ಪ್ರಕಾರಗಳು
All ages|ಎಲ್ಲ ಅವಧಿಗಳು
All risk levels|ಎಲ್ಲ ಅಪಾಯ ಮಟ್ಟಗಳು
Critical|ಅತಿ ಹೆಚ್ಚು
High|ಹೆಚ್ಚು
Medium|ಮಧ್ಯಮ
Low|ಕಡಿಮೆ
Reset filters|ಆಯ್ಕೆ ತೆರವುಗೊಳಿಸಿ
No matching orders|ಹೊಂದುವ ಆದೇಶಗಳಿಲ್ಲ
Review a court order|ಆದೇಶ ಪರಿಶೀಲಿಸಿ
View public judgments|ಸಾರ್ವಜನಿಕ ತೀರ್ಪುಗಳನ್ನು ನೋಡಿ
Push to e-Office (Preview)|ಇ-ಕಚೇರಿಗೆ ಕಳುಹಿಸಿ (ಪೂರ್ವವೀಕ್ಷಣೆ)
e-Office payload preview|ಇ-ಕಚೇರಿ ದತ್ತಾಂಶದ ಪೂರ್ವವೀಕ್ಷಣೆ
Proposed NIC field mapping. Downloading does not file a document.|ಪ್ರಸ್ತಾವಿತ NIC ಕ್ಷೇತ್ರ ವಿನ್ಯಾಸ. ಡೌನ್‌ಲೋಡ್ ಮಾಡಿದರೆ ದಾಖಲೆ ಸಲ್ಲಿಕೆಯಾಗುವುದಿಲ್ಲ.
Download JSON|JSON ಪಡೆಯಿರಿ
View staging JSON Schema|ಪರೀಕ್ಷಾ JSON ಸ್ಕೀಮಾ ನೋಡಿ
Upload a High Court order in English or Kannada to extract operative directions, property references, and compliance deadlines for Legal Cell verification.|ಕಾನೂನು ಕೋಶದ ಪರಿಶೀಲನೆಗಾಗಿ ನಿರ್ದೇಶನಗಳು, ಆಸ್ತಿ ಉಲ್ಲೇಖಗಳು ಮತ್ತು ಪಾಲನೆಯ ಗಡುವುಗಳನ್ನು ಗುರುತಿಸಲು ಇಂಗ್ಲಿಷ್ ಅಥವಾ ಕನ್ನಡದ ಉಚ್ಚ ನ್ಯಾಯಾಲಯ ಆದೇಶವನ್ನು ಅಪ್‌ಲೋಡ್ ಮಾಡಿ.
Tracked BDA directions|ನಿಗಾದಲ್ಲಿರುವ ಬಿಡಿಎ ನಿರ್ದೇಶನಗಳು
Overdue · Contempt risk|ಗಡುವು ಮೀರಿದೆ · ನಿಂದನೆಯ ಅಪಾಯ
Immediate Legal Cell review|ಕಾನೂನು ಕೋಶದ ತಕ್ಷಣದ ಪರಿಶೀಲನೆ
Active escalation alerts|ಸಕ್ರಿಯ ಉನ್ನತ ಮಟ್ಟದ ಎಚ್ಚರಿಕೆಗಳು
Officer & Legal Cell notices|ಅಧಿಕಾರಿ ಮತ್ತು ಕಾನೂನು ಕೋಶದ ಸೂಚನೆಗಳು
2025 HC archive indexed|2025ರ ಉಚ್ಚ ನ್ಯಾಯಾಲಯ ಸಂಗ್ರಹ
Disposed BDA judgments|ಇತ್ಯರ್ಥಗೊಂಡ ಬಿಡಿಎ ತೀರ್ಪುಗಳು
Try sample order|ಮಾದರಿ ಆದೇಶ ಪ್ರಯತ್ನಿಸಿ
Try scanned Kannada sample|ಸ್ಕ್ಯಾನ್ ಮಾಡಿದ ಕನ್ನಡ ಮಾದರಿ ಪ್ರಯತ್ನಿಸಿ
Estate Management|ಎಸ್ಟೇಟ್ ನಿರ್ವಹಣೆ
Export CSV|CSV ಪಡೆಯಿರಿ
Open|ತೆರೆದಿದೆ
In progress|ಪ್ರಗತಿಯಲ್ಲಿದೆ
Completed|ಪೂರ್ಣಗೊಂಡಿದೆ
Superseded|ಬದಲಾಯಿಸಲಾಗಿದೆ
Assignment|ನಿಯೋಜನೆ
Deadline basis|ಗಡುವಿನ ಆಧಾರ
Case filing date|ಪ್ರಕರಣ ದಾಖಲಾತಿ ದಿನಾಂಕ
Unconfirmed|ದೃಢಪಟ್ಟಿಲ್ಲ
Reviewed by|ಪರಿಶೀಲಿಸಿದವರು
Calendar calculation|ಕ್ಯಾಲೆಂಡರ್ ಲೆಕ್ಕಾಚಾರ
Decision pending|ನಿರ್ಧಾರ ಬಾಕಿ
Legal review or limitation date|ಕಾನೂನು ಪರಿಶೀಲನೆ ಅಥವಾ ಪರಿಮಿತಿ ದಿನಾಂಕ
Legal review reference|ಕಾನೂನು ಪರಿಶೀಲನೆಯ ಉಲ್ಲೇಖ
Enter the officer or reviewer name recording this action.|ಈ ಕ್ರಮವನ್ನು ದಾಖಲಿಸುತ್ತಿರುವ ಅಧಿಕಾರಿ ಅಥವಾ ಪರಿಶೀಲಕರ ಹೆಸರು ನಮೂದಿಸಿ.
Actions are recorded under your signed-in account.|ಕ್ರಮಗಳನ್ನು ನಿಮ್ಮ ಖಾತೆಯ ಹೆಸರಿನಲ್ಲಿ ದಾಖಲಿಸಲಾಗುತ್ತದೆ.
Action note|ಕ್ರಮದ ಟಿಪ್ಪಣಿ
Supporting reference|ಪೂರಕ ಉಲ್ಲೇಖ
Save action|ಕ್ರಮ ಉಳಿಸಿ
Related cases|ಸಂಬಂಧಿತ ಪ್ರಕರಣಗಳು
Verify the related case number against an order, docket or Legal Cell reference before linking it.|ಸಂಪರ್ಕಿಸುವ ಮೊದಲು ಸಂಬಂಧಿತ ಪ್ರಕರಣ ಸಂಖ್ಯೆಯನ್ನು ಆದೇಶ, ಡಾಕೆಟ್ ಅಥವಾ ಕಾನೂನು ಕೋಶದ ಉಲ್ಲೇಖದೊಂದಿಗೆ ಪರಿಶೀಲಿಸಿ.
Contempt petition|ನ್ಯಾಯಾಂಗ ನಿಂದನೆ ಅರ್ಜಿ
Related pending case|ಸಂಬಂಧಿತ ಬಾಕಿ ಪ್ರಕರಣ
Choose the verified relationship|ಪರಿಶೀಲಿತ ಸಂಬಂಧ ಆಯ್ಕೆಮಾಡಿ
Verify a link|ಸಂಪರ್ಕ ಪರಿಶೀಲಿಸಿ
Related case number|ಸಂಬಂಧಿತ ಪ್ರಕರಣ ಸಂಖ್ಯೆ
Relationship|ಸಂಬಂಧ
Verified by|ಪರಿಶೀಲಿಸಿದವರು
Verify case link|ಪ್ರಕರಣ ಸಂಪರ್ಕ ದೃಢೀಕರಿಸಿ
Withdraw a link|ಸಂಪರ್ಕ ಹಿಂಪಡೆಯಿರಿ
Current case link|ಪ್ರಸ್ತುತ ಪ್ರಕರಣ ಸಂಪರ್ಕ
Reason for withdrawal|ಹಿಂಪಡೆಯಲು ಕಾರಣ
Withdrawn by|ಹಿಂಪಡೆದವರು
Withdraw case link|ಪ್ರಕರಣ ಸಂಪರ್ಕ ಹಿಂಪಡೆಯಿರಿ
No related cases have been verified.|ಯಾವುದೇ ಸಂಬಂಧಿತ ಪ್ರಕರಣ ಪರಿಶೀಲನೆಯಾಗಿಲ್ಲ.
Action history|ಕ್ರಮಗಳ ಇತಿಹಾಸ
Legal review recorded|ಕಾನೂನು ಪರಿಶೀಲನೆ ದಾಖಲಾಗಿದೆ
Progress recorded|ಪ್ರಗತಿ ದಾಖಲಾಗಿದೆ
Registered|ನೋಂದಾಯಿಸಲಾಗಿದೆ
Reassigned|ಮರುನಿಯೋಜಿಸಲಾಗಿದೆ
Deadline updated|ಗಡುವು ನವೀಕರಿಸಲಾಗಿದೆ
Marked completed|ಪೂರ್ಣಗೊಂಡಿದೆ ಎಂದು ಗುರುತಿಸಲಾಗಿದೆ
Deadline notices|ಗಡುವಿನ ಸೂಚನೆಗಳು
Reviewer queue|ಪರಿಶೀಲಕರ ಸರದಿ
Acknowledge|ಸ್ವೀಕೃತಿ ನೀಡಿ
Acknowledged|ಸ್ವೀಕೃತಿ ನೀಡಲಾಗಿದೆ
Legal review|ಕಾನೂನು ಪರಿಶೀಲನೆ
Overdue escalation|ಗಡುವು ಮೀರಿದ ಉನ್ನತ ಸೂಚನೆ
Contempt risk across open directions|ಬಾಕಿ ನಿರ್ದೇಶನಗಳಲ್ಲಿ ನ್ಯಾಯಾಂಗ ನಿಂದನೆಯ ಅಪಾಯ
By wing|ವಿಭಾಗವಾರು
By contempt risk|ನಿಂದನೆಯ ಅಪಾಯವಾರು
By direction type|ನಿರ್ದೇಶನದ ಪ್ರಕಾರವಾರು
By case age|ಪ್ರಕರಣದ ಅವಧಿವಾರು
Total|ಒಟ್ಟು
High risk|ಹೆಚ್ಚಿನ ಅಪಾಯ
Needs date|ದಿನಾಂಕ ಬೇಕು
Contempt link|ನಿಂದನೆ ಸಂಪರ್ಕ
Risk level|ಅಪಾಯದ ಮಟ್ಟ
Linked contempt petition|ಸಂಪರ್ಕಿತ ನಿಂದನೆ ಅರ್ಜಿ
Active verified link to a contempt petition|ನ್ಯಾಯಾಂಗ ನಿಂದನೆ ಅರ್ಜಿಯೊಂದಿಗೆ ಸಕ್ರಿಯ ಪರಿಶೀಲಿತ ಸಂಪರ್ಕ
Legal Cell decision (comply / extension / appeal) is pending|ಕಾನೂನು ಕೋಶದ ನಿರ್ಧಾರ (ಪಾಲನೆ / ಕಾಲಾವಕಾಶ / ಮೇಲ್ಮನವಿ) ಬಾಕಿ ಇದೆ
Verified due date is within 7 days|ಪರಿಶೀಲಿತ ಗಡುವು 7 ದಿನಗಳೊಳಗಿದೆ
Writ petition|ರಿಟ್ ಅರ್ಜಿ
e-Office architecture|ಇ-ಕಚೇರಿ ವಿನ್ಯಾಸ
Legal decision pending · review date not set|ಕಾನೂನು ನಿರ್ಧಾರ ಬಾಕಿ · ಪರಿಶೀಲನಾ ದಿನಾಂಕ ನಿಗದಿಯಾಗಿಲ್ಲ
Open deadline alerts|ಬಾಕಿ ಗಡುವಿನ ಎಚ್ಚರಿಕೆಗಳು
Awaiting acknowledgment|ಸ್ವೀಕೃತಿಗೆ ಕಾಯುತ್ತಿದೆ
Authenticator-app sign-in|ದೃಢೀಕರಣ ಆ್ಯಪ್ ಮೂಲಕ ಪ್ರವೇಶ
6-digit codes that can't be reused, with sessions that expire after 4 hours|ಮರುಬಳಕೆ ಮಾಡಲಾಗದ 6 ಅಂಕಿಯ ಕೋಡ್‌ಗಳು; ಅವಧಿ 4 ಗಂಟೆಗಳ ನಂತರ ಮುಕ್ತಾಯಗೊಳ್ಳುತ್ತದೆ
Role-based access|ಪಾತ್ರ ಆಧಾರಿತ ಪ್ರವೇಶ
Separate views for the Legal Cell, wing officers, panel advocates and the Commissioner|ಕಾನೂನು ಕೋಶ, ವಿಭಾಗದ ಅಧಿಕಾರಿಗಳು, ಪ್ಯಾನೆಲ್ ವಕೀಲರು ಮತ್ತು ಆಯುಕ್ತರಿಗೆ ಪ್ರತ್ಯೇಕ ನೋಟಗಳು
Tamper-evident history|ಬದಲಾವಣೆ ಪತ್ತೆಹಚ್ಚಬಹುದಾದ ಇತಿಹಾಸ
Every action is logged with the account and time; review records are hash-chained to the source order|ಪ್ರತಿ ಕ್ರಮವನ್ನು ಖಾತೆ ಮತ್ತು ಸಮಯದೊಂದಿಗೆ ದಾಖಲಿಸಲಾಗುತ್ತದೆ; ಪರಿಶೀಲನಾ ದಾಖಲೆಗಳು ಮೂಲ ಆದೇಶಕ್ಕೆ ಹ್ಯಾಶ್ ಸರಪಳಿಯಿಂದ ಜೋಡಿಸಲ್ಪಟ್ಟಿವೆ
Pilot system · Authorized BDA personnel only|ಪ್ರಾಯೋಗಿಕ ವ್ಯವಸ್ಥೆ · ಅಧಿಕೃತ ಬಿಡಿಎ ಸಿಬ್ಬಂದಿಗೆ ಮಾತ್ರ
Awaiting Legal Cell review|ಕಾನೂನು ಕೋಶದ ಪರಿಶೀಲನೆಗೆ ಕಾಯುತ್ತಿದೆ
Pending human verification|ಮಾನವ ಪರಿಶೀಲನೆ ಬಾಕಿ
Search cases, directions, layouts or officers|ಪ್ರಕರಣ, ನಿರ್ದೇಶನ, ಬಡಾವಣೆ ಅಥವಾ ಅಧಿಕಾರಿ ಹುಡುಕಿ
Memo number, revised order or completion record|ಜ್ಞಾಪನ ಸಂಖ್ಯೆ, ಪರಿಷ್ಕೃತ ಆದೇಶ ಅಥವಾ ಪೂರ್ಣಗೊಂಡ ದಾಖಲೆ
Due within 7 days|7 ದಿನಗಳಲ್ಲಿ ಗಡುವು
Scheduled|ನಿಗದಿತ
Unclassified|ವರ್ಗೀಕರಿಸಿಲ್ಲ
Representation or application|ಮನವಿ ಅಥವಾ ಅರ್ಜಿ
Action-taken or status report|ಕ್ರಮ ಕೈಗೊಂಡ ವರದಿ ಅಥವಾ ಸ್ಥಿತಿ ವರದಿ
Produce or file documents|ದಾಖಲೆಗಳನ್ನು ಹಾಜರುಪಡಿಸಿ ಅಥವಾ ಸಲ್ಲಿಸಿ
Land or property action|ಭೂಮಿ ಅಥವಾ ಆಸ್ತಿ ಸಂಬಂಧಿತ ಕ್ರಮ
Payment or financial action|ಪಾವತಿ ಅಥವಾ ಹಣಕಾಸು ಕ್ರಮ
0–30 days|0–30 ದಿನಗಳು
31–90 days|31–90 ದಿನಗಳು
91+ days|91+ ದಿನಗಳು
Filing date unconfirmed|ದಾಖಲಾತಿ ದಿನಾಂಕ ದೃಢಪಟ್ಟಿಲ್ಲ
No public judgments loaded yet. Run python public_orders.py to build the local archive.|ಸಾರ್ವಜನಿಕ ತೀರ್ಪುಗಳು ಇನ್ನೂ ಲೋಡ್ ಆಗಿಲ್ಲ. ಸ್ಥಳೀಯ ಸಂಗ್ರಹ ರಚಿಸಲು python public_orders.py ಚಲಾಯಿಸಿ.
No directions registered yet. Review an order and register a verified direction to see it here.|ಯಾವುದೇ ನಿರ್ದೇಶನ ಇನ್ನೂ ನೋಂದಣಿಯಾಗಿಲ್ಲ. ಇಲ್ಲಿ ನೋಡಲು ಆದೇಶ ಪರಿಶೀಲಿಸಿ, ಪರಿಶೀಲಿತ ನಿರ್ದೇಶನವನ್ನು ನೋಂದಾಯಿಸಿ.
Unable to load the sample order.|ಮಾದರಿ ಆದೇಶವನ್ನು ಲೋಡ್ ಮಾಡಲಾಗಲಿಲ್ಲ.
`.trim().split('\n');
  for (const item of entries) kannadaLabels.set(...item.split('|'));

  const group = document.createElement('div');
  group.className = 'locale-switch';
  group.setAttribute('role','group');
  group.setAttribute('aria-label','Language / ಭಾಷೆ');
  (document.querySelector('.utilities') || document.querySelector('main')).prepend(group);
  let language = 'en';
  try { if (localStorage.getItem('bda-language') === 'kn') language = 'kn'; } catch {}
  const originals = new WeakMap();
  function translate(value) {
    if (kannadaLabels.has(value)) return kannadaLabels.get(value);
    if (value.includes(' · ') && /^(Party mentioned: |Verify the responsible party|Wing cue: |Type cue: |Suggested routing: )/.test(value)) {
      return value.split(' · ').map(part => translate(part) || part).join(' · ');
    }
    const rules = [
      [/^Page (\d+) · cited$/, 'ಪುಟ $1 · ಉಲ್ಲೇಖಿತ'],
      [/^Page (\d+)$/, 'ಪುಟ $1'],
      [/^Reference: (.+)$/, 'ಉಲ್ಲೇಖ: $1'],
      [/^Verified by (.+)$/, 'ಪರಿಶೀಲಿಸಿದವರು: $1'],
      [/^Withdrawn by (.+)$/, 'ಹಿಂಪಡೆದವರು: $1'],
      [/^(\d+) days? remaining$/, '$1 ದಿನ ಬಾಕಿ'],
      [/^(\d+) days? overdue$/, '$1 ದಿನ ಗಡುವು ಮೀರಿದೆ'],
      [/^Verified due date passed \((\d+)d overdue\)$/, 'ಪರಿಶೀಲಿತ ಗಡುವು ಮೀರಿದೆ ($1 ದಿನ)'],
      [/^(Critical|High|Medium|Low) \((\d+)\)$/, (_, level, score) => (kannadaLabels.get(level) || level) + ' (' + score + ')'],
      [/^Due (\d{4}-\d{2}-\d{2})$/, 'ಗಡುವು $1'],
      [/^Created (.+)$/, 'ರಚನೆ $1'],
      [/^(\S+) \+ (\d+) calendar (day|week|month)s? = (\S+)$/, (_, start, n, unit, end) => `${start} + ${n} ${{day: 'ದಿನ', week: 'ವಾರ', month: 'ತಿಂಗಳು'}[unit]} = ${end}`],
      [/^Legal decision pending · review by (\S+)$/, 'ಕಾನೂನು ನಿರ್ಧಾರ ಬಾಕಿ · $1 ರೊಳಗೆ ಪರಿಶೀಲನೆ'],
      [/^(\d+) active BDA wings?$/, (_, n) => n + (n === '1' ? ' ಸಕ್ರಿಯ ಬಿಡಿಎ ವಿಭಾಗ' : ' ಸಕ್ರಿಯ ಬಿಡಿಎ ವಿಭಾಗಗಳು')],
      [/^BDA compliance register · Updated (\S+) at (.+) IST$/, 'ಬಿಡಿಎ ಅನುಪಾಲನಾ ರಿಜಿಸ್ಟರ್ · ನವೀಕರಣ $1, $2 IST'],
      [/^Candidate (D\d+)$/, 'ನಿರ್ದೇಶನ $1'],
      [/^(\d+) pages? · (\d+) candidates · (\d+) reviewed$/, '$1 ಪುಟ · $2 ನಿರ್ದೇಶನಗಳು · $3 ಪರಿಶೀಲಿಸಲಾಗಿದೆ'],
      [/^Party mentioned: (.+)$/, 'ಉಲ್ಲೇಖಿತ ಪಕ್ಷ: $1'],
      [/^Proposed action for review: (.+)$/, (_, action) => 'ಸೂಚಿತ ಕ್ರಮ: '+(kannadaLabels.get(action)||action)],
      [/^Suggested routing: (.+)$/, (_, wing) => 'ಸೂಚಿತ ವಿಭಾಗ: '+(kannadaLabels.get(wing)||wing)],
      [/^(D\d+) · (.+)$/, (_, id, label) => id+' · '+(kannadaLabels.get(label)||label)],
      [/^Wing cue: (.+)$/, (_,v) => 'ವಿಭಾಗದ ಸೂಚನೆ: '+(kannadaLabels.get(v)||v)],
      [/^Type cue: (.+)$/, (_,v) => 'ಪ್ರಕಾರದ ಸೂಚನೆ: '+(kannadaLabels.get(v)||v)],
      [/^(\S+) · (\d+) legal review due$/, '$1 · $2 ಕಾನೂನು ಪರಿಶೀಲನೆ ಬಾಕಿ'],
      [/^(\S+) · (\d+) compliance due$/, '$1 · $2 ಪಾಲನೆ ಬಾಕಿ'],
      [/^(\d+) of (\d+) cases$/, 'ಒಟ್ಟು $2 ಪ್ರಕರಣಗಳಲ್ಲಿ $1'],
      [/^Disposed (.+)$/, 'ಇತ್ಯರ್ಥ $1'],
      [/^Review extracted wording \((\d+)\)$/, 'ಹೊರತೆಗೆದ ಪಠ್ಯ ಪರಿಶೀಲಿಸಿ ($1)'],
      [/^Projected (.+) · check action taken$/, 'ಅಂದಾಜು ಗಡುವು $1 · ಕ್ರಮ ಪರಿಶೀಲಿಸಿ'],
      [/^OCR transcripts · (\d+) of (\d+) pages$/, 'OCR ಪಠ್ಯ · $2 ಪುಟಗಳಲ್ಲಿ $1'],
      [/^Page (\d+) · confidence (\d+)\/100$/, 'ಪುಟ $1 · ವಿಶ್ವಾಸ ಮಟ್ಟ $2/100'],
      [/^Karnataka High Court · Bengaluru · (\S+) to (\S+) · Official downloads .+$/, 'ಕರ್ನಾಟಕ ಉಚ್ಚ ನ್ಯಾಯಾಲಯ · ಬೆಂಗಳೂರು · $1 ರಿಂದ $2 ವರೆಗೆ · ಅಧಿಕೃತ ಪ್ರತಿಗಳು ಮತ್ತು ಸಾರ್ವಜನಿಕ ಸಂಗ್ರಹ. ಅಂದಾಜು ದಿನಾಂಕಗಳು. ಸ್ವೀಕೃತಿ ಮತ್ತು ಪಾಲನೆಯನ್ನು ಕಾನೂನು ಕೋಶ ಪರಿಶೀಲಿಸಬೇಕು.']
    ];
    for (const [pattern,replacement] of rules) if (pattern.test(value)) return value.replace(pattern,replacement);
    // "Label: before → after" history lines
    const change = /^([^:]{2,40}): (.+) → (.+)$/.exec(value);
    if (change && kannadaLabels.has(change[1])) {
      return `${kannadaLabels.get(change[1])}: ${translate(change[2]) || change[2]} → ${translate(change[3]) || change[3]}`;
    }
    // "A · B · C": translate the parts we know, keep names, dates and references as they are
    if (value.includes(' · ')) {
      const parts = value.split(' · ');
      const translated = parts.map(part => translate(part) || part);
      if (translated.some((part, index) => part !== parts[index])) return translated.join(' · ');
    }
  }
  function paint(node, initial) {
    const el = node.parentElement;
    if (!el || el.closest('#officer-list,[data-officer-list],.locale-switch,script,style,textarea,pre,code,[data-wording],#sources,#direction,#previous-list,[translate=no]')) return;
    const raw = node.nodeValue;
    let pair = originals.get(node);
    if (!pair || !pair.includes(raw)) {
      const value = raw.trim();
      const target = translate(value);
      if (!target) return;
      if (el.tagName === 'OPTION' && !el.hasAttribute('value')) el.value = el.value;
      pair = [raw,raw.replace(value, target)];
      originals.set(node,pair);
    }
    const next = pair[Number(language === 'kn')];
    if (raw !== next) node.nodeValue = next;
  }
  function walk(root, initial = false) {
    if (root.nodeType === Node.TEXT_NODE) return paint(root, initial);
    const walker = document.createTreeWalker(root,NodeFilter.SHOW_TEXT);
    while(walker.nextNode()) paint(walker.currentNode,initial);
  }
  const attrs = [];
  for (const el of document.querySelectorAll('[placeholder],[aria-label]')) {
    for (const attr of ['placeholder','aria-label']) {
      const original = el.getAttribute(attr);
      if (kannadaLabels.has(original)) attrs.push([el,attr,original,kannadaLabels.get(original)]);
    }
  }
  function apply(initial=false) {
    document.documentElement.lang = language;
    for (const btn of group.children) btn.setAttribute('aria-pressed',String(btn.lang === language));
    for (const [el,key,en,kn] of attrs) el.setAttribute(key, language==='kn'?kn:en);
    walk(document.body, initial);
    document.title = document.querySelector('h1')?.textContent.trim() + ' | KAVACH';
    const brief = document.querySelector('#brief-language');
    if (brief) brief.value = language;
    window.dispatchEvent(new Event('bda-language'));
  }
  for (const [id,name] of [['en','English'],['kn','ಕನ್ನಡ']]) {
    const btn = document.createElement('button');
    btn.type='button'; btn.lang=id; btn.textContent=name;
    btn.onclick=()=>{
      language=id;
      try { localStorage.setItem('bda-language',id); } catch {}
      apply();
    };
    group.append(btn);
  }
  apply(true);
  new MutationObserver(records => {
    for (const record of records) {
      if (record.type === 'characterData') paint(record.target,false);
      else for (const node of record.addedNodes) walk(node);
    }
  }).observe(document.body,{childList:true,subtree:true,characterData:true});
})();
