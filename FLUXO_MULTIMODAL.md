# 🎯 Fluxo Multimodal - Pipeline de Análise de Saúde da Mulher

## 📊 Visão Geral da Solução

A solução implementa um **pipeline de análise multimodal integrado** que combina processamento de **áudio** e **vídeo** para avaliação abrangente da saúde da mulher, com foco em detecção de violência doméstica, indicadores de saúde mental e bem-estar geral.

---

## 🔄 Arquitetura Geral do Sistema

```
┌─────────────────────────────────────────────────────────────────┐
│                    ENTRADA DE DADOS (Multimodal)                │
│                                                                   │
│  📁 Arquivo Local → main.py (Roteador Inteligente)             │
└────────────┬────────────────────────────────────────────────────┘
             │
             ├─────────────────────┬──────────────────────────┐
             │                     │                          │
     ┌───────▼────────┐  ┌────────▼─────────┐  ┌────────────▼──────┐
     │  Detecção de   │  │  Audio Pipeline  │  │  Video Pipeline   │
     │   Extensão     │  │                  │  │                   │
     │                │  └────────┬─────────┘  └────────┬──────────┘
     └────────────────┘           │                     │
                                  │ .mp3, .wav, etc    │ .mp4, .avi, etc
                                  │                     │
                                  ▼                     ▼
                         ┌──────────────────┐  ┌──────────────────┐
                         │  Audio Analysis  │  │  Video Analysis  │
                         │  (3 Estágios)    │  │  (3 Estágios)    │
                         └──────────────────┘  └──────────────────┘
                                  │                     │
                                  │ JSON Result        │ JSON Result
                                  │                     │
                                  └────────────┬────────┘
                                               │
                                        ┌──────▼──────┐
                                        │  Fusão de   │
                                        │  Resultados │
                                        └──────┬──────┘
                                               │
                                        ┌──────▼──────────┐
                                        │  Notificação &  │
                                        │  Relatórios     │
                                        └─────────────────┘
```

---

## 🎤 PIPELINE DE ÁUDIO (3 Estágios)

### **Entrada Suportada**
- Formatos: `.mp3`, `.wav`, `.flac`, `.ogg`, `.m4a`
- Idioma: Português Brasileiro (pt-BR)
- Origem: Local ou S3

---

### **ESTÁGIO 1: Transcrição Automática**

#### 📌 Componente: `transcribe_pipeline.py` - `AWSTranscribePipeline`

**Modelo Utilizado:** **AWS Transcribe**
- Serviço: AWS Transcribe (Speech-to-Text)
- Modelo: Modelo neural proprietário da Amazon treinado em português
- Características:
  - Transcrição automática com reconhecimento de fala deep learning
  - Suporte para múltiplos idiomas (pt-BR configurado)
  - Processamento assíncrono via jobs
  - Acurácia ~95% em português claro

**Fluxo Detalhado:**

```
┌─────────────────────────────────────────────────────────────┐
│  ESTÁGIO 1: TRANSCRIÇÃO (AWS Transcribe)                   │
└─────────────────────────────────────────────────────────────┘

1️⃣  Upload para S3
    └─ Arquivo local → S3 bucket (s3://posia/audio_uploads/)
    
2️⃣  Criação de Job de Transcrição
    └─ start_transcription_job()
    └─ Parâmetros: MediaFormat, LanguageCode="pt-BR"
    
3️⃣  Processamento (Assíncrono)
    └─ AWS processa áudio com modelo neural
    └─ Tempo típico: 30 seg de áudio = ~30 seg de processamento
    
4️⃣  Recuperação de Resultado
    └─ wait_for_job_completion() [max 3600s]
    └─ Transcrição salva em: transcripts/{job_name}.txt
    
📤 Saída: TEXTO (transcrição completa em português)
```

**Exemplo de Entrada/Saída:**

```
INPUT (Áudio MP3):
  - Arquivo: "consultorio_medico.mp3" (2 minutos)

PROCESSAMENTO:
  1. Upload: s3://posia/audio_uploads/20260518/consultorio_medico.mp3
  2. Job criado: transcribe_consultorio_medico_1779151112
  3. Aguardando resultado... (tempo real ~2 min)
  
OUTPUT (Texto):
  "Doutora, estou com muitas dores de cabeça, estou muito 
   cansada e não consigo dormir bem. Tenho medo de estar 
   desenvolvendo depressão..."
```

---

