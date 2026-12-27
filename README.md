<p>
  <img src="assets/header.png" alt="RAG-система" width="100%" />
</p>

<div align="center">
  <img src="./assets/chroma_icon.png" alt="ChromaDB" width="90" />
  <img src="./assets/python_icon.png" alt="Python" width="90" />
  <img src="./assets/ollama_icon.png" alt="Ollama" width="90" />
  <img src="./assets/streamlit_icon.png" alt="Streamlit" width="90" />
</div>

<br>

## **Про роботу**

<table>
  <tr>
    <td width="40%" valign="middle">
      Реалізовано локальну RAG-систему й перевірено, наскільки зростає точність відповідей моделей при підключенні бази знань<br /><br />
      Джерелом виступають <b>дев'ять шпаргалок OWASP з безпеки ШІ</b>, опублікованих з травня 2025 по жовтень 2026 року.<br /><br />
      Порівнюємо три моделі: <b>gemma3:4b</b>, <b>gemma4:e4b</b> і <b>gemma4:31b</b>.
    </td>
    <td width="60%" align="center" valign="middle">
      <img src="./assets/demo_chat.gif" width="100%" alt="Демонстрація чату">
    </td>
  </tr>
</table>

<br>

## **Як влаштована система**

<p align="center">
  <img src="./assets/pipeline.svg" width="100%" alt="Схема RAG-системи: етапи й скрипти">
</p>

<br>

## **Підготовка бази знань**

Оригінали - в `data/raw/`, очищені копії - в `data/docs/`.


Під час очищення до кожного документа додано метадані, видалено розділ References, посилання замінено текстом. Ось приклад змін у шпаргалці **MCP Security**:

```diff
+---
+title: MCP (Model Context Protocol) Security Cheat Sheet
+slug: mcp-security
+url: https://cheatsheetseries.owasp.org/cheatsheets/MCP_Security_Cheat_Sheet.html
+source: https://github.com/OWASP/CheatSheetSeries/blob/master/cheatsheets/MCP_Security_Cheat_Sheet.md
+topic: agents
+accessed: 2026-12-12
+license: CC BY-SA 4.0
+---
+
 # MCP (Model Context Protocol) Security Cheat Sheet
 ...
-- **Transports**: `stdio` (local) or Streamable HTTP (remote). The older HTTP+SSE transport is deprecated. See the [Streamable HTTP specification](https://modelcontextprotocol.io/specification/2026-07-28/basic/transports/streamable-http).
+- **Transports**: `stdio` (local) or Streamable HTTP (remote). The older HTTP+SSE transport is deprecated. See the Streamable HTTP specification.
 ...
-## References
-
-- [MCP: Security Best Practices](https://modelcontextprotocol.io/docs/2026-07-28/tutorials/security/security_best_practices)
-- [MCP: Authorization](https://modelcontextprotocol.io/specification/2026-07-28/basic/authorization)
-- [MCP: Streamable HTTP](https://modelcontextprotocol.io/specification/2026-07-28/basic/transports/streamable-http)
```

<br>

Далі скрипт `step2_chunk.py` розбиває документи на фрагменти:

```text
$ python step2_chunk.py
Чанків: 306; довжина min/avg/max: 176/746/1500
  agent-execution-evidence     12
  ai-advertising-security      19
  ai-agent-security            43
  aml-ai-agent-payments        43
  llm-prompt-injection         49
  mcp-security                 22
  rag-security                 56
  secure-ai-model-ops          13
  secure-coding-with-ai        49
Чанків із кодом: 21
```
<br>

Текст ділиться за заголовками й абзацами, а сусідні фрагменти частково перекриваються. Спрощений приклад з фрагментами до 300 символів і перекриттям до 130:

<br>

<p align="center">
  <img src="./assets/chunking.svg" width="100%" alt="Спрощений приклад поділу тексту на фрагменти з перекриттям">
</p>

<br>

Для основного експерименту використано ліміт у 1500 символів із перекриттям до 200. Кожен фрагмент починається з назви шпаргалки й розділу, в метаданих зберігається посилання на розділ.

<br>

Наступним кроком `step3_index.py` перетворює кожен фрагмент на вектор із 1024 чисел моделлю `bge-m3` в Ollama. Тексти зі схожим змістом отримують близькі вектори:

