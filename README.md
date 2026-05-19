# 🎤 Pipeline de Análise de Saúde da Mulher - Áudio e Vídeo

Um sistema inteligente de análise multimodal que combina processamento de **áudio** (transcrição e análise de sentimento com AWS) e **vídeo** (detecção de violência doméstica com deep learning) para avaliação da saúde integral da mulher.

## 📋 Características Principais

### 🔊 Análise de Áudio
✅ Transcrição automática de áudios em português com AWS Transcribe  
✅ Análise de sentimento (positivo, negativo, neutro, misto)  
✅ Detecção de indicadores de saúde (depressão, ansiedade, violência, dor, estresse, menopausa)  
✅ Cálculo automático de nível de risco  
✅ Extração de frases-chave e entidades  

### 🎥 Análise de Vídeo
✅ Detecção de violência doméstica em tempo real  
✅ Classificação com modelo ResNet18 pré-treinado  
✅ Análise frame-by-frame com intervalo configurável  
✅ Relatórios detalhados com timestamps  

### 📊 Funcionalidades Gerais
✅ Pipeline unificado para processar áudio OU vídeo  
✅ Geração de relatórios em JSON  
✅ Suporte a processamento em lote  
✅ Exportação de transcrições em TXT  

## 🏗️ Estrutura do Projeto

```
posia-fase4/
├── main.py                          # Roteador principal (áudio ou vídeo)
├── requirements.txt                 # Dependências do projeto
├── README.md                        # Este arquivo
│
├── audio/                           # Módulo de processamento de áudio
│   ├── HealthAudioPipeline.py      # Pipeline principal de áudio
│   ├── transcribe_pipeline.py      # Integração com AWS Transcribe
│   ├── sentiment_analyzer.py       # Análise de sentimento com AWS Comprehend
│   ├── transcripts/                # Transcrições salvas em TXT
│   └── sentiment_analysis/         # Análises de sentimento salvas
│
├── video/                           # Módulo de processamento de vídeo
│   └── DomesticViolence.py         # Classificação de violência com PyTorch
│
├── dataset/                         # Dados para treinamento de modelo de vídeo
│   ├── train/                       # Imagens de treinamento
│   └── val/                         # Imagens de validação
│
├── sample_data/                     # Dados de exemplo
│   ├── SaudeMulherAudio/            # Áudios de exemplo
│   └── Violencia Domestica/         # Vídeos de exemplo
│
└── pipeline_results/                # Resultados de processamento (JSON)
```

## 📦 Instalação Rápida (5 minutos)

### Pré-requisitos
- **Python 3.9+**
- **Conta AWS** com permissões para:
  - AWS Transcribe
  - AWS Comprehend
  - Amazon S3 (para upload de áudios)
- **GPU CUDA** (recomendado para vídeo, mas CPU funciona)

### Passo 1: Instalar Dependências

```bash
pip install -r requirements.txt
```

### Passo 2: Configurar Variáveis de Ambiente

Crie um arquivo `.env` na raiz do projeto:

```bash
cp .env.example .env
```

Edite `.env` com suas credenciais AWS:

```env
AWS_REGION=us-east-1
AWS_ACCESS_KEY_ID=sua_chave_aqui
AWS_SECRET_ACCESS_KEY=sua_secret_aqui
S3_BUCKET_FOR_UPLOAD=seu-bucket-s3
AWS_COMPREHEND_ROLE_ARN=arn:aws:iam::ID:role/ComprehendRole
```

### Passo 3: Configurar AWS (Primeira Vez)

```bash
# Configurar credenciais AWS interativamente
aws configure

# Ou via variáveis de ambiente
export AWS_ACCESS_KEY_ID=sua_chave
export AWS_SECRET_ACCESS_KEY=sua_secret
export AWS_REGION=us-east-1

# Criar bucket S3 (se necessário)
aws s3 mb s3://seu-bucket-nome --region us-east-1
```

## 🚀 Uso

### Processar um Arquivo (Áudio ou Vídeo)

