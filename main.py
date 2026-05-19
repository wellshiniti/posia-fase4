# main_router.py
import argparse
import json
import logging
from pathlib import Path
from typing import Dict, Any, List
import smtplib 
from email.message import EmailMessage
import os
from audio.HealthAudioPipeline import HealthAudioPipeline

# Import do seu módulo de vídeo. Ajuste o nome do módulo se o arquivo tiver outro nome.
import video.DomesticViolence as dv

logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(levelname)s - %(message)s")
logger = logging.getLogger(__name__)

AUDIO_EXTS = {".mp3", ".wav", ".flac", ".ogg", ".m4a"}
VIDEO_EXTS = {".mp4", ".avi", ".mov", ".mkv", ".webm"}


class VideoHandler:
    def __init__(self, cfg: dv.Config):
        self.cfg = cfg

    def _model_file_exists(self) -> bool:
        return Path(self.cfg.best_model_path).is_file()

    def load_model_and_classes(self):
        """
        Se existir arquivo de modelo salvo, carrega model + classes.
        Caso contrário, treina com run_training(cfg) e retorna (model, class_names).
        """
        device = dv.get_device()
        if self._model_file_exists():
            logger.info(f"Modelo pré-treinado encontrado em {self.cfg.best_model_path}. Carregando...")
            # Recupera classes a partir dos dataloaders
            _, _, class_names = dv.get_dataloaders(self.cfg.data_root, batch_size=1, img_size=self.cfg.imgsz)
            model = dv.build_model(num_classes=len(class_names), freeze_backbone=True).to(device)
            state = dv.torch.load(self.cfg.best_model_path, map_location=device)
            model.load_state_dict(state)
            model.to(device)
            logger.info("Modelo carregado com sucesso.")
            return model, class_names

        logger.info("Nenhum modelo pré-treinado encontrado. Iniciando treino com run_training()...")
        model, class_names = dv.run_training(self.cfg)
        return model, class_names

    def infer(self, model, class_names: List[str], video_path: str):
        transforms_map = dv.get_transforms(self.cfg.imgsz)
        val_transform = transforms_map["val"]
        violence, detections = dv.infer_video(model, video_path, val_transform, class_names,
                                              interval=self.cfg.interval, threshold=self.cfg.threshold, max_frames=self.cfg.max_frames)
        return {"file": Path(video_path).name, "violence_detected": violence, "detections": detections, "status": "success"}


