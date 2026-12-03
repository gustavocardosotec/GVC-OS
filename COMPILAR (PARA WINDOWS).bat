@echo off
setlocal EnableExtensions
chcp 65001 >nul
title GVC OS - Compilador
cd /d "%~dp0"
rem ============================================================
rem  COMPILAR.bat - compila o GVC OS (pasta BUILD) em uma ISO.
rem  Duplo clique.  Opcional: COMPILAR.bat manter  (reusa cache)
rem  Resultado: ISO\GVC-OS_v1.3.1_amd64.iso
rem ============================================================
set "ISO_NOME=GVC-OS_v1.3.1_amd64.iso"
set "MODO=%~1"
if /i "%MODO%"=="instalar" goto auto_admin

if not exist "%~dp0BUILD\build\build.sh" (
  echo [ERRO] Nao achei BUILD\build\build.sh ao lado deste arquivo.
  pause & exit /b 1
)

:detectar
set "DISTRO="
call :extrair PS "%TEMP%\gvc-distro.ps1"
for /f "delims=" %%D in ('powershell -NoProfile -ExecutionPolicy Bypass -File "%TEMP%\gvc-distro.ps1"') do set "DISTRO=%%D"
set WD=-d "%DISTRO%"
wsl %WD% -u root -- true >nul 2>&1
if "%errorlevel%"=="0" goto compilar
set "WD="
wsl -u root -- true >nul 2>&1
if "%errorlevel%"=="0" goto compilar
echo [DEBUG] DISTRO lido: [%DISTRO%]
pause
goto sem_distro

:sem_distro
cls
echo ============================================================
echo   Nenhuma distro Linux funcionando foi encontrada no WSL.
echo ============================================================
echo.
echo  1) Baixe UMA das distros abaixo:
echo       [1] Debian        https://aka.ms/wsl-debian-gnulinux
echo       [2] Ubuntu 24.04  https://aka.ms/wslubuntu2404
echo       [3] Ubuntu 22.04  https://aka.ms/wslubuntu2204
echo  2) De duplo clique no arquivo baixado e clique em Instalar.
echo  3) Abra a distro uma vez pelo menu Iniciar, crie um usuario e
echo     uma senha qualquer, e feche a janela.
echo  4) Volte aqui e escolha [T].
echo.
echo  [A] Tentar instalar o WSL + Debian automaticamente  admin
echo  [T] Ja instalei, tentar novamente
echo  [S] Sair
echo.
echo  Digite 1, 2 ou 3 para abrir o link no navegador.
choice /c 123ATS /n /m "Escolha: "
if errorlevel 6 exit /b 1
if errorlevel 5 goto detectar
if errorlevel 4 goto auto
if errorlevel 3 ( start "" "https://aka.ms/wslubuntu2204" & goto sem_distro )
if errorlevel 2 ( start "" "https://aka.ms/wslubuntu2404" & goto sem_distro )
start "" "https://aka.ms/wsl-debian-gnulinux"
goto sem_distro

:auto
net session >nul 2>&1
if errorlevel 1 (
  echo Pedindo permissao de administrador...
  powershell -NoProfile -Command "Start-Process -FilePath '%~f0' -ArgumentList 'instalar' -Verb RunAs -WorkingDirectory '%~dp0'"
  goto sem_distro
)
:auto_admin
echo Instalando WSL 2 + Debian. Pode demorar...
wsl --set-default-version 2 >nul 2>&1
wsl --install -d Debian --no-launch
echo.
echo Pronto. Reinicie o PC se o Windows pedir. Depois abra o Debian uma vez
echo pelo menu Iniciar, crie usuario/senha e rode COMPILAR.bat de novo.
pause & exit /b 0

:compilar
echo Usando WSL: [%DISTRO%]
powershell -NoProfile -Command "if((Get-PSDrive -Name $env:SystemDrive.Substring(0,1)).Free -lt 8GB){exit 1}"
if errorlevel 1 (
  echo [AVISO] Menos de 8 GB livres no disco do sistema. Se faltar espaco, o build falha.
  pause
)
if not exist "%~dp0ISO" mkdir "%~dp0ISO"
set "TMPSH=%TEMP%\gvc-os-build.sh"
call :extrair SH "%TMPSH%"
if errorlevel 1 ( echo [ERRO] Falha ao preparar o script. & pause & exit /b 1 )

for /f "delims=" %%P in ('wsl %WD% -u root -- wslpath -a "%~dp0BUILD"') do set "WSRC=%%P"
for /f "delims=" %%P in ('wsl %WD% -u root -- wslpath -a "%~dp0ISO"') do set "WISO=%%P"
for /f "delims=" %%P in ('wsl %WD% -u root -- wslpath -a "%TMPSH%"') do set "WSH=%%P"

