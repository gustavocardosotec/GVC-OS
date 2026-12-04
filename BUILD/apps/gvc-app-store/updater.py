"""Cliente de atualização: aceita somente manifestos HTTPS assinados e pacotes verificados."""
import base64
import hashlib
import json
import os
import re
import shutil
import subprocess
import time
import urllib.request
from pathlib import Path
import sys
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from gvc_version import get_version, user_agent


PUBLIC_KEY_B64 = ""  # Claude conecta aqui a chave pública oficial da publicação.
CONFIG_FILE = Path.home() / ".local/share/gvc-os/gvc-app-store/config.json"
MAX_MANIFEST_SIZE = 1024 * 1024
MAX_UPDATE_SIZE = 4 * 1024 * 1024 * 1024


def installed_version():
    return get_version()

def version_key(value):
    parts = re.findall(r"\d+", str(value))
    if not parts:
        raise ValueError("A versão do manifesto não é válida.")
    return tuple(int(part) for part in parts)


def require_https(url):
    if not isinstance(url, str) or not url.startswith("https://"):
        raise ValueError("A origem da atualização precisa usar HTTPS.")


def verify_manifest(manifest):
    if not isinstance(manifest, dict):
        raise ValueError("O manifesto não tem o formato esperado.")
    if not PUBLIC_KEY_B64:
        raise ValueError("A chave pública de publicação ainda não foi conectada.")
    signature_text = manifest.get("signature")
    if not isinstance(signature_text, str):
        raise ValueError("O manifesto não tem assinatura.")
    try:
        from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey
        key = Ed25519PublicKey.from_public_bytes(base64.b64decode(PUBLIC_KEY_B64, validate=True))
        signature = base64.b64decode(signature_text, validate=True)
        payload = {key: value for key, value in manifest.items() if key != "signature"}
        canonical = json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")
        key.verify(signature, canonical)
    except Exception as exc:
        raise ValueError("A assinatura do manifesto não é válida.") from exc
    artifact = manifest.get("artifact")
    if artifact is not None:
        if not isinstance(artifact, dict):
            raise ValueError("O pacote da atualização não é válido.")
        require_https(artifact.get("url"))
        digest = artifact.get("sha256", "")
        if not re.fullmatch(r"[0-9a-fA-F]{64}", digest):
            raise ValueError("O pacote não informa um hash SHA-256 válido.")
        size = artifact.get("size")
        if size is not None and (not isinstance(size, int) or size < 0 or size > MAX_UPDATE_SIZE):
            raise ValueError("O tamanho informado para o pacote não é válido.")
    version_key(manifest.get("version", ""))
    return manifest


def fetch_manifest(url):
    require_https(url)
    request = urllib.request.Request(url, headers={"User-Agent": user_agent("GVC-OS-Updater"), "Accept": "application/json"})
    with urllib.request.urlopen(request, timeout=12) as response:
        require_https(response.geturl())
        raw = response.read(MAX_MANIFEST_SIZE + 1)
    if len(raw) > MAX_MANIFEST_SIZE:
        raise ValueError("O manifesto ultrapassa o tamanho permitido.")
    return verify_manifest(json.loads(raw.decode("utf-8")))


def download_artifact(manifest, progress=None):
    artifact = manifest.get("artifact") or {}
    if artifact.get("type") != "deb":
        raise ValueError("A publicação ainda não disponibiliza um pacote de atualização do sistema compatível.")
    require_https(artifact.get("url"))
    expected_size = artifact.get("size")
    version = re.sub(r"[^0-9A-Za-z._-]", "-", str(manifest.get("version", "versao")))
    downloads = Path.home() / "Downloads"
    downloads.mkdir(parents=True, exist_ok=True)
    target = downloads / f"GVC-OS-update-{version}.deb"
    temporary = target.with_suffix(target.suffix + ".part")
    request = urllib.request.Request(artifact["url"], headers={"User-Agent": user_agent("GVC-OS-Updater")})
    digest = hashlib.sha256()
    total = 0
    try:
        with urllib.request.urlopen(request, timeout=30) as response, open(temporary, "wb") as output:
            require_https(response.geturl())
            while True:
                chunk = response.read(1024 * 1024)
                if not chunk:
                    break
                total += len(chunk)
                if total > MAX_UPDATE_SIZE or (expected_size is not None and total > expected_size):
                    raise ValueError("O download excedeu o tamanho informado.")
                digest.update(chunk)
                output.write(chunk)
                if progress:
                    progress(total, expected_size)
        if expected_size is not None and total != expected_size:
            raise ValueError("O tamanho do download não corresponde ao manifesto.")
        if digest.hexdigest().casefold() != artifact["sha256"].casefold():
            raise ValueError("A verificação SHA-256 do pacote falhou.")
        os.replace(temporary, target)
        return target
    except Exception:
        try:
            temporary.unlink()
        except OSError:
            pass
        raise


def install_deb(path):
    if not shutil.which("pkexec") or not shutil.which("apt-get"):
        raise RuntimeError("A instalação automática segura não está disponível neste sistema.")
    return subprocess.run(["pkexec", "apt-get", "install", "-y", str(path)],
                          capture_output=True, text=True, timeout=1800, check=False)


def notify(title, message):
    if shutil.which("notify-send"):
        subprocess.Popen(["notify-send", title, message], stdout=subprocess.DEVNULL,
                         stderr=subprocess.DEVNULL, start_new_session=True)


def load_update_config():
    try:
        data=json.loads(CONFIG_FILE.read_text(encoding="utf-8"))
        return data if isinstance(data,dict) else {}
    except (OSError,ValueError):
        return {}


def save_update_config(data):
    CONFIG_FILE.parent.mkdir(parents=True,exist_ok=True)
    temporary=CONFIG_FILE.with_suffix(".tmp")
    temporary.write_text(json.dumps(data,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
    os.replace(temporary,CONFIG_FILE)


def update_monitor():
    """Monitor silencioso iniciado no autostart; avisa apenas quando há versão assinada nova."""
    while True:
        config=load_update_config()
        url=config.get("update_url","")
        try:
            interval=int(config.get("check_interval_hours",12))
        except (TypeError,ValueError):
            interval=12
        interval=max(1,min(168,interval))
        if url:
            try:
                manifest=fetch_manifest(url)
                latest=str(manifest.get("version",""))
                current=installed_version()
                if version_key(latest)>version_key(current) and config.get("last_notified_version")!=latest:
                    notify("Atualização do GVC OS disponível",f"A versão {latest} está disponível. Abra a GVC App Store para revisar a atualização.")
                    config["last_notified_version"]=latest
                    save_update_config(config)
            except Exception as exc:
                print(f"gvc-updater: verificação não concluída: {exc}",file=__import__("sys").stderr,flush=True)
        time.sleep(interval*3600)
