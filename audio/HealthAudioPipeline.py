import os, json, logging, argparse
from pathlib import Path
from datetime import datetime
from collections import Counter
from dotenv import load_dotenv

from .transcribe_pipeline import AWSTranscribePipeline
from .sentiment_analyzer import ComprehendSentimentAnalyzer
# from comprehend_trainer import ComprehendCustomTrainer

load_dotenv()
logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(levelname)s - %(message)s")
logger = logging.getLogger(__name__)

class HealthAudioPipeline:
    def __init__(self, region="us-east-1", results_dir="pipeline_results"):
        logger.info("Inicializando HealthAudioPipeline...")
        self.transcriber = AWSTranscribePipeline(region)
        self.analyzer = ComprehendSentimentAnalyzer(region)
        # self.trainer = ComprehendCustomTrainer(region)
        self.results_dir = Path(results_dir); self.results_dir.mkdir(exist_ok=True)
        logger.info(f"Pipeline inicializado com região={region}, results_dir={self.results_dir}")

    def process_audio(self, audio_path: str):
        logger.info(f"Iniciando processamento de arquivo único: {audio_path}")
        try:
            transcript = self.transcriber.transcribe_file(audio_path)
            logger.info(f"Transcrição concluída ({len(transcript)} caracteres)")
            analysis = self.analyzer.analyze_health_indicators(transcript)
            logger.info(f"Análise concluída: risco={analysis.get('risk_level')}, sentimento={analysis['sentiment']['sentiment']}")
            return {"file": Path(audio_path).name, "transcript": transcript, "analysis": analysis, "status": "success"}
        except Exception as e:
            logger.error(f"Erro em process_audio: {e}")
            return {"file": Path(audio_path).name, "status": "error", "error": str(e)}

    def process_batch(self, audio_dir: str, max_files=30):
        logger.info(f"Iniciando processamento em lote no diretório: {audio_dir}")
        audio_files = sorted([f for f in Path(audio_dir).glob("*") if f.suffix.lower() in {".mp3",".wav",".flac",".ogg",".m4a"}])
        logger.info(f"{len(audio_files)} arquivos encontrados. Processando até {max_files} arquivos.")
        results = []
        for f in audio_files[:max_files]:
            logger.info(f"Processando arquivo: {f.name}")
            results.append(self.process_audio(str(f)))
        logger.info("Processamento em lote concluído")
        return {"total": len(audio_files), "processed": len(results), "results": results}

    def save(self, results, prefix="pipeline_results"):
        filename = f"{prefix}_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
        path = self.results_dir / filename
        with open(path, "w", encoding="utf-8") as f: json.dump(results, f, indent=2, ensure_ascii=False)
        logger.info(f"Resultados salvos em {path}")
        return str(path)

    def report(self, batch_results):
        logger.info("Gerando relatório resumido...")
        risks = Counter(r.get("analysis", {}).get("risk_level", "N/A") for r in batch_results["results"] if r["status"]=="success")
        sentiments = Counter(r.get("analysis", {}).get("sentiment", {}).get("sentiment", "N/A") for r in batch_results["results"] if r["status"]=="success")
        categories = Counter(r.get("category", "desconhecida") for r in batch_results["results"])
        logger.info(f"Distribuição de riscos: {risks}")
        logger.info(f"Distribuição de sentimentos: {sentiments}")
        logger.info(f"Distribuição de categorias: {categories}")
        return {"risks": risks, "sentiments": sentiments, "categories": categories}

def main():
    parser = argparse.ArgumentParser(description="Pipeline de análise de saúde da mulher")
    parser.add_argument("--mode", default="batch", help="'single' ou 'batch'")
    parser.add_argument("--audio-file", help="Arquivo de áudio (modo single)")
    parser.add_argument("--audio-dir", default="sample_data/SaudeMulherAudio", help="Diretório de áudios (modo batch)")
    parser.add_argument("--region", default="us-east-1")
    parser.add_argument("--max-files", type=int, default=30)
    args = parser.parse_args()

    logger.info(f"Modo selecionado: {args.mode}")
    pipeline = HealthAudioPipeline(region=args.region)

    if args.mode == "single":
        if not args.audio_file: return logger.error("--audio-file é obrigatório no modo single")
        result = pipeline.process_audio(args.audio_file)
        pipeline.save(result)
    else:
        batch = pipeline.process_batch(args.audio_dir, args.max_files)
        pipeline.save(batch)
        logger.info("Relatório final:")
        print(pipeline.report(batch))

if __name__ == "__main__":
    main()
