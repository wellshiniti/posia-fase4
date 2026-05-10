# Multimodal Health PoC (Saúde da Mulher)

Projeto prova de conceito para análise multimodal (vídeo, áudio, texto) aplicada à saúde da mulher.
Inclui pipelines iniciais para: YOLOv8 (vídeo), AWS Transcribe (áudio), AWS Comprehend (texto) e geração de relatório com OpenAI.

## Estrutura do repositório
project-root/
├─ audio/
│  └─ transcribe_pipeline.py
├─ video/
│  └─ yolo_pipeline.py
├─ text/
│  └─ comprehend_pipeline.py
├─ integration/
│  └─ report_generator.py
├─ sample_data/
│  ├─ sample_audio.wav
│  └─ sample_video.mp4
├─ tests/
│  └─ test_poc.py
├─ .env.example
├─ requirements.txt
├─ run_poc.py
└─ README.md


## Pré-requisitos
- Python 3.10+ recomendado
- Conta AWS com permissões para S3, Transcribe e Comprehend (para testes reais)
- Chave OpenAI (para geração de relatórios)
- `git`, `ffmpeg` (opcional para manipular mídia)

## Instalação (local)
1. Crie e ative virtualenv:
python -m venv .venv
source .venv/bin/activate   # macOS / Linux
.venv\Scripts\activate      # Windows

##Instale as biliotecas
pip install -r requirements.txt

## Preence as credenciais de ambiente
AWS_ACCESS_KEY_ID=...
AWS_SECRET_ACCESS_KEY=...
AWS_REGION=us-east-1
OPENAI_API_KEY=...
S3_BUCKET_FOR_UPLOAD=your-bucket
YOLO_MODEL_PATH=path/to/yolov8n.pt

