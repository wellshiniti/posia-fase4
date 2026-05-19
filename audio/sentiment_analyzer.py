import os, json, boto3, logging
from pathlib import Path
from datetime import datetime
from typing import Dict, List, Optional
from collections import Counter

logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(levelname)s - %(message)s")
logger = logging.getLogger(__name__)

class ComprehendSentimentAnalyzer:
    """Análise de sentimento usando AWS Comprehend"""

    def __init__(self, region="us-east-1", language_code="pt"):
        self.comprehend = boto3.client("comprehend", region_name=region)
        self.language_code = language_code
        self.results_dir = Path("sentiment_analysis"); self.results_dir.mkdir(exist_ok=True)

    def analyze_sentiment(self, text: str) -> Dict:
        resp = self.comprehend.detect_sentiment(Text=text, LanguageCode=self.language_code)
        return {
            "sentiment": resp["Sentiment"],
            "scores": {k.lower(): v for k,v in resp["SentimentScore"].items()},
            "timestamp": datetime.now().isoformat()
        }

    def extract_key_phrases(self, text: str) -> List[Dict]:
        resp = self.comprehend.detect_key_phrases(Text=text, LanguageCode=self.language_code)
        return [{"text": p["Text"], "score": p["Score"]} for p in resp["KeyPhrases"]]

    def detect_entities(self, text: str) -> List[Dict]:
        resp = self.comprehend.detect_entities(Text=text, LanguageCode=self.language_code)
        return [{"text": e["Text"], "type": e["Type"], "score": e["Score"]} for e in resp["Entities"]]

    def analyze_health_indicators(self, text: str) -> Dict:
        keywords = {
            "depression": ["depressão","deprimida","triste","sem esperança","desesperada"],
            "anxiety": ["ansiedade","ansiosa","nervosa","medo","preocupação"],
            "violence": ["violência","agressão","abuso","medo do parceiro"],
            "pain": ["dor","dolorida","incômodo","ardência","mal-estar"],
            "stress": ["estresse","cansada","exausta","sobrecarregada"],
            "postpartum": ["pós-parto","bebê","amamentação","recuperação"],
            "menopause": ["menopausa","fogacho","queda de cabelo","ressecamento"]
        }
        text_lower = text.lower()
        indicators = {c: sum(text_lower.count(k) for k in kws) for c,kws in keywords.items()}
        sentiment = self.analyze_sentiment(text)
        return {
            "text_length": len(text.split()),
            "sentiment": sentiment,
            "indicators": indicators,
            "key_phrases": self.extract_key_phrases(text)[:10],
            "risk_level": self._calculate_risk_level(sentiment, indicators)
        }

    def _calculate_risk_level(self, sentiment: Dict, indicators: Dict) -> str:
        score = 0
        if sentiment["sentiment"]=="NEGATIVE": score+=3
        if sentiment["sentiment"]=="MIXED": score+=1
        neg = sentiment["scores"].get("negative",0)
        score += 2 if neg>0.7 else 1 if neg>0.5 else 0
        score += sum(2 for i in ["violence","depression"] if indicators.get(i,0)>0)
        score += sum(1 for k,v in indicators.items() if k not in ["violence","depression"] and v>0)
        return "CRITICAL" if score>=8 else "HIGH" if score>=5 else "MEDIUM" if score>=2 else "LOW"

    def analyze_batch(self, transcripts: Dict[str,str]) -> Dict:
        return {fp: self.analyze_health_indicators(t) if t else {"error":"Transcript vazio"} for fp,t in transcripts.items()}

    def save_analysis(self, analysis: Dict, output_file: Optional[str]=None) -> str:
        output_file = Path(output_file) if output_file else self.results_dir/f"analysis_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
        with open(output_file,"w",encoding="utf-8") as f: json.dump(analysis,f,indent=2,ensure_ascii=False)
        return str(output_file)

    def generate_report(self, analyses: Dict[str,Dict]) -> str:
        risks = Counter(a.get("risk_level","N/A") for a in analyses.values() if "error" not in a)
        sentiments = Counter(a["sentiment"].get("sentiment","N/A") for a in analyses.values() if "error" not in a)
        lines = [f"RELATÓRIO - {datetime.now().strftime('%d/%m/%Y %H:%M:%S')}"]
        lines.append("\nDistribuição de Risco:"); lines += [f"  {k}: {v}" for k,v in risks.items()]
        lines.append("\nDistribuição de Sentimentos:"); lines += [f"  {k}: {v}" for k,v in sentiments.items()]
        return "\n".join(lines)
