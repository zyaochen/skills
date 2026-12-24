#!/bin/bash
# 新建一篇文档：bash create.sh <body.xml> [--profile NAME] [--folder TOKEN|none]
# body.xml 开头必须是 <title>LLM-NN｜层级｜主题：副标题</title>，标题从这里取。
# 不带 --profile：走 lark-doc wrapper，用当前 lark-cli 登录账号。
# 带 --profile：直接调 lark-cli --profile NAME，用于 w、p 分属两个账号的情况。
# 落点：文件名是 w_*.xml 时默认建进 registry.json 的 w_folder（工作账号文档统一放这里）；
#       --folder TOKEN 指定别的文件夹，--folder none 落账号默认目录；其余文件不带 --folder 落默认目录。
# 只用用户身份，禁止 --as bot。正文超过约 90KB 时，先用骨架创建，再 bash push.sh 追加（或 python3 port_tenant.py 的分块逻辑）。
set -e
PROFILE=""
FOLDER=""
ARGS=()
while [ $# -gt 0 ]; do
  case "$1" in
    --profile) PROFILE="$2"; shift 2 ;;
    --folder) FOLDER="$2"; shift 2 ;;
    *) ARGS+=("$1"); shift ;;
  esac
done
[ ${#ARGS[@]} -eq 1 ] || { echo "用法：bash create.sh <body.xml> [--profile NAME] [--folder TOKEN|none]"; exit 2; }
F=$(cd "$(dirname "${ARGS[0]}")" && pwd)/$(basename "${ARGS[0]}")
T=$(python3 -c "import re,sys;print(re.search(r'<title>(.*?)</title>',open(sys.argv[1]).read()).group(1))" "$F")
if [ -z "$FOLDER" ] && [[ "$(basename "$F")" == w_* ]]; then
  FOLDER=$(python3 -c "import sys;sys.path.insert(0,sys.argv[1]);from _common import registry;print(registry().get('w_folder',''))" "$(dirname "$0")") || FOLDER=""
fi
[ "$FOLDER" = "none" ] && FOLDER=""
PARENT=()
[ -n "$FOLDER" ] && PARENT=(--parent-token "$FOLDER")
TMP=$(mktemp -d) && cp "$F" "$TMP/body.xml"
PARSE='import sys,json,re
s=sys.stdin.read();m=re.search(r"\{[\s\S]*\}",s)
d=json.loads(m.group(0)) if m else {}
d=d.get("data",{}).get("document",d) if isinstance(d.get("data"),dict) else d
print(d.get("document_id") or s[-500:], d.get("url",""), "failed_diagrams=",d.get("failed_diagrams"))'
if [ -n "$PROFILE" ]; then
  # 不存在的 profile 会被 lark-cli 静默换成默认账号，先确认
  python3 -c "import sys;sys.path.insert(0,sys.argv[1]);from _common import assert_profile;assert_profile(sys.argv[2])" "$(dirname "$0")" "$PROFILE" || { rm -rf "$TMP"; exit 1; }
  cd "$TMP"
  LARKSUITE_CLI_NO_UPDATE_NOTIFIER=1 LARKSUITE_CLI_NO_SKILLS_NOTIFIER=1 "${LARK_CLI_BIN:-lark-cli}" --profile "$PROFILE" \
    docs +create --as user --doc-format xml --content @body.xml "${PARENT[@]}" 2>/dev/null | python3 -c "$PARSE"
else
  LARK_DOC_SKILL=$(python3 "$(dirname "$0")/_common.py" get paths.lark_doc_skill) || exit 2
  if [ -n "$LARK_DOC_SKILL" ]; then
    cd "$LARK_DOC_SKILL" || exit 2
    scripts/lark-cli.sh docs +create --api-version v2 --as user --doc-format xml --content "@$TMP/body.xml" "${PARENT[@]}" 2>/dev/null \
      | python3 -c "$PARSE"
  else
    cd "$TMP"
    LARKSUITE_CLI_NO_UPDATE_NOTIFIER=1 LARKSUITE_CLI_NO_SKILLS_NOTIFIER=1 "${LARK_CLI_BIN:-lark-cli}" \
      docs +create --as user --doc-format xml --content @body.xml "${PARENT[@]}" 2>/dev/null | python3 -c "$PARSE"
  fi
fi
rm -rf "$TMP"