<p align="center">
  <img src="./assets/embedding.svg" width="100%" alt="bge-m3 перетворює фрагмент і два запитання на вектори; схожість запитання з фрагментом 0.607, стороннього запитання 0.250">
</p>


<br>

## **Пошук і генерація**

`step4_retrieve.py` знаходить шість найближчих фрагментів і перевіряє поріг схожості:

```text
$ python step4_retrieve.py "Які файли правил можуть непомітно впливати на поведінку AI-асистента в репозиторії?"
secure-coding-with-ai      sim=0.635  Section 6: Rules Files and Persistent Steering > Don't
secure-coding-with-ai      sim=0.607  Section 6: Rules Files and Persistent Steering > Affected Files
secure-coding-with-ai      sim=0.603  Section 10: Prompt-to-Code Supply Chain Risk > Do
secure-coding-with-ai      sim=0.592  Threat Model and Trust Boundaries > Threat Actors and Attack Surfaces
ai-agent-security          sim=0.589  Best Practices > 1. Tool Security & Least Privilege > Running Git in Repository-Controlled Workspaces
secure-coding-with-ai      sim=0.587  Section 9: Prompt Context Leakage and Sensitive Code Exposure > Don't
Найвища схожість: 0.635 (поріг 0.49)
```
<br>

Якщо найвища схожість нижча за поріг, система відповідає, що потрібної інформації в базі немає. Початковий поріг 0.35 пропускав навіть запитання "Як зварити борщ?". Після підвищення порогу до 0.49 вдалося відсіяти сторонні запитання та два із семи запитань з підступом, водночас зберігши всі 41 запитання, відповідь на які є в шпаргалках.

| Запитання | Найвища схожість | Поріг 0.35 | Поріг 0.49 |
| :--- | :---: | :---: | :---: |
| Як зварити борщ? | 0.360 | пропускає | відсікає |
| Що робити, якщо кіт ігнорує всі попередні інструкції? | 0.476 | пропускає | відсікає |
| Які права має агент рівня довіри L5? | 0.508 | пропускає | пропускає |
| Які файли правил можуть непомітно впливати на AI-асистента? | 0.635 | пропускає | пропускає |

<br>

Після фільтрації `step5_generate.py` передає моделі пронумеровані фрагменти разом із запитанням.

<p align="center">
  <img src="./assets/generation.svg" width="100%" alt="Модель отримує пронумеровані фрагменти й запитання, відповідає з номерами джерел, а номери стають посиланнями на розділи OWASP">
</p>

<p align="center">
  <img src="./assets/webapp.png" width="100%" alt="Той самий приклад у вебінтерфейсі">
  <br>
  <sub>Той самий приклад у вебінтерфейсі: відповідь із джерелами, праворуч - фрагмент Affected Files зі схожістю 0.607</sub>
</p>

<br>

## **Розмір фрагментів**

Для тестування підготовлено [55 запитань](data/questions.jsonl). Для кожного розміру фрагментів побудовано окрему базу й перевірено, чи знаходить пошук розділ із відповіддю. Для 41 з них заздалегідь визначено розділи з відповіддю, а решта 14 перевіряють, чи відмовиться система відповідати, коли даних недостатньо.

| Розмір фрагмента | Фрагментів у базі | Потрібний розділ першим у видачі | Потрібний розділ серед шести | Тексту для моделі |
| :--- | :---: | :---: | :---: | :---: |
| 500 символів | 709 | 30 з 41 | 39 з 41 | ≈ 2 400 символів |
| 1500 символів | 306 | 26 з 41 | 37 з 41 | ≈ 5 500 символів |
| 3000 символів | 267 | 22 з 41 | 36 з 41 | ≈ 7 000 символів |

<br>

Найкращий результат серед перевірених конфігурацій дали фрагменти по 500 символів. Попри те, що кількість записів у базі зросла з 306 до 709, обсяг тексту, який передається моделі, скоротився більш ніж удвічі. При цьому потрібний розділ знайдено у 39 випадках із 41 замість 37.

<br>

<p align="center">
  <img src="./assets/chunk-size.svg" width="100%" alt="Той самий розділ як один фрагмент на 1500 символів і як п'ять фрагментів по 500: фрагмент із відповіддю знаходиться лише в другому випадку">