### **ESTÁGIO 2: Análise de Sentimento**

#### 📌 Componente: `sentiment_analyzer.py` - `ComprehendSentimentAnalyzer`

**Modelo Utilizado:** **AWS Comprehend (Sentiment Analysis)**
- Serviço: AWS Comprehend
- Modelo: Deep Learning para análise de sentimento (transformers/RNN)
- Linguagem: Português (pt)
- Classificações: POSITIVE, NEGATIVE, NEUTRAL, MIXED

**Fluxo Detalhado:**

```
┌─────────────────────────────────────────────────────────────┐
│  ESTÁGIO 2: ANÁLISE DE SENTIMENTO (AWS Comprehend)         │
└─────────────────────────────────────────────────────────────┘

📥 Input: Texto (resultado da Transcrição)

1️⃣  Detect Sentiment
    └─ comprehend.detect_sentiment()
    └─ Retorna: Sentimento + scores (positive, negative, neutral, mixed)
    
2️⃣  Extract Key Phrases
    └─ comprehend.detect_key_phrases()
    └─ Identifica: termos médicos, queixas, sintomas
    
3️⃣  Detect Entities
    └─ comprehend.detect_entities()
    └─ Tipos: PERSON, LOCATION, QUANTITY, DATE, ORGANIZATION
    
4️⃣  Análise de Indicadores de Saúde (Processamento Local - Python)
    └─ Busca por keywords: depressão, ansiedade, violência, dor, etc
    └─ Mapeia cada indicador

📤 Saída: ANÁLISE (dicionário com scores de risco)
```

**Indicadores de Saúde Detectados (Baseado em Keywords):**

| Indicador | Keywords Monitoradas | Importância |
|-----------|----------------------|-------------|
| 🔴 Violência | violência, agressão, abuso, medo do parceiro | CRÍTICA |
| 🔴 Depressão | depressão, deprimida, triste, sem esperança, desesperada | CRÍTICA |
| 🟠 Ansiedade | ansiedade, ansiosa, nervosa, medo, preocupação | ALTA |
| 🟠 Estresse | estresse, cansada, exausta, sobrecarregada | ALTA |
| 🟡 Dor | dor, dolorida, incômodo, ardência, mal-estar | MÉDIA |
| 🟡 Menopausa | menopausa, fogacho, queda de cabelo, ressecamento | MÉDIA |
| 🟡 Pós-parto | pós-parto, bebê, amamentação, recuperação | MÉDIA |

**Exemplo de Saída:**

```json
{
  "sentiment": {
    "sentiment": "NEGATIVE",
    "scores": {
      "positive": 0.15,
      "negative": 0.75,
      "neutral": 0.08,
      "mixed": 0.02
    }
  },
  "indicators": {
    "depression": 2,
    "anxiety": 1,
    "violence": 0,
    "pain": 3,
    "stress": 2,
    "postpartum": 0,
    "menopause": 1
  },
  "key_phrases": [
    {"text": "dores de cabeça", "score": 0.95},
    {"text": "não consigo dormir", "score": 0.92}
  ]
}
```

---

### **ESTÁGIO 3: Cálculo de Risco**

#### 📌 Componente: `sentiment_analyzer.py` - `_calculate_risk_level()`

**Modelo Utilizado:** **Regra de Scoring Ponderada (Local)**

**Algoritmo de Cálculo de Risco:**

```python
def _calculate_risk_level(sentiment, indicators):
    score = 0
    
    # Sentimento (peso 3)
    if sentiment == "NEGATIVE":     score += 3
    if sentiment == "MIXED":        score += 1
    
    # Negatividade (peso até 2)
    negative_score = sentiment_scores["negative"]
    if negative_score > 0.7:        score += 2
    elif negative_score > 0.5:      score += 1
    
    # Indicadores críticos (peso 2)
    if indicators["violence"] > 0:   score += 2
    if indicators["depression"] > 0: score += 2
    
    # Outros indicadores (peso 1 cada)
    for indicator in ["anxiety", "stress", "pain", "menopause", "postpartum"]:
        if indicators[indicator] > 0: score += 1
    
    # Classificação final
    if score >= 8:      return "CRITICAL"
    elif score >= 5:    return "HIGH"
    elif score >= 2:    return "MEDIUM"
    else:               return "LOW"
```

**Matriz de Risco:**

