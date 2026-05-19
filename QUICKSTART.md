# 🚀 Quick Start - Pipeline de Análise de Saúde

## Instalação Rápida (5 minutos)

### 1. Preparar Variáveis de Ambiente

```bash
# Copiar arquivo de exemplo
cp .env.example .env

# Editar .env com suas credenciais AWS
```

**Valores necessários no `.env`:**
```
AWS_REGION=us-east-1
AWS_ACCESS_KEY_ID=sua_chave_aqui
AWS_SECRET_ACCESS_KEY=sua_secret_aqui
S3_BUCKET_FOR_UPLOAD=seu-bucket-s3
AWS_COMPREHEND_ROLE_ARN=arn:aws:iam::ID:role/ComprehendRole
```

### 2. Instalar Dependências

```bash
pip install -r requirements.txt
```

## Uso Prático

### Cenário 1: Transcrever um único áudio

```bash
python audio/main_pipeline.py \
  --mode single \
  --audio-file "sample_data/SaudeMulherAudio/seu_audio.mp3"
```

## Entendendo os Resultados

### Sentimentos
- **POSITIVE**: Sentimento positivo detectado
- **NEGATIVE**: Sentimento negativo detectado  
- **NEUTRAL**: Sem sentimento predominante
- **MIXED**: Sentimentos mistos

### Níveis de Risco
- 🟢 **LOW**: Sem indicadores críticos, sentimento positivo
- 🟡 **MEDIUM**: Alguns indicadores presentes
- 🟠 **HIGH**: Múltiplos indicadores, sentimento negativo
- 🔴 **CRITICAL**: Indicadores críticos (violência, depressão severa)

### Indicadores Detectados
- **depression**: Palavras-chave de depressão
- **anxiety**: Indicadores de ansiedade
- **violence**: Palavras-chave de violência
- **pain**: Menção de dores
- **stress**: Indicadores de estresse
- **postpartum_issues**: Problemas pós-parto
- **menopause**: Sintomas de menopausa