class MainProcessor:
    def __init__(self, region: str = "us-east-1", results_dir: str = "pipeline_results", video_cfg: dv.Config = None):
        self.audio_pipeline = HealthAudioPipeline(region=region, results_dir=results_dir)
        self.results_dir = Path(results_dir)
        self.results_dir.mkdir(parents=True, exist_ok=True)
        self.video_cfg = video_cfg or dv.Config()
        self.video_handler = VideoHandler(self.video_cfg)

        # Config de email (lê do ambiente; ajuste conforme necessário)
        self.smtp_host = os.getenv("SMTP_HOST", "smtp.gmail.com")
        self.smtp_port = int(os.getenv("SMTP_PORT", "587"))
        self.smtp_user = os.getenv("SMTP_USER", "")
        self.smtp_pass = os.getenv("SMTP_PASS", "")
        self.alert_recipient = os.getenv("ALERT_RECIPIENT", "notify@example.com")
        self.alert_sender = os.getenv("ALERT_SENDER", self.smtp_user or "no-reply@example.com")

    def _is_audio(self, path: Path) -> bool:
        return path.suffix.lower() in AUDIO_EXTS

    def _is_video(self, path: Path) -> bool:
        return path.suffix.lower() in VIDEO_EXTS
    
    def _should_notify_audio(self, result: dict) -> bool:
        if result.get("status") != "success":
            return False
        analysis = result.get("analysis", {})
        risk = analysis.get("risk_level")
        sentiment = analysis.get("sentiment", {}).get("sentiment", "").lower()
        # Regras de exemplo: notificar se risco alto ou sentimento negativo
        return (risk == "high") or (sentiment in {"negative", "negativo", "neg"})
    
    def _should_notify_video(self, result: dict) -> bool:
        if result.get("status") != "success":
            return False
        return bool(result.get("violence_detected"))
    
    def notify_email(self, subject: str, body: str, to: str = None) -> None:
        """
        Envia um email simples via SMTP. Lê credenciais do ambiente.
        Não lança exceção em produção; apenas loga erro.
        """
        to = to or self.alert_recipient
        if not (self.smtp_user and self.smtp_pass):
            logger.warning("Credenciais SMTP não configuradas; pulando envio de email.")
            return

        msg = EmailMessage()
        msg["Subject"] = subject
        msg["From"] = self.alert_sender
        msg["To"] = to
        msg.set_content(body)

        try:
            with smtplib.SMTP(self.smtp_host, self.smtp_port, timeout=10) as smtp:
                smtp.ehlo()
                if self.smtp_port == 587:
                    smtp.starttls()
                    smtp.ehlo()
                smtp.login(self.smtp_user, self.smtp_pass)
                smtp.send_message(msg)
            logger.info(f"Email de alerta enviado para {to}")
        except Exception as e:
            logger.exception(f"Falha ao enviar email de alerta: {e}")

    def process(self, file_path: str) -> Dict[str, Any]:
        path = Path(file_path)
        if not path.exists():
            logger.error(f"Arquivo não encontrado: {file_path}")
            return {"status": "error", "error": "file_not_found", "file": str(path)}

        if self._is_audio(path):
            logger.info("Arquivo identificado como áudio. Processando com HealthAudioPipeline.")
            result = self.audio_pipeline.process_audio(str(path))
            saved = self.audio_pipeline.save(result)

            # Verifica gatilho e notifica se necessário
            if self._should_notify_audio(result):
                subject = f"[ALERTA] Áudio com risco detectado: {result.get('file')}"
                body = (
                    f"Arquivo: {result.get('file')}\n"
                    f"Risco: {result.get('analysis', {}).get('risk_level')}\n"
                    f"Sentimento: {result.get('analysis', {}).get('sentiment', {}).get('sentiment')}\n\n"
                    f"Trecho da transcrição:\n{(result.get('transcript') or '')[:1000]}\n\n"
                    f"Resultado completo salvo em: {saved}"
                )
                self.notify_email(subject, body)

            return {"type": "audio", "result": result, "saved": saved}

        if self._is_video(path):
            logger.info("Arquivo identificado como vídeo. Processando com DomesticViolence pipeline.")
            try:
                model, class_names = self.video_handler.load_model_and_classes()
                result = self.video_handler.infer(model, class_names, str(path))
            except Exception as e:
                logger.exception("Erro ao processar vídeo")
                result = {"file": path.name, "status": "error", "error": str(e)}

            saved = self.audio_pipeline.save(result, prefix="video_result")

            # Verifica gatilho e notifica se necessário
            if self._should_notify_video(result):
                subject = f"[ALERTA] Violência detectada no vídeo: {result.get('file')}"
                # inclui primeiras detecções no corpo
                detections_preview = "\n".join(f"frame {f}: {lab} ({conf:.2f})" for f, lab, conf in result.get("detections", [])[:10])
                body = (
                    f"Arquivo: {result.get('file')}\n"
                    f"Violência detectada: {result.get('violence_detected')}\n\n"
                    f"Detecções (amostra):\n{detections_preview}\n\n"
                    f"Resultado completo salvo em: {saved}"
                )
                self.notify_email(subject, body)

            return {"type": "video", "result": result, "saved": saved}

        logger.error("Tipo de arquivo não suportado.")
        return {"status": "error", "error": "unsupported_file_type", "file": str(path)}


def parse_args():
    p = argparse.ArgumentParser(description="Roteador que chama pipeline de áudio ou vídeo conforme tipo do arquivo")
    p.add_argument("--file", required=True, help="Caminho para o arquivo de áudio ou vídeo")
    p.add_argument("--region", default="us-east-1", help="Região AWS (para pipeline de áudio)")
    p.add_argument("--results-dir", default="pipeline_results", help="Diretório para salvar resultados")
    p.add_argument("--video-data-root", default=dv.Config.data_root, help="Diretório com train/val para treinar o modelo de vídeo (se necessário)")
    return p.parse_args()


def main():
    args = parse_args()
    # Ajusta config de vídeo se o usuário passou outro data_root
    video_cfg = dv.Config()
    video_cfg.data_root = args.video_data_root

    processor = MainProcessor(region=args.region, results_dir=args.results_dir, video_cfg=video_cfg)
    outcome = processor.process(args.file)

    print("\nResultado final:")
    if outcome.get("status") == "error":
        print(f"Erro: {outcome.get('error')}")
    else:
        typ = outcome.get("type")
        print(f"Tipo: {typ}")
        print("Detalhes:")
        print(json.dumps(outcome["result"], indent=2, ensure_ascii=False))
        print(f"Arquivo salvo em: {outcome.get('saved')}")


if __name__ == "__main__":
    main()
