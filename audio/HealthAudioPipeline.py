import os, json, logging, argparse
from pathlib import Path
from datetime import datetime
from collections import Counter
from dotenv import load_dotenv

from .transcribe_pipeline import AWSTranscribePipeline
from .sentiment_analyzer import ComprehendSentimentAnalyzer

load_dotenv()
logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(levelname)s - %(message)s")
logger = logging.getLogger(__name__)

class HealthAudioPipeline:
    def __init__(self, region="us-east-1", results_dir="pipeline_results"):
        self.transcriber = AWSTranscribePipeline(region)
        self.analyzer = ComprehendSentimentAnalyzer(region)
        self.results_dir = Path(results_dir); self.results_dir.mkdir(exist_ok=True)

    def process_audio(self, audio_path: str):
        try:
            logger.info(f"Processando áudio: {audio_path}")
            transcript = self.transcriber.transcribe_file(audio_path)
            analysis = self.analyzer.analyze_health_indicators(transcript)
            return {"file": Path(audio_path).name, "transcript": transcript, "analysis": analysis, "status": "success"}
        except Exception as e:
            logger.error(f"Erro em process_audio: {e}")
            return {"file": Path(audio_path).name, "status": "error", "error": str(e)}

    def process_batch(self, audio_dir: str, max_files=30):
        audio_files = sorted([f for f in Path(audio_dir).glob("*") if f.suffix.lower() in {".mp3",".wav",".flac",".ogg",".m4a"}])
        logger.info(f"Processando {min(len(audio_files), max_files)} de {len(audio_files)} arquivos encontrados em {audio_dir}")
        results = [self.process_audio(str(f)) for f in audio_files[:max_files]]
        return {"total": len(audio_files), "processed": len(results), "results": results}

    def save(self, results, prefix="pipeline_results"):
        filename = f"{prefix}_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
        path = self.results_dir / filename
        with open(path, "w", encoding="utf-8") as f: json.dump(results, f, indent=2, ensure_ascii=False)
        logger.info(f"Resultados salvos em {path}")
        return str(path)

    def report(self, batch_results):
        risks = Counter(r.get("analysis", {}).get("risk_level", "N/A") for r in batch_results["results"] if r["status"]=="success")
        sentiments = Counter(r.get("analysis", {}).get("sentiment", {}).get("sentiment", "N/A") for r in batch_results["results"] if r["status"]=="success")
        categories = Counter(r.get("category", "desconhecida") for r in batch_results["results"])
        return {"risks": risks, "sentiments": sentiments, "categories": categories}

def main():
    parser = argparse.ArgumentParser(description="Pipeline de análise de saúde da mulher")
    parser.add_argument("--mode", default="batch", help="'single' ou 'batch'")
    parser.add_argument("--audio-file", help="Arquivo de áudio (modo single)")
    parser.add_argument("--audio-dir", default="sample_data/SaudeMulherAudio", help="Diretório de áudios (modo batch)")
    parser.add_argument("--region", default="us-east-1")
    parser.add_argument("--max-files", type=int, default=30)
    args = parser.parse_args()

    pipeline = HealthAudioPipeline(region=args.region)

    if args.mode == "single":
        if not args.audio_file:
            logger.error("--audio-file é obrigatório no modo single")
            return
        result = pipeline.process_audio(args.audio_file)
        pipeline.save(result)
    else:
        batch = pipeline.process_batch(args.audio_dir, args.max_files)
        pipeline.save(batch)
        print("Relatório final:")
        print(pipeline.report(batch))

if __name__ == "__main__":
    main()
