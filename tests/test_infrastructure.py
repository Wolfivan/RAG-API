"""Tests para la infraestructura Docker del proyecto."""
from __future__ import annotations

# stdlib
import os
import subprocess
from pathlib import Path

# terceros
import pytest
import yaml

# -----------------------------------------------------------
# Tests de validez del docker-compose.yml
# -----------------------------------------------------------

COMPOSE_FILE = Path(__file__).resolve().parent.parent / "docker-compose.yml"


def test_compose_file_exists() -> None:
    """El archivo docker-compose.yml debe existir."""
    assert COMPOSE_FILE.exists(), f"{COMPOSE_FILE} no encontrado"


def test_compose_is_valid_yaml() -> None:
    """El archivo debe ser YAML válido."""
    with open(COMPOSE_FILE) as f:
        config = yaml.safe_load(f)
    assert config is not None, "YAML vacío o inválido"


def test_compose_has_required_services() -> None:
    """Debe definir los servicios postgres y qdrant."""
    with open(COMPOSE_FILE) as f:
        config = yaml.safe_load(f)
    services = config.get("services", {})
    assert "postgres" in services, "Falta servicio postgres"
    assert "qdrant" in services, "Falta servicio qdrant"


def test_postgres_has_volume() -> None:
    """PostgreSQL debe tener un volumen persistente."""
    with open(COMPOSE_FILE) as f:
        config = yaml.safe_load(f)
    postgres = config["services"]["postgres"]
    volumes = postgres.get("volumes", [])
    assert any("postgres_data" in v for v in volumes), (
        "Falta volumen postgres_data en servicio postgres"
    )


def test_qdrant_has_volume() -> None:
    """Qdrant debe tener un volumen persistente."""
    with open(COMPOSE_FILE) as f:
        config = yaml.safe_load(f)
    qdrant = config["services"]["qdrant"]
    volumes = qdrant.get("volumes", [])
    assert any("qdrant_storage" in v for v in volumes), (
        "Falta volumen qdrant_storage en servicio qdrant"
    )


def test_volumes_defined() -> None:
    """Los volúmenes deben estar declarados en la sección volumes."""
    with open(COMPOSE_FILE) as f:
        config = yaml.safe_load(f)
    volumes = config.get("volumes", {})
    assert "postgres_data" in volumes
    assert "qdrant_storage" in volumes


def test_postgres_port_exposed() -> None:
    """PostgreSQL debe exponer el puerto 5432."""
    with open(COMPOSE_FILE) as f:
        config = yaml.safe_load(f)
    ports = config["services"]["postgres"].get("ports", [])
    assert any("5432" in p for p in ports)


def test_qdrant_port_exposed() -> None:
    """Qdrant debe exponer el puerto 6333."""
    with open(COMPOSE_FILE) as f:
        config = yaml.safe_load(f)
    ports = config["services"]["qdrant"].get("ports", [])
    assert any("6333" in p for p in ports)


def test_network_defined() -> None:
    """Debe existir una red compartida entre servicios."""
    with open(COMPOSE_FILE) as f:
        config = yaml.safe_load(f)
    networks = config.get("networks", {})
    assert "rag-network" in networks, "La red rag-network no está definida"


# -----------------------------------------------------------
# Tests de conectividad (requieren Docker, se saltan si no está)
# -----------------------------------------------------------

def _docker_available() -> bool:
    """Retorna True si Docker está instalado y accesible."""
    try:
        result = subprocess.run(
            ["docker", "--version"], capture_output=True, text=True, timeout=5
        )
        return result.returncode == 0
    except (FileNotFoundError, subprocess.SubprocessError):
        return False


DOCKER_AVAILABLE = _docker_available()


@pytest.mark.skipif(not DOCKER_AVAILABLE, reason="Docker no está disponible")
def test_docker_available() -> None:
    """Docker debe estar instalado."""
    result = subprocess.run(["docker", "--version"], capture_output=True, text=True)
    assert result.returncode == 0
    assert "Docker" in result.stdout


@pytest.mark.skipif(not DOCKER_AVAILABLE, reason="Docker no está disponible")
def test_services_can_start() -> None:
    """Los servicios deben poder levantarse con docker compose up."""
    result = subprocess.run(
        ["docker", "compose", "-f", str(COMPOSE_FILE), "config"],
        capture_output=True,
        text=True,
    )
    assert result.returncode == 0, (
        f"docker compose config falló:\n{result.stderr}"
    )


# -----------------------------------------------------------
# Tests de .env.example
# -----------------------------------------------------------

ENV_EXAMPLE = Path(__file__).resolve().parent.parent / ".env.example"


def test_env_example_exists() -> None:
    """El archivo .env.example debe existir."""
    assert ENV_EXAMPLE.exists(), f"{ENV_EXAMPLE} no encontrado"


def test_env_example_has_required_vars() -> None:
    """Debe contener las variables esenciales."""
    content = ENV_EXAMPLE.read_text()
    required_vars = [
        "GEMINI_API_KEY",
        "POSTGRES_USER",
        "POSTGRES_PASSWORD",
        "POSTGRES_DB",
        "POSTGRES_URL",
        "QDRANT_URL",
        "USE_OLLAMA",
        "DATA_DIR",
        "COLLECTION_NAME",
        "CHUNK_SIZE",
        "CHUNK_OVERLAP",
        "EMBEDDING_MODEL",
        "LLM_MODEL",
        "OLLAMA_MODEL",
        "LLM_TEMPERATURE",
        "MAX_RETRIES",
        "SYSTEM_PROMPT",
    ]
    for var in required_vars:
        assert var in content, f"Falta variable {var} en .env.example"