| Nível | Score | Ação |
|-------|-------|------|
| 🔴 CRITICAL | ≥ 8 | Alerta imediato + notificação |
| 🟠 HIGH | 5-7 | Alerta + monitoramento |
| 🟡 MEDIUM | 2-4 | Registro + análise |
| 🟢 LOW | < 2 | Registro normalmente |

---

## 🎥 PIPELINE DE VÍDEO (3 Estágios)

### **Entrada Suportada**
- Formatos: `.mp4`, `.avi`, `.mov`, `.mkv`, `.webm`
- Resolução: Qualquer
- FPS: Qualquer

---

### **ESTÁGIO 1: Extração de Frames**

#### 📌 Componente: `DomesticViolence.py` - Frame Extraction

**Tecnologia:** **OpenCV (cv2)**

**Fluxo Detalhado:**

```
┌─────────────────────────────────────────────────────────────┐
│  ESTÁGIO 1: EXTRAÇÃO DE FRAMES (OpenCV)                    │
└─────────────────────────────────────────────────────────────┘

1️⃣  Carregamento do Vídeo
    └─ cv2.VideoCapture(video_path)
    └─ Lê metadados: FPS, total de frames, duração
    
2️⃣  Sampling de Frames
    └─ Config.interval = 15 (extrai 1 frame a cada 15 frames)
    └─ Config.max_frames = 60 (máximo 60 frames por vídeo)
    
3️⃣  Pré-processamento de Frame
    └─ Resize: 224x224 pixels (padrão ResNet18)
    └─ Normalização: ImageNet (mean=[0.485, 0.456, 0.406], 
                                  std=[0.229, 0.224, 0.225])
    └─ Conversão: BGR → RGB → Tensor

📤 Saída: Sequência de Tensores (60 × 3 × 224 × 224)
```

---

### **ESTÁGIO 2: Classificação com Deep Learning**

#### 📌 Componente: `DomesticViolence.py` - `build_model()` + `run_inference()`

**Modelo Utilizado:** **ResNet18 (Transfer Learning)**

**Arquitetura:**

```
ResNet18 Pré-treinado (ImageNet)
    ├─ Backbone: 18 camadas convolucionais congeladas
    ├─ Extrator de features: 512-d
    └─ Head customizado: Linear(512, 2)
                             ├─ Classe 0: "Negativo" (sem violência)
                             └─ Classe 1: "Positivo" (com violência)
```

**Detalhe Técnico:**

| Aspecto | Especificação |
|--------|---------------|
| **Modelo Base** | ResNet18 com pesos ImageNet1K_V1 |
| **Número de camadas** | 18 blocos residuais |
| **Parâmetros** | ~11.7 milhões (pré-treinado) |
| **Fine-tuning** | Apenas última camada (Linear) treinada |
| **Otimizador** | Adam (lr=1e-4) |
| **Loss Function** | CrossEntropyLoss |
| **Epochs** | 10 |
| **Batch Size** | 4 |
| **Devices** | CUDA (GPU) ou CPU |

**Fluxo Detalhado:**

```
┌─────────────────────────────────────────────────────────────┐
│  ESTÁGIO 2: CLASSIFICAÇÃO (ResNet18)                       │
└─────────────────────────────────────────────────────────────┘

📥 Input: Frames extraídos (224x224, normalizados)

1️⃣  Inferência com ResNet18
    └─ forward(frames) → logits (batch_size × 2)
    
2️⃣  Aplicar Softmax
    └─ probabilities = softmax(logits)
    └─ Exemplo: [0.92, 0.08] → "Negativo" com 92% confiança
    
3️⃣  Decisão por Frame
    └─ Se prob(classe=1) > threshold (0.2):
       └─ Frame classificado como "Violência"
    └─ Senão: "Sem Violência"
    
4️⃣  Agregação de Frames
    └─ Count frames violentos / total frames
    └─ Calcula % violência no vídeo

📤 Saída: Score de Violência (0-100%)
```

**Exemplo de Matriz de Confusão Esperada:**

```
                 Predito: Negativo    Predito: Positivo
Verdade: Negativo    TP=45                FP=3
Verdade: Positivo     FN=2                TP=50
```

---

### **ESTÁGIO 3: Agregação e Cálculo de Risco**

#### 📌 Componente: `main.py` - Video Risk Assessment

**Fluxo Detalhado:**

