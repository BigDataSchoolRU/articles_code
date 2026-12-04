#!/usr/bin/env bash
# skills-ref 0.1.1 (команда agentskills), прогнано на стенде 2026-12-04
# Проверка навыков эталонным валидатором Agent Skills: два корректных навыка
# и пять испорченных копий, по одной ошибке в каждой.
set -uo pipefail
cd "$(dirname "$0")"

# испорченные копии собираются во временном каталоге и удаляются в конце
TMP=$(mktemp -d)
trap 'rm -rf "$TMP"' EXIT

check() {
  # печатаем вывод валидатора и код возврата: 0 годен, 1 ошибки
  agentskills validate "$1" 2>&1
  echo "код возврата: $?"
  echo
}

echo "--- 1. Корректные навыки"
check skills/csvprofile
check skills/sqlstyle

echo "--- 2. Метаданные уровня 1, как их видит агент"
agentskills read-properties skills/csvprofile
echo
agentskills to-prompt skills/csvprofile skills/sqlstyle
echo

echo "--- 3. Имя папки не совпадает с name"
cp -r skills/csvprofile "$TMP/csv-profile"
check "$TMP/csv-profile"

echo "--- 4. Заглавные буквы в name"
mkdir -p "$TMP/CsvProfile"
sed 's/^name: csvprofile$/name: CsvProfile/' skills/csvprofile/SKILL.md > "$TMP/CsvProfile/SKILL.md"
check "$TMP/CsvProfile"

echo "--- 5. description длиннее 1024 символов"
mkdir -p "$TMP/longdesc"
LONG=$(printf 'Профилирует CSV. %.0s' $(seq 1 70))
printf -- '---\nname: longdesc\ndescription: %s\n---\n\nТело.\n' "$LONG" > "$TMP/longdesc/SKILL.md"
check "$TMP/longdesc"

echo "--- 6. Поля Claude Code поверх спецификации"
mkdir -p "$TMP/csvprofile"
sed 's/^license: Apache-2.0$/license: Apache-2.0\nwhen_to_use: Перед загрузкой CSV\ndisable-model-invocation: true/' \
  skills/csvprofile/SKILL.md > "$TMP/csvprofile/SKILL.md"
check "$TMP/csvprofile"

echo "--- 7. Слово claude в name"
mkdir -p "$TMP/claude-helper"
printf -- '---\nname: claude-helper\ndescription: Помощник.\n---\n\nТело.\n' > "$TMP/claude-helper/SKILL.md"
check "$TMP/claude-helper"