set "EXTRA="
if /i "%MODO%"=="manter" set "EXTRA=manter"
wsl %WD% -u root -- bash "%WSH%" --src "%WSRC%" --dest "%WISO%" --nome "%ISO_NOME%" %EXTRA%
set "RC=%errorlevel%"
if "%RC%"=="3" goto resgatar
if not "%RC%"=="0" goto falhou
goto fim

:resgatar
echo.
echo Copia direta falhou. Copiando pelo Windows...
robocopy "\\wsl.localhost\%DISTRO%\var\tmp\gvc-os-resgate" "%~dp0ISO" "%ISO_NOME%" /J /R:3 /W:2 >nul
if not exist "\\wsl.localhost\%DISTRO%\var\tmp\gvc-os-resgate" robocopy "\\wsl$\%DISTRO%\var\tmp\gvc-os-resgate" "%~dp0ISO" "%ISO_NOME%" /J /R:3 /W:2 >nul
set "S1=" & set "S2="
for %%A in ("%~dp0ISO\%ISO_NOME%") do set "S2=%%~zA"
for %%A in ("\\wsl.localhost\%DISTRO%\var\tmp\gvc-os-resgate\%ISO_NOME%") do set "S1=%%~zA"
if "%S1%"=="" for %%A in ("\\wsl$\%DISTRO%\var\tmp\gvc-os-resgate\%ISO_NOME%") do set "S1=%%~zA"
if "%S1%"=="" goto falhou
if not "%S1%"=="%S2%" goto falhou
wsl %WD% -u root -- rm -rf /var/tmp/gvc-os-resgate
goto fim

:falhou
echo.
echo [ERRO] A compilacao falhou. Veja ISO\compilacao.log e as mensagens acima.
echo Dicas: precisa de internet e ~8 GB livres; virtualizacao ativa na BIOS.
pause & exit /b 1

:fim
echo.
echo PRONTO: %~dp0ISO\%ISO_NOME%
start "" explorer "%~dp0ISO"
pause
exit /b 0

:extrair
rem %1 = PS ou SH   %2 = arquivo de saida (le as secoes no fim deste .bat)
powershell -NoProfile -Command "$t=[IO.File]::ReadAllText('%~f0'); $a='#__PS_'+'INICIO__'; $b='#__SH_'+'INICIO__'; $i=$t.LastIndexOf($a); $j=$t.LastIndexOf($b); if('%~1' -eq 'PS'){$s=$t.Substring($i+$a.Length,$j-$i-$a.Length)}else{$s=$t.Substring($j+$b.Length)}; $s=($s.TrimStart() -replace \"`r`n\",\"`n\"); [IO.File]::WriteAllText('%~2',$s,(New-Object Text.UTF8Encoding $false))"
exit /b %errorlevel%

#__PS_INICIO__
$l = @(wsl.exe -l -q 2>$null | ForEach-Object { ($_ -replace '[^\x20-\x7E]','').Trim() } | Where-Object { $_ -and $_ -notmatch 'docker|rancher' })
$d = $l | Where-Object { $_ -match '^Debian' } | Select-Object -First 1
if (-not $d) { $d = $l | Where-Object { $_ -match '^Ubuntu' } | Select-Object -First 1 }
if (-not $d) { $d = $l | Select-Object -First 1 }
if ($d) { Write-Output $d }
#__SH_INICIO__
#!/usr/bin/env bash
# =====================================================================
#  COMPILAR.sh - compila o GVC OS (pasta BUILD) em uma ISO.
#  Linux (Debian/Ubuntu preferido; Fedora, Arch, openSUSE em melhor esforco)
#  ou dentro do WSL (chamado pelo COMPILAR.bat).
#  Uso:  bash COMPILAR.sh [manter] [--sem-deps]
#    manter     reaproveita cache e nao apaga a pasta temporaria
#    --sem-deps nao instala pacotes (use se ja tem tudo)
#  Resultado: ISO/GVC-OS_v1.3.1_amd64.iso (+ .sha256 e compilacao.log)
# =====================================================================
set -Eeuo pipefail

ORIG_ARGS=("$@")
AQUI="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
SRC=""; DEST="$AQUI/ISO"; NOME="GVC-OS_v1.3.1_amd64.iso"; MANTER=0; DEPS=1
while [ $# -gt 0 ]; do
  case "$1" in
    --src) SRC="$2"; shift 2;;
    --dest) DEST="$2"; shift 2;;
    --nome) NOME="$2"; shift 2;;
    manter|--manter|rapido) MANTER=1; shift;;
    --sem-deps) DEPS=0; shift;;
    *) shift;;
  esac
done
if [ -z "$SRC" ]; then
  SRC="$(find "$AQUI" -maxdepth 1 -type d -iname build | head -n1 || true)"
