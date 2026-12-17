(() => {
  const kannadaLabels = new Map(Object.entries({
    'Court order review': 'ನ್ಯಾಯಾಲಯದ ಆದೇಶ ಪರಿಶೀಲನೆ',
    'Calendar': 'ಕ್ಯಾಲೆಂಡರ್',
    'Choose PDFs': 'ಪಿಡಿಎಫ್ ಆಯ್ಕೆಮಾಡಿ',
    'Calendar': 'ಕ್ಯಾಲೆಂಡರ್',
    'Court compliance': 'ನ್ಯಾಯಾಲಯದ ಆದೇಶ ಪಾಲನೆ',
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

  let language = localStorage.getItem('bda-language');
  const languageToggle = document.createElement('button');
  languageToggle.type = 'button';
  document.querySelector('.utilities').prepend(languageToggle);

  const labels = [];
  const walker = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
  while (walker.nextNode()) {
    const node = walker.currentNode;
    const original = node.nodeValue;
    const source = original.trim();
    if (kannadaLabels.has(source)) {
      labels.push([node, original, original.replace(source, kannadaLabels.get(source))]);
    }
  }

  function applyLanguage() {
    const useKannada = language === 'kn';
    document.documentElement.lang = useKannada ? 'kn' : 'en';
    languageToggle.textContent = useKannada ? 'English' : 'ಕನ್ನಡ';
    languageToggle.lang = useKannada ? 'en' : 'kn';
    for (const [node, original, translated] of labels) {
      node.nodeValue = useKannada ? translated : original;
    }
  }

  applyLanguage();
  languageToggle.addEventListener('click', () => {
    language = language === 'kn' ? 'en' : 'kn';
    localStorage.setItem('bda-language', language);
    applyLanguage();
  });
})();
