#!/bin/sh
# Демо 1. Окружение в shell: export, наследование, env -i. Пин: python:3.12.7-slim (Debian, dash). Происхождение: код написан по описанию POSIX и environ(7); цифры берутся только из прогона.

echo "== 1. Переменная без export =="
DEMO_VAR=hello
echo "в текущей оболочке: DEMO_VAR=$DEMO_VAR"
# Потомок получает копию окружения родителя; DEMO_VAR в него не попала
sh -c 'echo "в дочернем sh -c: DEMO_VAR=${DEMO_VAR-<не задана>}"'

echo
echo "== 2. После export =="
# export помечает переменную: она попадёт в envp потомков
export DEMO_VAR
sh -c 'echo "в дочернем sh -c: DEMO_VAR=${DEMO_VAR-<не задана>}"'

echo
echo "== 3. Потомок меняет свою копию =="
sh -c 'DEMO_VAR=changed; echo "в потомке: DEMO_VAR=$DEMO_VAR"'
echo "у родителя после потомка: DEMO_VAR=$DEMO_VAR"

echo
echo "== 4. env -i: пустое окружение =="
echo "строк в окружении через env -i /usr/bin/env: $(env -i /usr/bin/env | wc -l)"

echo
echo "== 5. Только то, что передали явно =="
# /proc/self/environ показывает блок envp, который процесс получил при запуске
env -i A=1 B=2 sh -c 'tr "\000" "\n" < /proc/$$/environ'
