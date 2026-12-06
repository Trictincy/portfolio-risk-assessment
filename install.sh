#!/usr/bin/env bash
# portfolio-risk-assessment 安装脚本
# 用法:
#   bash install.sh                     # 装本技能 + 上游依赖
#   bash install.sh --only-risk         # 只装本技能
#   bash install.sh --force             # 覆盖已存在目录
#   WORKBUDDY_SKILLS_DIR=... bash install.sh
set -euo pipefail

OWNER="Trictincy"
RISK_REPO="portfolio-risk-assessment"
RISK_DIR="portfolio-risk-assessment"
UP_REPO="portfolio_insight"
UP_DIR="ibkr-portfolio-insight"
SKILLS_DIR="${WORKBUDDY_SKILLS_DIR:-$HOME/.workbuddy/skills}"

ONLY_RISK=0
FORCE=0
for arg in "$@"; do
  case "$arg" in
    --only-risk) ONLY_RISK=1 ;;
    --force) FORCE=1 ;;
    -h|--help)
      sed -n '2,7p' "$0" | sed 's/^# \{0,1\}//'
      exit 0 ;;
    *)
      echo "未知参数: $arg" >&2
      exit 2 ;;
  esac
done

say() { printf '%s\n' "$*"; }
die() { printf '错误: %s\n' "$*" >&2; exit 1; }

command -v curl >/dev/null 2>&1 || die "需要 curl"
command -v tar  >/dev/null 2>&1 || die "需要 tar"
command -v python3 >/dev/null 2>&1 || say "提示: 未找到 python3，运行本技能需要 Python 3.9+"

mkdir -p "$SKILLS_DIR"

# install_repo <repo_name> <target_dir>
install_repo() {
  local repo="$1" target="$2"
  local dest="$SKILLS_DIR/$target"
  local tmp
  tmp="$(mktemp -d)"

  if [ -e "$dest" ] && [ "$FORCE" -eq 0 ]; then
    say "跳过 ${target}：已存在（加 --force 覆盖）"
    rm -rf "$tmp"
    return 0
  fi

  say "下载 ${OWNER}/${repo} ..."
  curl -fsSL "https://github.com/${OWNER}/${repo}/archive/refs/heads/main.tar.gz" \
    -o "$tmp/src.tar.gz" || die "下载失败，检查网络或仓库地址"
  tar xzf "$tmp/src.tar.gz" -C "$tmp" || die "解压失败"

  local extracted="$tmp/${repo}-main"
  [ -d "$extracted" ] || die "压缩包结构异常，未找到 ${repo}-main"

  rm -rf "$dest"
  mkdir -p "$(dirname "$dest")"
  mv "$extracted" "$dest"
  say "已安装 -> ${dest}"
  rm -rf "$tmp"
}

say "技能目录: ${SKILLS_DIR}"
say ""

install_repo "$RISK_REPO" "$RISK_DIR"

if [ "$ONLY_RISK" -eq 0 ]; then
  install_repo "$UP_REPO" "$UP_DIR"
else
  say "已跳过上游依赖 ${UP_DIR}（--only-risk）"
fi

say ""
say "=== 依赖自检 ==="
ok=0
for f in "$RISK_DIR/SKILL.md" "$RISK_DIR/scripts/run.py" "$UP_DIR/SKILL.md" "$UP_DIR/scripts/pipeline.py"; do
  if [ -f "$SKILLS_DIR/$f" ]; then
    say "  ok   $f"
  else
    say "  MISS $f"
    ok=1
  fi
done

say ""
if [ "$ok" -eq 0 ]; then
  say "安装完成。下一步：启动 IB Gateway 并启用 API（端口 4001），然后"
  say "  python3 ${SKILLS_DIR}/${RISK_DIR}/scripts/run.py --check-gateway --port 4001"
else
  say "安装不完整。若只装了本技能，请补装上游: bash install.sh --force"
  exit 1
fi
