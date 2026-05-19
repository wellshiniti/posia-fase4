import argparse
import json
import logging
from pathlib import Path
from typing import Dict, Any, List
import smtplib 
from email.message import EmailMessage
import os
from audio.HealthAudioPipeline import HealthAudioPipeline
import video.DomesticViolence as dv
import cv2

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
        device = dv.get_device()
        if self._model_file_exists():
            _, _, class_names = dv.get_dataloaders(self.cfg.data_root, batch_size=1, img_size=self.cfg.imgsz)
            model = dv.build_model(num_classes=len(class_names), freeze_backbone=True).to(device)
            state = dv.torch.load(self.cfg.best_model_path, map_location=device)
            model.load_state_dict(state)
            model.to(device)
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
        return (risk == "high") or (sentiment in {"negative", "negativo", "neg"})
    
    def _should_notify_video(self, result: dict) -> bool:
        if result.get("status") != "success":
            return False
        return bool(result.get("violence_detected"))
    
    def notify_email(self, subject: str, body: str, to: str = None) -> None:
        to = to or self.alert_recipient
        if not (self.smtp_user and self.smtp_pass):
            logger.warning("SMTP não configurado; alerta não enviado.")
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
            logger.info(f"Alerta enviado para {to}")
        except Exception as e:
            logger.error(f"Falha ao enviar email: {e}")

    def capture_frame(self, video_path: str, frame_number: int, output_path: str):
        cap = cv2.VideoCapture(video_path)
        cap.set(cv2.CAP_PROP_POS_FRAMES, frame_number)
        ret, frame = cap.read()
        if ret:
            cv2.imwrite(output_path, frame)
        cap.release()        

    def process(self, file_path: str) -> Dict[str, Any]:
        path = Path(file_path)
        if not path.exists():
            logger.error(f"Arquivo não encontrado: {file_path}")
            return {"status": "error", "error": "file_not_found", "file": str(path)}

        if self._is_audio(path):
            logger.info("Processando áudio...")
            result = self.audio_pipeline.process_audio(str(path))
            saved = self.audio_pipeline.save(result)
            if self._should_notify_audio(result):
                self.notify_email(
                    subject=f"[ALERTA] Áudio com risco: {result.get('file')}",
                    body=f"Arquivo: {result.get('file')}\nRisco: {result.get('analysis', {}).get('risk_level')}\nSentimento: {result.get('analysis', {}).get('sentiment', {}).get('sentiment')}\n\nResultado salvo em: {saved}"
                )
            return {"type": "audio", "result": result, "saved": saved}

        if self._is_video(path):
            logger.info("Processando vídeo...")
            try:
                model, class_names = self.video_handler.load_model_and_classes()
                result = self.video_handler.infer(model, class_names, str(path))
            except Exception as e:
                logger.error(f"Erro ao processar vídeo: {e}")
                result = {"file": path.name, "status": "error", "error": str(e)}

            saved = self.audio_pipeline.save(result, prefix="video_result")

            if self._should_notify_video(result):
                subject = f"[ALERTA] Violência detectada: {result.get('file')}"
                body = f"Arquivo: {result.get('file')}\nViolência: {result.get('violence_detected')}\n\nResultado salvo em: {saved}"

                # Captura o primeiro frame detectado
                if result.get("detections"):
                    frame_number = result["detections"][0][0]  # índice do frame
                    frame_path = "frame_detectado.jpg"
                    self.capture_frame(str(path), frame_number, frame_path)

                    # Anexa frame ao e-mail
                    msg = EmailMessage()
                    msg["Subject"] = subject
                    msg["From"] = self.alert_sender
                    msg["To"] = self.alert_recipient
                    msg.set_content(body)
                    with open(frame_path, "rb") as f:
                        msg.add_attachment(f.read(),
                                           maintype="image",
                                           subtype="jpeg",
                                           filename="frame_detectado.jpg")
                    try:
                        with smtplib.SMTP(self.smtp_host, self.smtp_port, timeout=10) as smtp:
                            if self.smtp_port == 587:
                                smtp.starttls()
                            smtp.login(self.smtp_user, self.smtp_pass)
                            smtp.send_message(msg)
                        logger.info(f"Alerta com screenshot enviado para {self.alert_recipient}")
                    except Exception as e:
                        logger.error(f"Falha ao enviar email com screenshot: {e}")

            return {"type": "video", "result": result, "saved": saved}

        logger.error("Tipo de arquivo não suportado.")
        return {"status": "error", "error": "unsupported_file_type", "file": str(path)}


def parse_args():
    p = argparse.ArgumentParser(description="Pipeline de áudio/vídeo")
    p.add_argument("--file", required=True, help="Arquivo de áudio ou vídeo")
    p.add_argument("--region", default="us-east-1", help="Região AWS")
    p.add_argument("--results-dir", default="pipeline_results", help="Diretório de resultados")
    p.add_argument("--video-data-root", default=dv.Config.data_root, help="Diretório de treino/val para vídeo")
    return p.parse_args()


def main():
    args = parse_args()
    video_cfg = dv.Config(); video_cfg.data_root = args.video_data_root
    processor = MainProcessor(region=args.region, results_dir=args.results_dir, video_cfg=video_cfg)
    outcome = processor.process(args.file)

    print("\nResultado final:")
    if outcome.get("status") == "error":
        print(f"Erro: {outcome.get('error')}")
    else:
        print(f"Tipo: {outcome.get('type')}")
        print(json.dumps(outcome["result"], indent=2, ensure_ascii=False))
        print(f"Arquivo salvo em: {outcome.get('saved')}")


if __name__ == "__main__":
    main()
