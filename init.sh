#!/usr/bin/env bash
# init.sh — Verificación e inicialización del entorno
#
# Este script lo ejecuta el agente al COMENZAR una sesión y antes de
# declarar cualquier tarea como `done`. Si falla, la sesión no debe avanzar.
#
# Salida esperada: códigos de salida claros y bloques marcados con [OK]/[FAIL].

# set -e: Detiene la ejecución si un comando falla
# set -o pipefail: Devuelve el error si una tubería falla
set -eo pipefail

GREEN='\033[0;32m'
BLUE='\033[0;34m'
YELLOW='\033[1;33m'
RED='\033[0;31m'
NC='\033[0m'

echo -e "${BLUE}===============================================${NC}"
echo -e "${BLUE}   Configurando Entorno: AI Support RAG        ${NC}"
echo -e "${BLUE}===============================================${NC}"

# Función para manejar errores inesperados
trap 'echo -e "${RED}[FAIL] Error detectado en la línea $LINENO. Abortando...${NC}"; exit 1' ERR

# 1. Verificación de Requisitos
echo -e "${GREEN}[1/5] Verificando requisitos...${NC}"

# Detectar Docker (docker-compose v1 o docker compose v2)
DOCKER_COMPOSE=""
if command -v docker-compose >/dev/null 2>&1; then
    DOCKER_COMPOSE="docker-compose"
elif docker compose version >/dev/null 2>&1; then
    DOCKER_COMPOSE="docker compose"
else
    echo -e "${RED}[FAIL] Docker Compose no instalado. Instala Docker Desktop o docker-compose.${NC}"
    exit 1
fi
echo -e "${GREEN}[OK] Docker Compose encontrado: ${DOCKER_COMPOSE}${NC}"

# 2. Verificar archivos de configuración
echo -e "${GREEN}[2/5] Verificando archivos de configuración...${NC}"
if [ ! -f .env.example ]; then
    echo -e "${RED}[FAIL] Falta .env.example. Ejecuta 'touch .env.example' o restaura el archivo.${NC}"
    exit 1
fi
echo -e "${GREEN}[OK] .env.example encontrado${NC}"

# 3. Configuración de Entorno
echo -e "${GREEN}[3/5] Validando archivo .env...${NC}"
if [ ! -f .env ]; then
    cp .env.example .env 2>/dev/null
    echo -e "${YELLOW}[WARN] Archivo .env creado desde .env.example. ¡Recuerda editar las credenciales!${NC}"
else
    echo -e "${GREEN}[OK] .env existente${NC}"
fi

# 4. Orquestación de Contenedores
echo -e "${GREEN}[4/5] Desplegando infraestructura (Docker)...${NC}"
${DOCKER_COMPOSE} up -d --build

# 5. Entorno Python (Opcional pero recomendado para VS Code/IntelliJ)
echo -e "${GREEN}[5/5] Preparando entorno virtual local...${NC}"
# Detectar SO para rutas de activación de virtualenv
if [[ "$(uname -s)" =~ ^(MINGW|MSYS|CYGWIN) ]]; then
    ACTIVATE_SCRIPT="venv/Scripts/activate"
else
    ACTIVATE_SCRIPT="venv/bin/activate"
fi

if [ ! -d "venv" ]; then
    python -m venv venv
    # shellcheck source=/dev/null
    source "$ACTIVATE_SCRIPT"
    pip install --upgrade pip
    if [ -f requirements.txt ]; then
        pip install -r requirements.txt
    fi
    if [ -f requirements-dev.txt ]; then
        pip install -r requirements-dev.txt
    fi
    echo -e "${GREEN}[OK] Entorno virtual creado${NC}"
else
    echo -e "${GREEN}[OK] Entorno virtual ya existe${NC}"
fi

echo -e "${BLUE}===============================================${NC}"
echo -e "${GREEN}   ✓ Inicialización completada con éxito       ${NC}"
echo -e "${BLUE}===============================================${NC}"

# El estándar de oro: terminamos con éxito
exit 0