fi
[ -n "$SRC" ] && [ -f "$SRC/build/build.sh" ] || { echo "[ERRO] Nao achei BUILD/build/build.sh (procurei em: ${SRC:-$AQUI})"; exit 1; }

# --- precisa de root ---------------------------------------------------
if [ "$(id -u)" -ne 0 ]; then
  command -v sudo >/dev/null 2>&1 || { echo "[ERRO] Rode como root (su -c 'bash $0')."; exit 1; }
  exec sudo -E bash "$0" "${ORIG_ARGS[@]}"
fi

mkdir -p "$DEST"
exec > >(tee -a "$DEST/compilacao.log") 2>&1
echo "=== GVC OS build $(date '+%F %T') ==="

W=""; KEEP_ISO=0
RESGATE=/var/tmp/gvc-os-resgate

desmontar_tudo() {
  [ -n "$W" ] || return 0
  awk -v w="$W" 'index($2,w)==1 {print $2}' /proc/mounts | sort -r | while read -r m; do
    umount -lf "$m" 2>/dev/null || true
  done
}
limpar() {
  local rc=$?
  desmontar_tudo
  if [ -n "$W" ] && [ -d "$W" ] && [ "$MANTER" -eq 0 ]; then
    if awk -v w="$W" 'index($2,w)==1 {f=1} END{exit !f}' /proc/mounts; then
      echo "[AVISO] Ainda ha montagens em $W; NAO apaguei. Reinicie e apague manualmente."
    else
      echo "==> Apagando pasta temporaria ($W)"
      rm -rf --one-file-system "$W" || true
    fi
  fi
  exit $rc
}
trap limpar EXIT
trap 'echo "[ERRO] linha $LINENO: $BASH_COMMAND"' ERR

# --- checagens ---------------------------------------------------------
[ "$(uname -m)" = "x86_64" ] || { echo "[ERRO] Precisa de um PC x86_64 (amd64). Este e $(uname -m)."; exit 1; }
if [ -z "${GVC_SEM_CHECAGEM_REDE:-}" ]; then
  if command -v curl >/dev/null; then curl -fsI --max-time 20 http://deb.debian.org/debian/ >/dev/null 2>&1
  else getent hosts deb.debian.org >/dev/null 2>&1; fi || { echo "[ERRO] Sem internet (deb.debian.org inacessivel)."; exit 1; }
fi

NEED_KB=$((8*1024*1024))
if [ "$MANTER" -eq 1 ] && [ -d /var/tmp/gvc-os-build ]; then
  W=/var/tmp/gvc-os-build
else
  for c in /var/tmp/gvc-os-build "${HOME:-/root}/.gvc-os-build" /tmp/gvc-os-build; do
    mkdir -p "$(dirname "$c")"
    free=$(df -Pk "$(dirname "$c")" | awk 'NR==2{print $4}')
    if [ "${free:-0}" -ge "$NEED_KB" ]; then W="$c"; break; fi
  done
fi
[ -n "$W" ] || { echo "[ERRO] Precisa de ~8 GB livres em /var/tmp, HOME ou /tmp."; exit 1; }
mkdir -p "$W"
echo "==> Pasta temporaria: $W"

