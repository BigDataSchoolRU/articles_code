# Демо 2. os.environ и subprocess.run(env=...) как аналог envp в execve. Пин: Python 3.12.7 (python:3.12.7-slim). Происхождение: код по документации модулей os и subprocess; вывод получается только из прогона.
import os
import subprocess
import sys

os.environ["DEMO_PARENT"] = "from-parent"

CHILD = "import os; print(os.environ.get('DEMO_PARENT'), os.environ.get('DEMO_EXTRA'))"

print("== 1. Потомок по умолчанию наследует копию os.environ ==")
# env=None: потомок получает окружение родителя
subprocess.run([sys.executable, "-c", CHILD], check=True)

print("== 2. Явный env= заменяет окружение целиком (аналог envp) ==")
subprocess.run([sys.executable, "-c", CHILD], env={"DEMO_EXTRA": "only-this"}, check=True)

print("== 3. Расширение копии: родительское окружение плюс своё ==")
subprocess.run([sys.executable, "-c", CHILD], env={**os.environ, "DEMO_EXTRA": "added"}, check=True)

print("== 4. Изменение в потомке не влияет на родителя ==")
# Потомок меняет свою копию и завершается
subprocess.run([sys.executable, "-c", "import os; os.environ['DEMO_PARENT']='changed-in-child'; print('потомок:', os.environ['DEMO_PARENT'])"], check=True)
print("родитель:", os.environ["DEMO_PARENT"])

print("== 5. os.environ это отображение строк ==")
try:
    os.environ["DEMO_NUM"] = 5
except TypeError as e:
    print("TypeError:", e)
print("DEMO_NUM есть в окружении:", "DEMO_NUM" in os.environ)