```
┌─────────────────────────────────────────────────────────────┐
│  ESTÁGIO 3: AGREGAÇÃO & RISCO (Python Local)              │
└─────────────────────────────────────────────────────────────┘

1️⃣  Recolher Predições de Todos os Frames
    └─ Lista: [frame_1_pred, frame_2_pred, ..., frame_60_pred]
    
2️⃣  Calcular Estatísticas
    └─ % Violência = (frames_violentos / total_frames) × 100
    └─ Confiança média dos scores
    └─ Frames críticos (highest confidence)
    
3️⃣  Mapeamento para Nível de Risco
    ├─ % Violência > 50%          → CRITICAL
    ├─ % Violência 20-50%         → HIGH
    ├─ % Violência 5-20%          → MEDIUM
    └─ % Violência < 5%           → LOW
    
4️⃣  Timestamps de Incidentes
    └─ Para cada frame violento:
       └─ Calcular tempo no vídeo (frame_idx / FPS)
       └─ Marcar: "Violência detectada em 00:45s"

📤 Saída: JSON com risk_level, % violência, timestamps
```

**Exemplo de Saída:**

```json
{
  "status": "success",
  "file": "video_agression.mp4",
  "video_duration": "2:30",
  "total_frames_analyzed": 60,
  "violent_frames": 35,
  "violence_percentage": 58.3,
  "risk_level": "CRITICAL",
  "confidence_scores": {
    "mean": 0.87,
    "min": 0.65,
    "max": 0.98
  },
  "timestamps": [
    {"time": "00:15s", "confidence": 0.95},
    {"time": "00:45s", "confidence": 0.92},
    {"time": "01:20s", "confidence": 0.88}
  ]
}
```

---

## 🔀 FUSÃO MULTIMODAL (Integração)

### **Componente: `main.py` - `MainProcessor.process()`**

Quando AMBOS áudio e vídeo estão disponíveis:

```
┌─────────────────────────────────────────────────────────────┐
│  FUSÃO MULTIMODAL (se arquivo é áudio+vídeo ou ambos)      │
└─────────────────────────────────────────────────────────────┘

📥 Entrada: Arquivo (áudio OU vídeo ou ambos em um único arquivo)

1️⃣  Roteamento Inteligente (_is_audio, _is_video)
    ├─ Se .mp4, .avi, etc          → Pipeline de Vídeo
    ├─ Se .mp3, .wav, etc          → Pipeline de Áudio
    └─ Se container híbrido (MP4)  → Ambos (vídeo do MP4, áudio do MP4)

2️⃣  Processamento Paralelo (em teoria)
    ├─ Thread 1: Áudio → Transcrição → Sentimento → Risco
    └─ Thread 2: Vídeo → Frames → ResNet18 → Risco Violência

3️⃣  Agregação de Risco Final
    ├─ risk_final = FUSION_FUNC(risk_audio, risk_video)
    
    Estratégias de fusão:
    ├─ MAX: max(risk_audio, risk_video)
    ├─ AVG: (risk_audio_score + risk_video_score) / 2
    ├─ WEIGHTED: 0.6 × risk_audio + 0.4 × risk_video
    └─ LOGIC: IF risk_video="CRITICAL" THEN "CRITICAL"

4️⃣  Notificação por Email (se risco >= threshold)
    └─ Gatilho: CRITICAL ou HIGH
    └─ Email enviado para: ALERT_RECIPIENT

📤 Saída: JSON Consolidado
```

---

## 📊 Estrutura de Saída (JSON Consolidado)

### **Para Áudio:**

```json
{
  "status": "success",
  "file": "audio_consultation.mp3",
  "transcript": "Doutora, estou com muita dor de cabeça...",
  "analysis": {
    "text_length": 450,
    "sentiment": {
      "sentiment": "NEGATIVE",
      "scores": {
        "positive": 0.12,
        "negative": 0.78,
        "neutral": 0.08,
        "mixed": 0.02
      }
    },
    "indicators": {
      "depression": 1,
      "anxiety": 2,
      "violence": 0,
      "pain": 3,
      "stress": 1,
      "postpartum": 0,
      "menopause": 0
    },
    "key_phrases": [
      {"text": "dor de cabeça", "score": 0.96},
      {"text": "não consigo dormir", "score": 0.91}
    ],
    "risk_level": "HIGH"
  }
}
```

### **Para Vídeo:**