# --- dependencias ------------------------------------------------------
instalar_deps() {
  export DEBIAN_FRONTEND=noninteractive
  if command -v apt-get >/dev/null; then
    apt-get update -y || true
    apt-get install -y debootstrap squashfs-tools xorriso grub-common grub-pc-bin \
      grub-efi-amd64-bin mtools imagemagick ca-certificates curl xz-utils binutils
    apt-get install -y debian-archive-keyring || true
  elif command -v dnf >/dev/null; then
    dnf install -y debootstrap squashfs-tools xorriso grub2-tools-extra grub2-pc-modules \
      grub2-efi-x64-modules mtools ImageMagick ca-certificates curl xz binutils dpkg || true
  elif command -v pacman >/dev/null; then
    pacman -Sy --noconfirm --needed squashfs-tools libisoburn grub mtools imagemagick curl xz binutils dpkg || true
  elif command -v zypper >/dev/null; then
    zypper -n install debootstrap squashfs xorriso grub2 grub2-i386-pc grub2-x86_64-efi \
      mtools ImageMagick ca-certificates curl xz binutils || true
  else
    echo "[ERRO] Gerenciador de pacotes desconhecido. Use Debian/Ubuntu ou instale manualmente:"
    echo "       debootstrap squashfs-tools xorriso grub (pc+efi) mtools imagemagick"
    exit 1
  fi
}
baixar_deb_extrair() {  # $1=nome do pacote  $2=destino
  local pool="http://deb.debian.org/debian/pool/main/${1:0:1}/$1/" f
  f="$(curl -fsSL "$pool" | grep -o "${1}_[0-9][^\"]*_all\.deb" | sort -uV | tail -n1)"
  [ -n "$f" ] || return 1
  mkdir -p "$2/dl" && ( cd "$2/dl" && curl -fsSLO "$pool$f" && ar x "$f" && tar -xf data.tar.* -C "$2" )
}
preparar_ferramentas() {
  local T="$W/tools"; mkdir -p "$T/bin"
  for par in grub2-mkrescue:grub-mkrescue; do   # Fedora/openSUSE
    command -v "${par%%:*}" >/dev/null && ! command -v "${par##*:}" >/dev/null && ln -sf "$(command -v "${par%%:*}")" "$T/bin/${par##*:}"
  done
  if ! command -v debootstrap >/dev/null; then
    echo "==> debootstrap nao esta nos repositorios: baixando do Debian"
    baixar_deb_extrair debootstrap "$T/dbs" || { echo "[ERRO] Nao consegui obter o debootstrap."; exit 1; }
    local opts=""
    if [ ! -f /usr/share/keyrings/debian-archive-keyring.gpg ]; then
      baixar_deb_extrair debian-archive-keyring "$T/key" && opts="--keyring=$T/key/usr/share/keyrings/debian-archive-keyring.gpg"
    fi
    printf '#!/bin/sh\nexport DEBOOTSTRAP_DIR="%s/usr/share/debootstrap"\nexec "%s/usr/sbin/debootstrap" %s "$@"\n' \
      "$T/dbs" "$T/dbs" "$opts" > "$T/bin/debootstrap"
    chmod +x "$T/bin/debootstrap"
  fi
  export PATH="$T/bin:$PATH"
}
if [ "$DEPS" -eq 1 ]; then echo "==> Instalando dependencias"; instalar_deps; fi
preparar_ferramentas
for c in debootstrap mksquashfs xorriso grub-mkrescue mtools; do
  command -v "$c" >/dev/null || { echo "[ERRO] Falta o comando '$c'."; exit 1; }
done

# --- copia do projeto para disco Linux ---------------------------------
echo "==> Copiando BUILD para $W/BUILD"
mkdir -p "$W/BUILD"
find "$W/BUILD" -mindepth 1 -maxdepth 1 ! -name work ! -name out -exec rm -rf {} +
tar -C "$SRC" --exclude=./work --exclude=./out -cf - . | tar -C "$W/BUILD" -xf -
cd "$W/BUILD"
grep -rIl $'\r' . 2>/dev/null | xargs -r sed -i 's/\r$//' || true
find . -type f -not -path './work/*' -not -path './out/*' | while read -r f; do
  [ "$(head -c2 "$f" 2>/dev/null)" = '#!' ] && chmod +x "$f" || true
done

# --- compilacao --------------------------------------------------------
FLAGS=(); [ "$MANTER" -eq 1 ] || FLAGS+=(--clean)
echo "==> Compilando"
bash build/build.sh "${FLAGS[@]}"
ISO="$(ls -t out/*.iso 2>/dev/null | head -n1 || true)"
[ -n "$ISO" ] || { echo "[ERRO] A ISO nao foi gerada."; exit 1; }
ISO="$W/BUILD/$ISO"
HASH="$(sha256sum "$ISO" | cut -d' ' -f1)"

# --- copia segura para o destino ---------------------------------------
soltar_cache() { sync; echo 3 > /proc/sys/vm/drop_caches 2>/dev/null || true; }
copiar() {  # tenta varios metodos; confere byte a byte
  local tmp="$DEST/.$NOME.parcial" t m
  for t in 1 2 3; do
    for m in direto dsync cp; do
      rm -f "$tmp"; soltar_cache
      case $m in
        direto) dd if="$ISO" of="$tmp" bs=4M oflag=direct status=none 2>/dev/null ;;
        dsync)  dd if="$ISO" of="$tmp" bs=1M oflag=dsync status=none 2>/dev/null ;;
        cp)     cp -f "$ISO" "$tmp" 2>/dev/null ;;
      esac && cmp -s "$ISO" "$tmp" && { mv -f "$tmp" "$DEST/$NOME"; return 0; }
      echo "   (tentativa $t, metodo $m falhou)"
    done
  done
  rm -f "$tmp"; return 1
}
echo "==> Copiando ISO para $DEST/$NOME"
if copiar; then
  echo "$HASH  $NOME" > "$DEST/$NOME.sha256"
  echo "==> OK: $DEST/$NOME"
else
  mkdir -p "$RESGATE"; mv -f "$ISO" "$RESGATE/$NOME"; KEEP_ISO=1
  echo "[AVISO] Nao consegui gravar em $DEST. ISO guardada em $RESGATE/$NOME"
  exit 3
fi