from dataclasses import dataclass


class DialogueError(ValueError):
    pass


@dataclass(frozen=True)
class Question:
    key: str
    prompt: str


QUESTIONS: tuple[Question, ...] = (
    Question(
        "shop",
        "Как называется цех, участок или производство, для которого готовится задание?",
    ),
    Question(
        "objectName",
        "Как называется объект проектирования? Например, установка, линия или пост управления.",
    ),
    Question(
        "basis",
        "На каком основании готовится задание: проект, приказ, протокол или инициатива цеха?",
    ),
    Question(
        "goal",
        "Какая цель изменений и какие особые требования нельзя потерять?",
    ),
    Question(
        "asIs",
        "Опишите, как процесс выполняется сейчас. Перечислите действия, которые человек делает руками.",
    ),
    Question(
        "bottlenecks",
        "Какие из этих действий самые долгие, тяжёлые или чаще всего приводят к ошибкам?",
    ),
    Question(
        "parametersNotes",
        "Проверьте режимные параметры. Подтвердите, поправьте или допишите температуру, давление и время.",
    ),
    Question(
        "changes",
        "Что должно измениться? Опишите результат без марок оборудования, если марка не принципиальна.",
    ),
    Question(
        "boundaries",
        "Что менять нельзя: соседние операции, состав продукта, зона работ, запреты?",
    ),
    Question(
        "safetyAndPeople",
        "Какие требования безопасности нужно соблюсти, какие специалисты нужны для проектирования и к какому сроку нужен результат?",
    ),
)


def prompt_for(index: int, parameters: list[dict]) -> str:
    question = QUESTIONS[index]
    if question.key != "parametersNotes":
        return question.prompt
    if not parameters:
        return (
            question.prompt
            + " Пока из документов ничего не извлечено. Напишите известные значения или «нет данных»."
        )
    lines = "\n".join(f"• {item['raw']}" for item in parameters[:12])
    return f"{question.prompt}\n{lines}"


@dataclass
class DialogueState:
    question_index: int
    slots: dict[str, str]
    status: str


def initial_state() -> DialogueState:
    return DialogueState(question_index=0, slots={}, status="interview")


def apply_answer(
    state: DialogueState,
    text: str,
    parameters: list[dict],
) -> tuple[DialogueState, str]:
    if state.status != "interview":
        raise DialogueError("Ответы уже собраны")
    cleaned = text.strip()
    if not cleaned:
        raise DialogueError("Напишите ответ")
    if len(cleaned) > 4000:
        raise DialogueError("Ответ длиннее 4000 символов")
    question = QUESTIONS[state.question_index]
    slots = {**state.slots, question.key: cleaned}
    index = state.question_index + 1
    if index >= len(QUESTIONS):
        done = DialogueState(question_index=index, slots=slots, status="ready")
        return done, "Ответы собраны. Можно формировать задание."
    nxt = DialogueState(question_index=index, slots=slots, status="interview")
    return nxt, prompt_for(index, parameters)
