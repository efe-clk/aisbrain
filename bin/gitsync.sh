#!/bin/sh
# Kasayı belirli aralıklarla aisbrain-notes deposuna gönderir.
# GIT_SSH_KEY yoksa yalnız yerel git kaydı tutar.
set -u
KASA="${AISBRAIN_KASA:-/kasa}"
DURUM="${AISBRAIN_DURUM:-/durum}"
ARALIK="${GIT_SYNC_ARALIK:-60}"
UZAK="${GIT_SYNC_UZAK:-git@github.com:hexionis/aisbrain-notes.git}"
DAL="${GIT_SYNC_DAL:-main}"

log() { echo "[git-sync $(date '+%F %T')] $*"; }

anahtar_hazirla() {
  mkdir -p "$DURUM/ssh" && chmod 700 "$DURUM/ssh"
  if [ -n "${GIT_SSH_KEY:-}" ]; then
    # Dışarıdan verilen anahtar (isteğe bağlı)
    printf '%s\n' "$GIT_SSH_KEY" | tr -d '\r' > "$DURUM/ssh/id"
    chmod 600 "$DURUM/ssh/id"
    ssh-keygen -y -f "$DURUM/ssh/id" > "$DURUM/ssh/id.pub" 2>/dev/null || true
  elif [ ! -f "$DURUM/ssh/id" ]; then
    # Anahtar konteynerin içinde üretilir, hiçbir yere kopyalanmaz.
    ssh-keygen -q -t ed25519 -N "" -C "aisbrain-gitsync" -f "$DURUM/ssh/id"
    log "yeni deploy anahtarı üretildi"
  fi
  log "aisbrain-notes deposuna yazma izniyle eklenecek açık anahtar: $(cat "$DURUM/ssh/id.pub")"
  # GitHub'ın yayımladığı SSH ana makine anahtarları (ed25519, ecdsa, rsa)
  cat > "$DURUM/ssh/known_hosts" <<'KH'
github.com ssh-ed25519 AAAAC3NzaC1lZDI1NTE5AAAAIOMqqnkVzrm0SdG6UOoqKLsabgH5C9okWi0dh2l9GKJl
github.com ecdsa-sha2-nistp256 AAAAE2VjZHNhLXNoYTItbmlzdHAyNTYAAAAIbmlzdHAyNTYAAABBBEmKSENjQEezOmxkZMy7opKgwFB9nkt5YRrYMjNuG5N87uRgg6CLrbo5wAdT/y6v0mKV0U2w0WZ2YB/++Tpockg=
github.com ssh-rsa AAAAB3NzaC1yc2EAAAADAQABAAABgQCj7ndNxQowgcQnjshcLrqPEiiphnt+VTTvDP6mHBL9j1aNUkY4Ue1gvwnGLVlOhGeYrnZaMgRK6+PKCUXaDbC7qtbW8gIkhL7aGCsOr/C56SJMy/BCZfxd1nWzAOxSDPgVsmerOBYfNqltV9/hWCqBywINIR+5dIg6JTJ72pcEpEjcYgXkE2YEFXV1JHnsKgbLWNlhScqb2UmyRkQyytRLtL+38TGxkxCflmO+5Z8CSSNY7GidjMIZ7Q4zMjA2n1nGrlTDkzwDCsw+wqFPGQA179cnfGWOWRVruj16z6XyvxvjJwbz0wQZ75XK5tKSb7FNyeIEs4TT4jk+S4dhPeAUC5y+bDYirYgM4GC7uEnztnZyaVWQ7B381AK4Qdrwt51ZqExKbQpTUNn+EjqoTwvqNj4kqx5QUCI0ThS/YkOxJCXmPUWZbhjpCg56i+2aB6CmK2JGhn57K5mj0MNdBXA4/WnwH6XoPWJzK5Nyu2zB3nAZp+S5hpQs+p1vN1/wsjk=
KH
  export GIT_SSH_COMMAND="ssh -i $DURUM/ssh/id -o UserKnownHostsFile=$DURUM/ssh/known_hosts -o StrictHostKeyChecking=yes -o IdentitiesOnly=yes"
  return 0
}

log "kasanın kurulmasını bekliyorum"
until [ -f "$KASA/beyin.py" ]; do sleep 10; done

cd "$KASA" || exit 1
git config --global --add safe.directory "$KASA"
if [ ! -d .git ]; then
  git init -q -b "$DAL"
  log "kasada git deposu oluşturuldu"
fi
git config user.name "${GIT_SYNC_AD:-aisbrain}"
git config user.email "${GIT_SYNC_EPOSTA:-aisbrain@romlab.dev}"
git remote get-url origin >/dev/null 2>&1 || git remote add origin "$UZAK"
git remote set-url origin "$UZAK"

ANAHTAR=0
anahtar_hazirla && ANAHTAR=1

while true; do
  (
    flock -x 9
    git add -A
    if ! git diff --cached --quiet; then
      git commit -q -m "kasa: $(date '+%F %T')" && log "değişiklikler kaydedildi"
    fi
  ) 9>"$DURUM/aisbrain-yazma.lock"
  # Yalnızca gönderilmemiş kayıt varsa GitHub'a bağlanılır.
  if [ "$ANAHTAR" = 1 ] && git rev-parse -q --verify HEAD >/dev/null \
     && [ "$(git rev-parse HEAD)" != "$(git rev-parse -q --verify "refs/remotes/origin/$DAL" 2>/dev/null)" ]; then
    if git push -q origin "HEAD:$DAL" 2>/tmp/push.err; then
      git update-ref "refs/remotes/origin/$DAL" HEAD
      log "aisbrain-notes deposuna gönderildi"
    else
      log "gönderim başarısız: $(tail -c 400 /tmp/push.err)"
    fi
  fi
  sleep "$ARALIK"
done