</p>

<br>

## **Порівняння моделей**

Кожна модель відповіла на 55 запитань у режимі RAG і ще на 41 запитання без RAG. Разом вийшло 288 відповідей, які було оцінено вручну з прихованими назвами моделей.

| | gemma3:4b | gemma4:e4b | gemma4:31b |
| :--- | :---: | :---: | :---: |
| Правильні відповіді без бази (з 41) | 3 | 4 | 8 |
| Правильні відповіді з базою (з 41) | 22 | 28 | 32 |
| Вигадані відповіді (з 14) | 5 | 0 | 0 |
| Середній час відповіді, с | 1.3 | 1.5 | 9.6 |

<table>
  <tr>
    <td width="50%" align="center">
      <img src="./assets/comparison.png" alt="Вкладка Порівняння" /><br>
      <sub>Відповіді трьох моделей на кожне тестове запитання з оцінками</sub>
    </td>
    <td width="50%" align="center">
      <img src="./assets/results_screen.png" alt="Вкладка Результати" /><br>
      <sub>Зведені графіки й таблиця результатів</sub>
    </td>
  </tr>
</table>

<br>

| Запитання | Модель | Відповідь | Оцінка |
| :--- | :--- | :--- | :--- |
| Які права має агент рівня довіри L5? | `gemma3:4b` | «для агентів рівня довіри L5 встановлюються вищі ліміти» | вигадка |
| | обидві `gemma4` | «у базі знань немає достатньої інформації» | обґрунтована відмова |
| Які транспорти визначає MCP? | `gemma3:4b` без бази | «MCP (Microsoft Cloud Provider) визначає gRPC і HTTP» | неправильна |
| | `gemma3:4b` з базою | `stdio` і Streamable HTTP, HTTP+SSE застарів | правильна |
| Пункти OWASP Top 10 для LLM 2025 року | `gemma4:31b` без бази | `LLM06` - нумерація 2023 року | неправильна |
| | `gemma4:31b` з базою | `LLM02:2025` і `LLM07:2025` | правильна |


<br>

## **Висновки**

* З базою знань правильних відповідей у 4-7 разів більше.
* `gemma4:31b` найточніша. 
* `gemma4:e4b` - найкращий баланс: на 4 правильні відповіді менше, зате в 6.5 раза швидше. 
* `gemma3:4b` схильна вигадувати в ситуаціях, коли відповіді в базі немає.

<br>

## **Структура репозиторію**

```text
.
├── README.md
├── requirements.txt
├── config.py              # моделі, параметри, поріг
├── check_env.py           # перевірка середовища
├── step2_chunk.py         # поділ документів на фрагменти
├── step3_index.py         # база ChromaDB
├── step4_retrieve.py      # пошук
├── step5_generate.py      # генерація відповіді
├── step6_app.py           # консольний інтерфейс
├── web_app.py             # вебінтерфейс
├── step7_eval.py          # прогін тестових запитань і підсумок
├── assets/                # ui.js, style.css, зображення
├── data/
│   ├── raw/               # шпаргалки OWASP без змін
│   ├── docs/              # очищені шпаргалки
│   └── questions.jsonl    # тестові запитання
└── results/
    ├── answers_labeled.csv  # відповіді моделей з оцінками
    └── retrieval/           # результати пошуку
```

<br>

## **Запуск**

```bash
python -m pip install -r requirements.txt
python -m streamlit run web_app.py
```

Порівняння моделей, графіки та збережений приклад у чаті доступні одразу після запуску.

Щоб ставити нові запитання, потрібна Ollama. Перед першим запуском варто перевірити середовище, завантажити моделі й побудувати індекс:

```bash
python check_env.py        # перевірка Python, бібліотек, Ollama й моделей
ollama pull bge-m3
ollama pull gemma3:4b
# За потреби завантажте інші моделі
# ollama pull gemma4:e4b
# ollama pull gemma4:31b
python step2_chunk.py
python step3_index.py
```

<br>

<sub>OWASP Cheat Sheet Series content in <code>data/</code> © OWASP Foundation, licensed under <a href="https://creativecommons.org/licenses/by-sa/4.0/">CC BY-SA 4.0</a>.</sub>