```bash
# Áudio
python main.py --file sample_data/SaudeMulherAudio/seu_audio.mp3

# Vídeo
python main.py --file sample_data/Violencia\ Domestica/seu_video.mp4

# Com opções customizadas
python main.py \
  --file caminho/para/arquivo \
  --region us-east-1 \
  --results-dir pipeline_results
```

## 🔍 Indicadores de Saúde Detectados

### Sentimentos (Análise de Áudio)
- 🟢 **POSITIVE**: Sentimento positivo detectado
- 🔴 **NEGATIVE**: Sentimento negativo detectado  
- ⚪ **NEUTRAL**: Sem sentimento predominante
- 🟠 **MIXED**: Sentimentos mistos

### Indicadores Clínicos
- **Depression** (Depressão): Palavras-chave como "triste", "sem esperança", "deprimida"
- **Anxiety** (Ansiedade): "ansiedade", "nervosa", "medo", "preocupação"
- **Violence** (Violência): "agressão", "abuso", "medo do parceiro"
- **Pain** (Dor): "dor", "dolorida", "incômodo"
- **Stress** (Estresse): "estressada", "cansada", "sobrecarregada"
- **Postpartum Issues** (Pós-parto): "pós-parto", "bebê", "amamentação"
- **Menopause** (Menopausa): "menopausa", "fogacho", "ressecamento"

## ⚠️ Níveis de Risco

O sistema calcula um nível de risco baseado em múltiplos indicadores:

- 🟢 **LOW**: Sentimento positivo, sem indicadores críticos
- 🟡 **MEDIUM**: Alguns indicadores presentes, sentimento neutro/misto
- 🟠 **HIGH**: Múltiplos indicadores, sentimento negativo
- 🔴 **CRITICAL**: Indicadores críticos como violência ou depressão severa

## 📊 Saída e Relatórios

Todos os resultados são salvos em `pipeline_results/` como JSON:

```json
{
  "file": "audio.mp3",
  "type": "audio",
  "transcript": "texto da transcrição...",
  "analysis": {
    "risk_level": "HIGH",
    "sentiment": {
      "sentiment": "NEGATIVE",
      "scores": { "positive": 0.1, "negative": 0.8, "neutral": 0.05, "mixed": 0.05 }
    },
    "health_indicators": { "depression": true, "anxiety": true, "violence": false }
  },
  "status": "success"
}
```

## 📝 Licença

MIT License - Veja o arquivo LICENSE para detalhes.

```python
import pandas as pd

# Após processar lote
results = pipeline.process_batch_audio(audio_dir)

# Converter para DataFrame
rows = []
for result in results['results']:
    rows.append({
        'file': result['file'],
        'category': result['category'],
        'sentiment': result['analysis']['sentiment']['sentiment'],
        'risk': result['analysis']['risk_level'],
        'positive_score': result['analysis']['sentiment']['scores']['positive'],
        'negative_score': result['analysis']['sentiment']['scores']['negative'],
    })

df = pd.DataFrame(rows)
df.to_csv('analises.csv', index=False)
```

## 🔐 Segurança

- ✅ Nunca commit `.env` com credenciais reais
- ✅ Use AWS IAM roles em produção
- ✅ Implemente KMS para encrypt dados no S3
- ✅ Revise logs de CloudTrail regularmente
- ✅ Limite permissões IAM ao mínimo necessário

## 📚 Referências

- [AWS Transcribe Documentation](https://docs.aws.amazon.com/transcribe/)
- [AWS Comprehend Documentation](https://docs.aws.amazon.com/comprehend/)
- [Boto3 Documentation](https://boto3.amazonaws.com/v1/documentation/api/latest/index.html)
- [AWS CLI Configuration](https://docs.aws.amazon.com/cli/latest/userguide/cli-configure-files.html)

## 📄 Licença

Este projeto é licenciado sob a MIT License - veja o arquivo [LICENSE](LICENSE) para detalhes.

## 👥 Autores

Desenvolvido como parte do projeto POSIA Fase 4 - Análise de Saúde da Mulher

---

**Nota**: Este é um projeto educacional. Para uso em produção, implemente autenticação, validações adicionais e conformidade com regulamentações de dados de saúde (LGPD, HIPAA, etc).
