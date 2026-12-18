"""Fit a Kannada OCR correction ranker using curated terms and synthetic OCR errors."""
from kannada_model import MODEL, features, probability
import json

TERMS = """ಸರ್ಕಾರ ಕರ್ನಾಟಕ ಸರ್ಕಾರದ ಸರ್ಕಾರಿ ಅಭಿವೃದ್ಧಿ ಪ್ರಾಧಿಕಾರ ಪ್ರಾಧಿಕಾರದ
ಬೆಂಗಳೂರು ಮಂಗಳೂರು ಕಂದಾಯ ಜಿಲ್ಲಾಧಿಕಾರಿ ಜಿಲ್ಲಾಧಿಕಾರಿಗಳು ಜಿಲ್ಲಾಧಿಕಾರಿಗಳ ಕಾರ್ಯಾಲಯ
ಕಾರ್ಯದರ್ಶಿಗಳು ಕಾರ್ಯದರ್ಶಿ ಉಪವಿಭಾಗಾಧಿಕಾರಿಗಳು ಇಲಾಖೆ ಇಲಾಖೆಯ ಇಲಾಖೆಗೆ
ಸಂರಕ್ಷಣಾಧಿಕಾರಿ ಸಂರಕ್ಷಣಾಧಿಕಾರಿಗಳ ಅರಣ್ಯ ಭೂಮಾಪನ ಭೂದಾಖಲೆಗಳ
ವಿಶೇಷ ಪತ್ರಿಕೆ ಬಹುಮಹಡಿ ಕಟ್ಟಡ ತಾಲ್ಲೂಕು ಹೋಬಳಿ ಗ್ರಾಮ ಪಂಚಾಯಿತಿ
ಜಿಲ್ಲೆ ದಿನಾಂಕ ಸಂಖ್ಯೆ ಕಚೇರಿ ಕಛೇರಿ ಆದೇಶ ಅಧಿಸೂಚನೆ ಅರ್ಜಿ
ಸ್ವಾಧೀನ ಒತ್ತುವರಿ ಗಡಿ ನ್ಯಾಯಾಲಯ ನ್ಯಾಯಾಲಯದ ಯೋಜನೆ ಯೋಜನಾ ಸರ್ವೆ ನಿವೇಶನ
ಕೈಗಾರಿಕೆ ವರದಿ ಸರಕಾರ ನಗರಾಭಿವೃದ್ಧಿ ವಿಳಾಸ ವಿಸ್ತೀರ್ಣ ಪ್ರಾದೇಶಿಕ
ರಾಜಪತ್ರ ಪ್ರಮಾಣ ಪರವಾನಗಿ ಅಧಿಕಾರಿ ಅಧಿಕಾರಿಗಳು ಪರಿಶೀಲನೆ ಪ್ರಸ್ತಾವನೆ""".split()
PAIRS = [("ಬೆ೦ಗಳೂರು","ಬೆಂಗಳೂರು"),("ದಿನಾ೦ಕ","ದಿನಾಂಕ"),("ಕ೦ದಾಯ","ಕಂದಾಯ"),
         ("ಸ೦ಖ್ಯೆ","ಸಂಖ್ಯೆ"),("ಸ೦ಸ್ಥೆ","ಸಂಸ್ಥೆ"),("ಜೀವಿಪರಿಸಿತಿ","ಜೀವಿಪರಿಸ್ಥಿತಿ")]
# Force distinct valid inflections and similar words to compete as negatives.
NEGATIVES = [("ಸರ್ಕಾರ","ಸರ್ಕಾರದ"), ("ಆದೇಶ","ಪ್ರದೇಶ"), ("ಅರಣ್ಯ","ಅರಣ್ಯದ"),
             ("ಯೋಜನೆ","ಯೋಜನಾ"),("ಸರಕಾರ","ಸರ್ಕಾರ"),("ಕಾರ್ಯ","ಕಾರ್ಯಾಲಯ"),
             ("ರಸ್ತೆ","ಸರ್ವೆ"),("ಸಂಖ್ಯೆ","ಸಂಸ್ಥೆ"),("ಖಾತೆ","ಪತ್ರಿಕೆ")]


def fit():
    pairs = set(PAIRS)
    for term in TERMS:
        for a,b in [("ಂ","೦"),("ಕ","ಖ"),("ದ","ಧ"),("ತ","ಟ"),("ಳ","ಲ"),("ರ","ವ"),("ಿ","ೀ")]:
            if a in term[1:-1]:
                pairs.add((term.replace(a,b,1),term))
    examples = []
    for word,target in sorted(pairs):
        examples.append((features(word,target),1))
        near = sorted((features(word,t) for t in TERMS if t!=target),key=lambda x:-x[1])
        examples.extend((x,0) for x in near[:2])
    examples.extend((features(a,b),0) for a,b in NEGATIVES)
    weights = [0.0]*8
    for _ in range(1200):
        gradient = [0.0]*8
        for x,y in examples:
            error = y-probability(weights,x)
            for i,value in enumerate(x):
                gradient[i] += error*value
        weights = [w + .75*(g/len(examples)-.001*w) for w,g in zip(weights,gradient)]
    return dict(version=1, examples=len(examples), weights=[round(w,8) for w in weights],
                threshold=.7, terms=sorted(set(TERMS)))


if __name__ == "__main__":
    MODEL.write_text(json.dumps(fit(), ensure_ascii=False, indent=2)+"\n",encoding="utf8")