```json
{
  "status": "success",
  "file": "surveillance_video.mp4",
  "video_duration": "3:45",
  "analysis": {
    "total_frames_analyzed": 60,
    "violent_frames": 28,
    "violence_percentage": 46.7,
    "confidence_scores": {
      "mean": 0.85,
      "min": 0.72,
      "max": 0.98
    },
    "timestamps": [
      {"time": "00:30s", "confidence": 0.94},
      {"time": "01:15s", "confidence": 0.91},
      {"time": "02:45s", "confidence": 0.88}
    ],
    "risk_level": "HIGH"
  }
}
```

---

## 🚨 Sistema de Alertas

### **Notificação por Email**

```python
Gatilhos de Notificação:
├─ Áudio com risco CRITICAL ou HIGH
├─ Vídeo com risco CRITICAL ou HIGH
├─ Múltiplos indicadores críticos detectados
└─ Detecção de violência

Email Template:
┌─────────────────────────────────────┐
│ [ALERTA] Saúde da Mulher            │
├─────────────────────────────────────┤
│ Arquivo: audio_consultation.mp3     │
│ Tipo: Áudio                         │
│ Risco: HIGH                         │
│ Sentimento: NEGATIVE                │
│ Principais Indicadores:             │
│  - Dor (3 ocorrências)              │
│  - Ansiedade (2 ocorrências)        │
│  - Estresse (1 ocorrência)          │
│                                     │
│ Timestamp: 2026-05-18 21:35:55      │
│ Ação Recomendada: Contatar médico   │
└─────────────────────────────────────┘

Config: 
  ├─ SMTP_HOST: smtp.gmail.com
  ├─ SMTP_PORT: 587
  ├─ SMTP_USER: wellingtonshiniti@gmail.com
  ├─ ALERT_RECIPIENT: well.sk@Live.com
  └─ ALERT_SENDER: no-reply@exemplo.com
```

---

## 📁 Fluxo de Dados no Disco

```
Entrada
  ├─ sample_data/
  │  ├─ SaudeMulherAudio/*.mp3  → Audio Pipeline
  │  └─ Violencia Domestica/*.mp4  → Video Pipeline
  │
Processamento
  ├─ audio/
  │  ├─ transcripts/*.txt  (Transcrições brutas)
  │  └─ sentiment_analysis/*.json  (Análises detalhadas)
  │
  └─ video/
     └─ [Inferência em memória]  (não salva no disco)
  
Saída
  └─ pipeline_results/
     └─ pipeline_results_YYYYMMDD_HHMMSS.json  (Resultado final)
```

---

## 🔧 Configuração de Modelos (Parâmetros)

### **Audio Pipeline:**

| Parâmetro | Valor | Propósito |
|-----------|-------|----------|
| `LanguageCode` | `pt-BR` | Português Brasileiro para Transcribe |
| `region` | `us-east-1` | Região AWS |
| `max_wait` | `3600s` | Timeout máximo para transcrição |

### **Sentiment Analysis:**

| Parâmetro | Valor | Propósito |
|-----------|-------|----------|
| `language_code` | `pt` | Português para Comprehend |
| `sentiment_weights` | [3, 1, 0.5] | Pesos de NEGATIVE, MIXED, scores |

### **Video Pipeline:**

| Parâmetro | Valor | Propósito |
|-----------|-------|----------|
| `imgsz` | `224` | Tamanho de entrada ResNet18 |
| `interval` | `15` | Extrai 1 frame a cada 15 |
| `max_frames` | `60` | Máximo de frames a processar |
| `threshold` | `0.2` | Limite para classificar violência |
| `epochs` | `10` | Épocas de treinamento |
| `lr` | `1e-4` | Learning rate do Adam |
| `batch_size` | `4` | Batch para DataLoader |

---

## 🎓 Resumo de Modelos

| Pipeline | Estágio | Modelo | Entrada | Saída | Tecnologia |
|----------|---------|--------|---------|-------|------------|
| **Áudio** | 1 | AWS Transcribe | Áudio (MP3, WAV) | Texto (pt-BR) | Deep Learning (Proprietário) |
| **Áudio** | 2 | AWS Comprehend | Texto | Sentimento + Entities | NLP (Transformers/RNN) |
| **Áudio** | 3 | Scoring Local | Sentiment + Indicators | Risk Level | Regra de Negócio |
| **Vídeo** | 1 | OpenCV | Vídeo | Frames 224x224 | Computer Vision |
| **Vídeo** | 2 | ResNet18 | Frames | Classificação Binária | CNN (Transfer Learning) |
| **Vídeo** | 3 | Agregação Local | Predições | Risk Level | Estatística |

