import os, boto3, time, logging, requests, json
from pathlib import Path
from datetime import datetime
from typing import Dict, List, Optional
from urllib.parse import urlparse

logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(levelname)s - %(message)s")
logger = logging.getLogger(__name__)

class AWSTranscribePipeline:
    """Pipeline de transcrição usando AWS Transcribe"""

    def __init__(self, region="us-east-1"):
        self.bucket = os.getenv("S3_BUCKET_FOR_UPLOAD")
        if not self.bucket:
            logger.warning("⚠️ S3_BUCKET_FOR_UPLOAD não configurado")
        try:
            self.s3_client = boto3.client("s3", region_name=region)
            self.transcribe_client = boto3.client("transcribe", region_name=region)
            logger.info(f"✓ Clientes AWS inicializados (região: {region})")
        except Exception as e:
            logger.error(f"✗ Erro ao inicializar clientes AWS: {e}")
            raise
        self.transcripts_dir = Path("transcripts"); self.transcripts_dir.mkdir(exist_ok=True)

    def upload_to_s3(self, file_path: str) -> str:
        file_name = Path(file_path).name
        key = f"audio_uploads/{datetime.now().strftime('%Y%m%d')}/{file_name}"
        logger.info(f"Enviando para S3: s3://{self.bucket}/{key}")
        self.s3_client.upload_file(file_path, self.bucket, key)
        uri = f"s3://{self.bucket}/{key}"
        logger.info(f"✓ Upload concluído: {uri}")
        return uri

    def start_transcription_job(self, file_path: str, job_name: Optional[str]=None) -> str:
        s3_uri = self.upload_to_s3(file_path)
        ext = Path(file_path).suffix.lower().strip(".") or "mp3"
        if not job_name:
            base = "".join(c if c.isalnum() or c in "-_." else "_" for c in Path(file_path).stem)
            job_name = f"transcribe_{base[:40]}_{int(time.time())}"
        job_name = job_name[:63]
        output_key = f"transcripts/{job_name}.json"
        logger.info(f"Iniciando job: {job_name}, arquivo={s3_uri}, formato={ext}")
        self.transcribe_client.start_transcription_job(
            TranscriptionJobName=job_name,
            Media={"MediaFileUri": s3_uri},
            MediaFormat=ext if ext in ["mp3","wav","flac","ogg","m4a"] else "mp3",
            LanguageCode="pt-BR",
            OutputBucketName=self.bucket,
            OutputKey=output_key
        )
        return job_name

    def wait_for_job_completion(self, job_name: str, max_wait=3600) -> Dict:
        start = time.time()
        while True:
            resp = self.transcribe_client.get_transcription_job(TranscriptionJobName=job_name)
            status = resp["TranscriptionJob"]["TranscriptionJobStatus"]
            elapsed = int(time.time()-start)
            logger.info(f"Status do job={job_name}: {status} ({elapsed}/{max_wait}s)")
            if status in {"COMPLETED","FAILED"}:
                if status=="FAILED":
                    logger.error(f"✗ Job falhou: {resp['TranscriptionJob'].get('FailureReason')}")
                return resp["TranscriptionJob"]
            if elapsed > max_wait: raise TimeoutError("Tempo excedido")
            time.sleep(10)

    def get_transcript_text(self, job_name: str) -> str:
        logger.info(f"Obtendo transcrição para job: {job_name}")
        resp = self.transcribe_client.get_transcription_job(TranscriptionJobName=job_name)
        transcript_uri = resp["TranscriptionJob"]["Transcript"]["TranscriptFileUri"]
        logger.info(f"Transcript URI: {transcript_uri}")

        # Extrair bucket e chave corretamente
        parsed = urlparse(transcript_uri)
        path_parts = parsed.path.lstrip("/").split("/", 1)
        bucket = path_parts[0]              # "posia"
        key = path_parts[1]                 # "transcripts/transcribe_job.json"

        logger.info(f"Lendo objeto do S3: bucket={bucket}, key={key}")
        obj = self.s3_client.get_object(Bucket=bucket, Key=key)
        data = json.loads(obj["Body"].read().decode("utf-8"))

        transcript_text = data["results"]["transcripts"][0]["transcript"]
        logger.info(f"✓ Transcrição obtida com sucesso ({len(transcript_text)} caracteres)")
        return transcript_text

    def transcribe_file(self, file_path: str, job_name: Optional[str]=None) -> str:
        if not Path(file_path).exists():
            raise FileNotFoundError(file_path)
        logger.info(f"Iniciando transcrição de: {file_path}")
        job = self.start_transcription_job(file_path, job_name)
        self.wait_for_job_completion(job)
        text = self.get_transcript_text(job)
        out_file = self.transcripts_dir/f"{job}.txt"
        out_file.write_text(text, encoding="utf-8")
        logger.info(f"✓ Transcrição salva em: {out_file}")
        return text

    def transcribe_batch(self, files: List[str]) -> Dict[str,str]:
        results = {}
        for f in files:
            try:
                logger.info(f"Transcrevendo arquivo: {f}")
                results[f] = self.transcribe_file(f)
            except Exception as e:
                logger.error(f"Erro ao transcrever {f}: {e}")
                results[f] = None
        return results
