"""Schemas for terms, language dictionaries and practice (spec §3.11, §3.12, §5.9)."""

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

Direction = Literal["term", "word_translation", "translation_word"]


# --- terms ------------------------------------------------------------------------------


class TrackCreate(BaseModel):
    title: str = Field(min_length=1, max_length=100, examples=["Backend"])


class TrackUpdate(BaseModel):
    title: str = Field(min_length=1, max_length=100, examples=["Backend"])


class TrackRead(BaseModel):
    id: int
    title: str
    topic_count: int = Field(description="Тем в направлении")
    term_count: int = Field(description="Карточек во всех темах: для подтверждения удаления")


class TopicCreate(BaseModel):
    track_id: int
    title: str = Field(min_length=1, max_length=100, examples=["Django"])


class TopicUpdate(BaseModel):
    title: str | None = Field(default=None, min_length=1, max_length=100)
    track_id: int | None = Field(default=None, description="Перенести тему в другое направление")


class TopicRead(BaseModel):
    id: int
    track_id: int
    title: str
    term_count: int


class TermCreate(BaseModel):
    topic_id: int
    title: str = Field(min_length=1, max_length=200, examples=["Middleware"])
    definition: str = Field(min_length=1, max_length=5000,
                            description="Определение своими словами")  # fmt: skip
    usage: str = Field(default="", max_length=5000, description="«Когда пригодится»")
    code: str = Field(default="", max_length=20000,
                      description="«Пример кода»: хранится и показывается как текст")  # fmt: skip
    contrast: str = Field(default="", max_length=5000, description="«С чем можно перепутать»")
    url: str = Field(default="", max_length=500)


class TermUpdate(BaseModel):
    title: str | None = Field(default=None, min_length=1, max_length=200)
    definition: str | None = Field(default=None, min_length=1, max_length=5000)
    usage: str | None = Field(default=None, max_length=5000)
    code: str | None = Field(default=None, max_length=20000)
    contrast: str | None = Field(default=None, max_length=5000)
    url: str | None = Field(default=None, max_length=500)


class TermRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    topic_id: int
    title: str
    definition: str
    usage: str
    code: str
    contrast: str
    url: str


# --- languages --------------------------------------------------------------------------


class LanguageCreate(BaseModel):
    name: str = Field(min_length=1, max_length=100, examples=["Корейский"])
    locale: str = Field(default="", max_length=20, examples=["ko"])
    direction: Literal["ltr", "rtl"] = Field(default="ltr", description="Направление письма")


class LanguageUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=100)
    locale: str | None = Field(default=None, max_length=20)
    direction: Literal["ltr", "rtl"] | None = None


class LanguageRead(BaseModel):
    id: int
    name: str
    locale: str
    direction: str
    word_count: int


class ExampleCreate(BaseModel):
    sentence: str = Field(min_length=1, max_length=2000)
    translation: str = Field(default="", max_length=2000)


class ExampleUpdate(BaseModel):
    sentence: str | None = Field(default=None, min_length=1, max_length=2000)
    translation: str | None = Field(default=None, max_length=2000)
    position: int | None = Field(default=None, ge=0)


class ExampleRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    sentence: str
    translation: str
    position: int


class WordCreate(BaseModel):
    language_id: int
    expression: str = Field(min_length=1, max_length=300, examples=["공부하다"])
    translation: str = Field(min_length=1, max_length=300, examples=["учиться"])
    pronunciation: str = Field(default="", max_length=200, examples=["gongbuhada"])
    notes: str = Field(default="", max_length=5000)
    examples: list[ExampleCreate] = Field(default_factory=list, max_length=20)


class WordUpdate(BaseModel):
    expression: str | None = Field(default=None, min_length=1, max_length=300)
    translation: str | None = Field(default=None, min_length=1, max_length=300)
    pronunciation: str | None = Field(default=None, max_length=200)
    notes: str | None = Field(default=None, max_length=5000)


class WordRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    language_id: int
    expression: str
    translation: str
    pronunciation: str
    notes: str
    examples: list[ExampleRead]


# --- practice ---------------------------------------------------------------------------


class PracticeStart(BaseModel):
    topic_id: int | None = None
    language_id: int | None = None
    direction: Direction | None = Field(
        default=None,
        description="Для словаря: word_translation («Слово → перевод») или translation_word",
    )
    restart: bool = Field(default=False, description="«Начать заново» вместо «Продолжить»")

    @model_validator(mode="after")
    def one_target(self):
        if (self.topic_id is None) == (self.language_id is None):
            raise ValueError("Укажите тему или словарь.")
        return self


class PracticeExample(BaseModel):
    sentence: str
    translation: str


class PracticeCard(BaseModel):
    id: int
    front: str = Field(description="Что показано сразу")
    back: str = Field(description="Ответ: показывается по «Показать ответ»")
    pronunciation: str = ""
    notes: str = ""
    usage: str = ""
    code: str = ""
    contrast: str = ""
    url: str = ""
    examples: list[PracticeExample] = Field(
        default_factory=list, description="Примеры: скрыты, пока не открыт ответ"
    )


class PracticeRead(BaseModel):
    id: int
    topic_id: int | None
    language_id: int | None
    direction: str
    position: int = Field(description="Номер текущей карточки: «3 из 12»")
    total: int
    retry_round: bool = Field(description="Идёт круг только из «Ещё раз»")
    retry_count: int = Field(description="Сколько карточек уже отмечено «Ещё раз» в этом круге")
    finished: bool
    resumed: bool = Field(default=False, description="Продолжена незаконченная сессия")
    card: PracticeCard | None


class PracticeAnswer(BaseModel):
    card_id: int = Field(description="Карточка, на которую отвечают: повтор старого ответа не "
                                     "сдвигает позицию")  # fmt: skip
    result: Literal["remember", "retry"]