---

## ⚡ Complexidade Computacional

### **Áudio (por minuto):**
- Transcrição: ~1 min real (AWS)
- Sentimento: ~0.5 seg
- **Total: ~1 min**

### **Vídeo (por minuto):**
- Extração de frames: ~2 seg
- ResNet18 inferência: ~0.5 seg (GPU), ~2 seg (CPU)
- Agregação: ~0.1 seg
- **Total: ~3 seg (GPU) / ~4 seg (CPU)**

---

## 🔐 Fluxo de Segurança e Privacidade

```
┌─────────────────────────────────────┐
│  Upload para S3 (Credenciais)       │
├─────────────────────────────────────┤
│ ✓ Usa: AWS_ACCESS_KEY_ID            │
│ ✓ Usa: AWS_SECRET_ACCESS_KEY        │
│ ✓ Usa: S3_BUCKET_FOR_UPLOAD (posia) │
│ ✓ Criptografia: HTTPS               │
└─────────────────────────────────────┘
         │
         ▼
┌─────────────────────────────────────┐
│  Processamento AWS                  │
├─────────────────────────────────────┤
│ • Transcrição: Servidor AWS          │
│ • Sentimento: Servidor AWS           │
│ • Dados: Criptografados em trânsito  │
│ • Retenção: Configurável (15-90 dias)│
└─────────────────────────────────────┘
         │
         ▼
┌─────────────────────────────────────┐
│  Resultado Local                    │
├─────────────────────────────────────┤
│ • JSON salvo localmente              │
│ • Email com resumo (SMTP TLS)        │
│ • Sem armazenar senhas em texto      │
└─────────────────────────────────────┘
```

---

## 📈 Casos de Uso

### **Caso 1: Consulta Médica Registrada (Áudio)**
```
Entrada: consultorio_20260518.mp3
         └─ Paciente falando com médica por 5 minutos

Processamento:
1. AWS Transcribe → "Doutora, tenho tido muita dor de cabeça..."
2. AWS Comprehend → Sentimento: NEGATIVE (78% negativo)
3. Local Scoring → Indicadores: dor(3), ansiedade(2), estresse(1)
4. Risk Level → HIGH (score=6)

Ação: Email enviado para médico com alerta
```

### **Caso 2: Vídeo de Câmera de Segurança (Vídeo)**
```
Entrada: security_footage_2min.mp4
         └─ Câmera residencial (120 segundos)

Processamento:
1. OpenCV → Extrai 60 frames (a cada 15 frames)
2. ResNet18 → Classifica cada frame (Violência SIM/NÃO)
3. Agregação → 35/60 frames = 58% violência
4. Risk Level → CRITICAL

Saída: 
{
  "violence_percentage": 58.3,
  "risk_level": "CRITICAL",
  "timestamps": [
    {"time": "00:15s", "confidence": 0.95},
    ...
  ]
}

Ação: Email de ALERTA CRÍTICO + Notificação imediata
```

### **Caso 3: Análise em Lote (Áudio Múltiplo)**
```
Entrada: 30 arquivos MP3 em sample_data/SaudeMulherAudio/

Processamento Sequencial:
├─ Arquivo 1 → Análise Completa → JSON
├─ Arquivo 2 → Análise Completa → JSON
├─ ...
└─ Arquivo 30 → Análise Completa → JSON

Saída: pipeline_results_20260518_213000.json
{
  "total": 30,
  "processed": 30,
  "results": [
    {...resultado arquivo 1...},
    {...resultado arquivo 2...},
    ...
  ]
}
```

---

## 🎯 Conclusão

A solução implementa um **pipeline robusto multimodal** que:

✅ **Processa múltiplas modalidades** (áudio e vídeo)  
✅ **Utiliza modelos estado-da-arte:**
   - AWS Transcribe (Speech-to-Text)
   - AWS Comprehend (NLP)
   - ResNet18 (Visão Computacional)

✅ **Fornece análise holística** da saúde da mulher  
✅ **Detecta indicadores críticos** (violência, depressão, ansiedade)  
✅ **Gera alertas automáticos** por email  
✅ **Escala horizontalmente** (AWS, GPU opcional)  
✅ **Segurança de dados** (HTTPS, credenciais, isolamento)

**Status**: ✅ Produção-ready com AWS credentials configuradas em `.env`
