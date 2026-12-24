#!/bin/bash
# 按文件名推送一批块级修改：bash push.sh <文档token> <目录>
# 目录里的 xml 片段按文件名排序依次执行，block id 写在第一个下划线之后：
#   d_<block_id>.xml    删除该块（文件内容忽略）
#   s_<block_id>.xml    在该块之后插入文件内容
#   r_<block_id>.xml    用文件内容替换该块（a_ 以外的前缀都按替换处理）
#   a_end.xml           追加到文末
# 每批文件数上限 config limits.batch_ops。逐行看输出，出现非 success 立刻停下，重新 fetch 再定位，不要盲目重试。
#
# 可靠性约定（大规模批量推送时逐条验证过）：
#   1. 执行顺序固定 d_ → r_ → s_：先删再换最后插，避免 s_ 新块影响同批定位。
#   2. 单块最多重试 limits.push_retries 次，第 t 次失败后等 t × limits.push_backoff_s 秒（EOF / connection reset 这类瞬时错误重试可过）。
#   3. degrade_code=1011 表示内容与现状一致、服务端判定无改动，按成功处理，不重试。
#   4. 成功一块写一个 done 标记（$SERIES_HOME/work/.push_done/<目录名>/<文件名>），
#      重跑时跳过已完成块，中断后可直接续跑。
#   5. 连续重试仍失败：在目录名后加 .STOP，整目录中止，runplan 看到 STOP 跳过本目录。
DOC=$1; DIR=$(cd "$2" && pwd)
# 路径和阈值都从 config 读（环境变量 SERIES_HOME / LLM_SERIES_HOME、LARK_DOC_SKILL 仍然优先，由 _common.py 处理）
{ read -r HOME_DIR; read -r LARK_DOC_SKILL; read -r LARK_CLI; read -r RETRIES; read -r BACKOFF; read -r BATCH; } < <(
  python3 "$(dirname "$0")/_common.py" get paths.home paths.lark_doc_skill paths.lark_cli limits.push_retries limits.push_backoff_s limits.batch_ops) \
  && [ -n "$BATCH" ] || { echo "读 config 失败"; exit 2; }
DONE_DIR="$HOME_DIR/work/.push_done/$(basename "$DIR")"
mkdir -p "$DONE_DIR"
if [ -n "$LARK_DOC_SKILL" ]; then
  cd "$LARK_DOC_SKILL" || exit 2
  CLI_CMD=(scripts/lark-cli.sh)
else
  CLI_CMD=("${LARK_CLI_BIN:-$LARK_CLI}")
fi

run_one() {
  local f=$1 b bid k cmd r res t
  b=$(basename "$f" .xml); bid=${b#*_}; k=${b:0:1}
  [ -f "$DONE_DIR/$b" ] && { echo "$b SKIP(done)"; return 0; }
  for t in $(seq 1 "$RETRIES"); do
    if [ "$k" = d ]; then
      cmd=block_delete
      r=$("${CLI_CMD[@]}" docs +update --as user --api-version v2 --doc "$DOC" --doc-format xml --command block_delete --block-id "$bid" 2>&1)
    elif [ "$k" = a ]; then
      cmd=append
      r=$("${CLI_CMD[@]}" docs +update --as user --api-version v2 --doc "$DOC" --doc-format xml --command append --content "$(cat "$f")" 2>&1)
    else
      cmd=block_replace; [ "$k" = s ] && cmd=block_insert_after
      r=$("${CLI_CMD[@]}" docs +update --as user --api-version v2 --doc "$DOC" --doc-format xml --command $cmd --block-id "$bid" --content "$(cat "$f")" 2>&1)
    fi
    res=$(echo "$r" | grep -o '"result": *"[a-z_]*"' | head -1)
    deg=$(echo "$r" | grep -o '"degrade_code": *[0-9]*' | head -1)
    case "$res" in
      *success*)
        echo "$b $cmd $res $deg"
        touch "$DONE_DIR/$b"; return 0;;
    esac
    # 1011 = 无实际改动，等同成功
    case "$deg" in
      *1011*)
        echo "$b $cmd nochange(1011)"
        touch "$DONE_DIR/$b"; return 0;;
    esac
    echo "$b $cmd 第 $t 次失败：$(echo "$r" | grep -o '"msg[^,]*' | head -1)"
    [ "$t" -lt "$RETRIES" ] && sleep $((t * BACKOFF))
  done
  echo "STOP $b $RETRIES 次重试仍失败"
  touch "$DIR.STOP"
  return 1
}

n=$(ls "$DIR"/*.xml 2>/dev/null | wc -l)
[ "$n" -gt "$BATCH" ] && echo "WARN 本批 $n 个文件，超过 $BATCH 个，建议拆批"
[ -f "$DIR.STOP" ] && { echo "DIR-STOP $DIR 已标记 STOP，跳过（去掉 $DIR.STOP 才会重跑）"; exit 3; }

# d_ → 其余（r_）→ s_，组内按文件名排序
for f in $(ls "$DIR"/d_*.xml 2>/dev/null | sort) \
         $(ls "$DIR"/*.xml 2>/dev/null | grep -v '/d_' | grep -v '/s_' | sort) \
         $(ls "$DIR"/s_*.xml 2>/dev/null | sort); do
  run_one "$f" || exit 1
  sleep 1
done
echo "ALL OK"
