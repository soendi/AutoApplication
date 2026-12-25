from __future__ import annotations

import io
import urllib.error

import pytest

from autoapplication.core.ai import (
    ABSAGE,
    EINLADUNG,
    INFO,
    ZUSAGE,
    AiClient,
    classify_local,
    local_keywords,
)
from autoapplication.core.config import Settings
from autoapplication.core.models import Job


def _job() -> Job:
    return Job(
        id="ostjob:1",
        source="ostjob",
        source_id="1",
        title="Speditionskaufmann Disposition",
        company="Muster AG",
        description="Transport, Zoll und Lager",
        keywords=["Spedition", "Transport"],
    )


def _settings(tmp_path, enabled: bool = True) -> Settings:
    settings = Settings(tmp_path / "e.json")
    settings.set("ai.enabled", enabled)
    settings.set("ai.base_url", "https://api.example/v1")
    settings.set("ai.model", "test-model")
    settings.set("ai.api_key", "key")
    return settings


def _groq_transport(calls: list) -> object:
    def send(url, payload, headers, timeout):
        calls.append((url, payload))
        return {"choices": [{"message": {"content": '{"stichworte": ["Spedition"]}'}}]}

    return send


def _answering(answer: str, calls: list) -> object:
    def send(url, payload, headers, timeout):
        calls.append(payload)
        return {"choices": [{"message": {"content": answer}}]}

    return send


def test_proofread_keeps_umlauts(tmp_path) -> None:
    # Früher schrieb das Modell «Grüsse» zu «Gruesse» um; die Prüfung wehrt
    # eine reine Umschrift ab und behält die Umlaute.
    calls: list = []
    client = AiClient(
        _settings(tmp_path),
        transport=_answering("Gruesse aus der Schweiz fuer Herrn Mueller", calls),
    )

    assert (
        client.proofread("Grüsse aus der Schweiz für Herrn Müller")
        == "Grüsse aus der Schweiz für Herrn Müller"
    )


def test_rewrite_keeps_umlauts(tmp_path) -> None:
    # Auch beim Umformulieren wird keine Umschrift übernommen.
    calls: list = []
    client = AiClient(
        _settings(tmp_path),
        transport=_answering("Gruesse aus der Schweiz fuer Herrn Mueller", calls),
    )

    assert (
        client.rewrite("Grüsse aus der Schweiz für Herrn Müller")
        == "Grüsse aus der Schweiz für Herrn Müller"
    )


def test_rewrite_prompt_keeps_the_meaning(tmp_path) -> None:
    calls: list = []
    client = AiClient(
        _settings(tmp_path),
        transport=_answering("Auf diese Stelle bewerbe ich mich gerne.", calls),
    )

    assert client.rewrite("Ich bewerbe mich gerne.") == (
        "Auf diese Stelle bewerbe ich mich gerne."
    )
    system = calls[0]["messages"][0]["content"]
    assert "Der Sinn bleibt genau gleich" in system
    assert "nur mit dem neu formulierten Text" in system
    assert "Umlaute bleiben Umlaute" in system


def test_proofread_repairs_transliterated_words(tmp_path) -> None:
    # Auch wenn das Modell nebenher korrigiert: die Umschrift geht zurück.
    calls: list = []
    client = AiClient(
        _settings(tmp_path),
        transport=_answering("Gruesse aus der Schweiz. Ich freue mich.", calls),
    )

    checked = client.proofread("Grüsse aus der schweiz. Ich freue mich.")

    assert "Gruesse" not in checked
    assert "Grüsse aus der Schweiz" in checked


def test_proofread_prompt_forbids_transliteration(tmp_path) -> None:
    calls: list = []
    client = AiClient(
        _settings(tmp_path),
        transport=_answering("Grüsse", calls),
    )

    client.proofread("grüsse")

    system = calls[0]["messages"][0]["content"]
    assert "Umlaute bleiben Umlaute" in system
    assert "nicht «Gruesse»" in system


def test_cover_letter_prompt_varies_the_station_sentences(tmp_path) -> None:
    # Die Stationen standen immer im gleichen Muster «Von … bis …» am
    # Satzanfang; der Prompt verlangt jetzt wechselnde Satzanfaenge.
    calls: list = []
    client = AiClient(
        _settings(tmp_path),
        transport=_answering('{"anschreiben": "Sehr geehrte Damen und Herren"}', calls),
    )

    client.cover_letter(
        {
            "vorname": "Dominik",
            "nachname": "Kung",
            "werdegang": "2014–2026: Shipping Officer, Beispiel AG",
        },
        _job(),
    )

    system = calls[0]["messages"][0]["content"]
    assert "hoechstens ein Satz beginnt mit einem Zeitraum" in system
    assert "zwei Saetze " in system and "beginnen nicht mit derselben" in system


def test_cover_letter_prompt_names_only_the_three_youngest_stations(tmp_path) -> None:
    # Der Werdegang kann lang sein; der Brief nennt nur die drei juengsten
    # Stationen und laesst die aelteren weg.
    calls: list = []
    client = AiClient(
        _settings(tmp_path),
        transport=_answering('{"anschreiben": "Sehr geehrte Damen und Herren"}', calls),
    )

    client.cover_letter(
        {
            "vorname": "Dominik",
            "nachname": "Kung",
            "werdegang": "2014–2026: Shipping Officer, Beispiel AG",
        },
        _job(),
    )

    system = calls[0]["messages"][0]["content"]
    assert "nur die drei juengsten Stationen aus dem Werdegang" in system
    assert "aeltere Stationen erwaehnst du nicht" in system
    assert (
        "aeltere Stationen, ihre Firmen und Zeitraeume erwaehnst du nirgends"
        in system
    )


def test_cover_letter_prompt_does_not_repeat_the_stations(tmp_path) -> None:
    # Der Anforderungs-Absatz erzaehlte die Stationen ein zweites Mal;
    # der Prompt verbietet die Wiederholung.
    calls: list = []
    client = AiClient(
        _settings(tmp_path),
        transport=_answering('{"anschreiben": "Sehr geehrte Damen und Herren"}', calls),
    )

    client.cover_letter(
        {
            "vorname": "Dominik",
            "nachname": "Kung",
            "werdegang": "2014–2026: Shipping Officer, Beispiel AG",
        },
        _job(),
    )

    system = calls[0]["messages"][0]["content"]
    assert "Wiederhole dabei Abschnitt 3 nicht" in system
    assert "Nenne jede Station genau einmal" in system
    assert "Kein Absatz wiederholt einen anderen" in system


def test_cover_letter_prompt_connects_the_requirement_sentences(tmp_path) -> None:
    # Die Anforderungen standen als abgehackte Folge «Die … habe ich …»
    # da; der Prompt verlangt verbundene, wechselnd gebaute Saetze.
    calls: list = []
    client = AiClient(
        _settings(tmp_path),
        transport=_answering('{"anschreiben": "Sehr geehrte Damen und Herren"}', calls),
    )

    client.cover_letter(
        {
            "vorname": "Dominik",
            "nachname": "Kung",
            "werdegang": "2014–2026: Shipping Officer, Beispiel AG",
        },
        _job(),
    )

    system = calls[0]["messages"][0]["content"]
    assert "nicht als Folge gleich gebauter Saetze" in system
    assert "zweimal hintereinander «Die <Taetigkeit> habe ich" in system
    assert "Wechsle auch den Satzbau" in system
    assert "zwei hintereinander nicht" in system


def test_groq_defaults_and_profile_hints(tmp_path) -> None:
    settings = Settings(tmp_path / "e.json")
    settings.set("ai.enabled", True)
    settings.set("ai.provider", "groq")
    settings.set("ai.base_url", "")
    settings.set("ai.model", "")
    settings.set("ai.api_key", "gsk_test")
    settings.set("profile.interessen", ["Nachhaltigkeit"])
    settings.set("profile.faehigkeiten", ["Disposition"])
    calls: list = []
    client = AiClient(settings, transport=_groq_transport(calls))
    assert client.available() is True
    assert client.keywords(_job(), []) == ["Spedition"]
    url, payload = calls[0]
    assert url == "https://api.groq.com/openai/v1/chat/completions"
    assert payload["model"] == "openai/gpt-oss-120b"
    user = payload["messages"][1]["content"]
    assert "Nachhaltigkeit" in user
    assert "Disposition" in user


def test_models_lists_only_chat_models(tmp_path) -> None:
    settings = _settings(tmp_path)
    settings.set("ai.model", "zeta-model")
    seen: dict = {}

    def lister(url, headers, timeout):
        seen["url"] = url
        seen["auth"] = headers.get("Authorization")
        return {
            "data": [
                {"id": "alpha-model"},
                {"id": "zeta-model"},
                {"id": "text-embedding-3-small"},
                {"id": "whisper-1"},
                {"id": "gpt-4o-mini-tts"},
                {"id": "tts-1"},
            ]
        }

    client = AiClient(settings, lister=lister)
    # Das eingestellte Modell steht oben, Einbettungs- und Sprachmodelle fehlen.
    assert client.models() == ["zeta-model", "alpha-model"]
    assert seen["url"] == "https://api.example/v1/models"
    assert seen["auth"] == "Bearer key"


def test_anthropic_defaults_send_the_messages_request(tmp_path) -> None:
    # Claude hat eine eigene Schnittstelle: /messages, max_tokens, system
    # getrennt, Antwort in Textbloecken.
    settings = Settings(tmp_path / "e.json")
    settings.set("ai.enabled", True)
    settings.set("ai.provider", "anthropic")
    settings.set("ai.base_url", "")
    settings.set("ai.model", "")
    settings.set("ai.api_key", "sk-ant-test")
    seen: dict = {}

    def transport(url, payload, headers, timeout):
        seen["url"] = url
        seen["payload"] = payload
        seen["headers"] = headers
        return {"content": [{"type": "text", "text": "ok"}]}

    client = AiClient(settings, transport=transport)
    assert client.available() is True
    assert client.probe_model() == "ok"
    assert seen["url"] == "https://api.anthropic.com/v1/messages"
    assert seen["payload"]["model"] == "claude-sonnet-5-5"
    # Reicht fuer ein ganzes Anschreiben; temperature lehnt die API ab.
    assert seen["payload"]["max_tokens"] >= 4096
    assert "temperature" not in seen["payload"]
    assert seen["payload"]["messages"][0]["role"] == "user"
    assert "system" in seen["payload"]
    assert seen["headers"]["Authorization"] == "Bearer sk-ant-test"
    assert seen["headers"]["anthropic-version"]


def test_anthropic_models_use_the_version_header(tmp_path) -> None:
    settings = Settings(tmp_path / "e.json")
    settings.set("ai.provider", "anthropic")
    settings.set("ai.api_key", "sk-ant-test")
    settings.set("ai.base_url", "")
    settings.set("ai.model", "")
    seen: dict = {}

    def lister(url, headers, timeout):
        seen["url"] = url
        seen["headers"] = headers
        return {"data": [{"id": "claude-sonnet-5-5"}, {"id": "claude-haiku-5-5"}]}

    models = AiClient(settings, lister=lister).models()
    assert seen["url"].startswith("https://api.anthropic.com/v1/models")
    assert seen["headers"]["anthropic-version"]
    assert models == ["claude-sonnet-5-5", "claude-haiku-5-5"]


def test_models_sends_user_agent(tmp_path) -> None:
    seen: dict = {}

    def lister(url, headers, timeout):
        seen.update(headers)
        return {"data": [{"id": "test-model"}]}

    AiClient(_settings(tmp_path), lister=lister).models()
    # Ohne eigenen Programm-Namen weist Cloudflare die Anfrage mit 403 ab.
    assert seen["User-Agent"].startswith("AutoApplication/")


def test_models_reports_forbidden_with_detail(tmp_path) -> None:
    def lister(url, headers, timeout):
        raise urllib.error.HTTPError(
            url, 403, "Forbidden", {}, io.BytesIO(b'{"error": {"message": "No access"}}')
        )

    client = AiClient(_settings(tmp_path), lister=lister)
    with pytest.raises(ValueError) as info:
        client.models()
    assert "403" in str(info.value)
    assert "No access" in str(info.value)


def test_probe_model_answers_with_the_chosen_model(tmp_path) -> None:
    seen: dict = {}

    def send(url, payload, headers, timeout):
        seen["url"] = url
        seen["model"] = payload["model"]
        return {"choices": [{"message": {"content": "ok"}}]}

    client = AiClient(_settings(tmp_path), transport=send)
    assert client.probe_model() == "ok"
    assert seen["url"] == "https://api.example/v1/chat/completions"
    assert seen["model"] == "test-model"


def test_probe_model_reports_missing_model(tmp_path) -> None:
    def send(url, payload, headers, timeout):
        raise urllib.error.HTTPError(
            url,
            404,
            "Not Found",
            {},
            io.BytesIO(b'{"error": {"message": "The model test-model does not exist"}}'),
        )

    client = AiClient(_settings(tmp_path), transport=send)
    with pytest.raises(ValueError) as info:
        client.probe_model()
    assert "test-model" in str(info.value)
    assert "does not exist" in str(info.value)


def test_models_reports_rejected_key(tmp_path) -> None:
    def lister(url, headers, timeout):
        raise urllib.error.HTTPError(url, 401, "Unauthorized", None, None)

    client = AiClient(_settings(tmp_path), lister=lister)
    with pytest.raises(ValueError) as info:
        client.models()
    assert "abgelehnt" in str(info.value)


def test_chat_retries_without_temperature(tmp_path) -> None:
    calls: list = []

    def send(url, payload, headers, timeout):
        calls.append(payload)
        if len(calls) == 1:
            # Modelle mit festem Reasoning lehnen temperature ab.
            raise urllib.error.HTTPError(url, 400, "Bad Request", None, None)
        return {"choices": [{"message": {"content": '{"stichworte": ["Spedition"]}'}}]}

    client = AiClient(_settings(tmp_path), transport=send)
    assert client.keywords(_job(), []) == ["Spedition"]
    assert "temperature" in calls[0]
    assert "temperature" not in calls[1]


def test_openai_keeps_stored_base_url(tmp_path) -> None:
    settings = _settings(tmp_path)
    client = AiClient(settings)
    assert client.base_url() == "https://api.example/v1"
    assert client.model() == "test-model"


def test_classify_rejection() -> None:
    assert (
        classify_local(
            "Ihre Bewerbung als Speditionskaufmann",
            "Leider müssen wir Ihnen mitteilen, dass wir einen anderen Bewerber "
            "bevorzugen. Wir wünschen Ihnen alles Gute.",
        )
        == ABSAGE
    )


def test_classify_acceptance() -> None:
    assert (
        classify_local(
            "Ihre Bewerbung",
            "Herzlichen Glückwunsch! Wir freuen uns, Ihnen mitzuteilen, dass wir "
            "Ihnen eine Stelle anbieten.",
        )
        == ZUSAGE
    )


def test_classify_invitation() -> None:
    assert (
        classify_local(
            "Einladung zum Vorstellungsgespräch",
            "Gerne möchten wir Sie zu einem Gespräch einladen und kennenlernen.",
        )
        == EINLADUNG
    )


def test_classify_generic() -> None:
    assert classify_local("Ihre Bewerbung", "Vielen Dank für Ihre Unterlagen.") == INFO
    assert classify_local("Werbung", "Jetzt 20% Rabatt") == INFO


def test_local_keywords_from_portal_and_vocabulary() -> None:
    keywords = local_keywords(_job(), ["Spedition", "Disposition", "Kundendienst"])
    assert "Spedition" in keywords
    assert "Disposition" in keywords
    assert "Kundendienst" not in keywords


def _transport(answer: str):
    def call(url, payload, headers, timeout):
        assert url.endswith("/chat/completions")
        assert payload["model"] == "test-model"
        return {"choices": [{"message": {"content": answer}}]}

    return call


def test_ai_keywords_parses_json_in_fence(tmp_path) -> None:
    client = AiClient(
        _settings(tmp_path),
        transport=_transport('```json\n{"stichworte": ["Spedition", "Zoll"]}\n```'),
    )
    assert client.available() is True
    assert client.keywords(_job(), []) == ["Spedition", "Zoll"]


def test_ai_keywords_falls_back_on_error(tmp_path) -> None:
    def broken(*_args, **_kwargs):
        raise urllib.error.URLError("kein Netz")

    client = AiClient(_settings(tmp_path), transport=broken)
    keywords = client.keywords(_job(), ["Disposition"])
    assert "Spedition" in keywords
    assert "Disposition" in keywords


def test_ai_classify(tmp_path) -> None:
    client = AiClient(_settings(tmp_path), transport=_transport('{"art": "absage"}'))
    assert client.classify("Bewerbung", "Text") == ABSAGE


def test_ai_classify_falls_back_on_error(tmp_path) -> None:
    def broken(*_args, **_kwargs):
        raise urllib.error.URLError("kein Netz")

    client = AiClient(_settings(tmp_path), transport=broken)
    assert client.classify("Ihre Bewerbung", "Leider eine Absage.") == ABSAGE
    assert client.classify("Ihre Bewerbung", "Vielen Dank.") == INFO


def test_ai_disabled_never_calls_transport(tmp_path) -> None:
    def fail(*_args, **_kwargs):
        raise AssertionError("darf nicht aufgerufen werden")

    client = AiClient(_settings(tmp_path, enabled=False), transport=fail)
    assert client.available() is False
    assert client.keywords(_job(), []) == ["Spedition", "Transport", "Speditionskaufmann", "Disposition"]


def test_ai_classify_sees_the_whole_reply_and_the_job(tmp_path) -> None:
    calls: list = []

    def transport(url, payload, headers, timeout):
        calls.append(payload)
        return {"choices": [{"message": {"content": '{"art": "einladung"}'}}]}

    client = AiClient(_settings(tmp_path), transport=transport)
    reply = (
        "Gerne laden wir Sie zu einem Vorstellungsgespräch ein. Passt Ihnen "
        "Dienstag, 24. November, um 14 Uhr? Bitte bestätigen Sie den Termin."
    )
    kind = client.classify(
        "Ihre Bewerbung als Speditionskaufmann",
        reply,
        "hr@muster.ch",
        "Bewerbung als Speditionskaufmann bei Muster AG",
    )
    assert kind == EINLADUNG
    prompt = calls[0]["messages"]
    system = prompt[0]["content"]
    content = prompt[1]["content"]
    assert "Arbeitsvertrag" in system
    assert "Vorstellungsgespraech" in system
    assert "Zusage zum" in system
    assert reply in content
    assert "Bewerbung als Speditionskaufmann bei Muster AG" in content


def test_ai_classify_sends_a_long_reply_completely(tmp_path) -> None:
    calls: list = []

    def transport(url, payload, headers, timeout):
        calls.append(payload)
        return {"choices": [{"message": {"content": '{"art": "info"}'}}]}

    client = AiClient(_settings(tmp_path), transport=transport)
    reply = "Satz mit Inhalt. " * 500  # rund 8500 Zeichen
    client.classify("Betreff", reply)
    content = calls[0]["messages"][1]["content"]
    assert content.count("Satz mit Inhalt.") >= 300
    assert 5000 < len(content) < 6200  # gekappt bei 6000 Zeichen Antworttext


def test_local_classifier_separates_offer_from_invitation() -> None:
    assert (
        classify_local(
            "Ihre Bewerbung",
            "Gerne laden wir Sie zu einem Vorstellungsgespräch ein.",
        )
        == EINLADUNG
    )
    # "Zusage" im Termin-Kontext ist eine Einladung, keine Stellenzusage.
    assert (
        classify_local(
            "Ihre Bewerbung",
            "Vielen Dank für Ihre Zusage zum Vorstellungsgespräch am 3. Dezember.",
        )
        == EINLADUNG
    )
    assert (
        classify_local(
            "Ihre Bewerbung",
            "Wir freuen uns, Ihnen mitzuteilen, dass Sie die Stelle erhalten. "
            "Den Arbeitsvertrag finden Sie im Anhang.",
        )
        == ZUSAGE
    )
    assert classify_local("Ihre Bewerbung", "Im Anhang der Vertragsentwurf.") == ZUSAGE
    # Betreff "Zusage", im Text aber nur ein Termin: Einladung.
    assert (
        classify_local("Zusage", "Gerne bestätigen wir Ihnen den Termin am Montag.")
        == EINLADUNG
    )
    # Eine Einladung mit Terminvorschlag bleibt eine Einladung, auch wenn sie
    # den Vertrag nur erwähnt.
    assert (
        classify_local(
            "Kennenlernen",
            "Wir möchten Sie gerne kennenlernen und laden Sie zu einem Gespräch ein.",
        )
        == EINLADUNG
    )


def test_contact_from_page_reads_only_the_text(tmp_path) -> None:
    def send(url, payload, headers, timeout):
        assert "erfinde" in payload["messages"][0]["content"]
        return {
            "choices": [
                {
                    "message": {
                        "content": (
                            '{"ansprechperson": "Kevin Verling", '
                            '"email": "verling@avoris.li"}'
                        )
                    }
                }
            ]
        }

    client = AiClient(_settings(tmp_path), transport=send)
    assert client.contact_from_page(
        "Deine Ansprechperson Kevin Verling, verling@avoris.li",
        portal="ostjob.ch",
        company="avoris.li",
    ) == ("verling@avoris.li", "Herr Verling")


def test_contact_from_page_rejects_portal_and_garbage(tmp_path) -> None:
    def send(url, payload, headers, timeout):
        return {
            "choices": [
                {
                    "message": {
                        "content": (
                            '{"ansprechperson": "wir freuen uns", '
                            '"email": "info@ostjob.ch"}'
                        )
                    }
                }
            ]
        }

    client = AiClient(_settings(tmp_path), transport=send)
    assert client.contact_from_page("Kontakt", portal="ostjob.ch") == ("", "")


def test_contact_from_page_without_ai(tmp_path) -> None:
    def fail(*args, **kwargs):
        raise AssertionError("ohne KI darf nicht gefragt werden")

    client = AiClient(_settings(tmp_path, enabled=False), transport=fail)
    assert client.contact_from_page("Kontakt: Kevin Verling") == ("", "")


def test_contact_excerpt_keeps_the_contact_section(tmp_path) -> None:
    seen = {}

    def send(url, payload, headers, timeout):
        seen["user"] = payload["messages"][1]["content"]
        return {"choices": [{"message": {"content": "{}"}}]}

    client = AiClient(_settings(tmp_path), transport=send)
    filler = "Ähnliche Stellen und Werbung. " * 1200
    client.contact_from_page(
        filler + " Deine Ansprechperson Kevin Verling, verling@avoris.li",
        portal="ostjob.ch",
    )
    assert "verling@avoris.li" in seen["user"]


def test_synonyms_are_cleaned_and_deduplicated(tmp_path) -> None:
    seen: dict = {}

    def send(url, payload, headers, timeout):
        seen["user"] = payload["messages"][1]["content"]
        return {
            "choices": [
                {
                    "message": {
                        "content": (
                            '{"synonyme": ["Kommissionierung", "kommissionierung", '
                            '"Lager", "Warenannahme, Stapeln", "", "Versand"]}'
                        )
                    }
                }
            ]
        }

    client = AiClient(_settings(tmp_path), transport=send)
    result = client.synonyms(["Lager", "Disposition"], "Fähigkeiten")
    # Doppelte und leere Einträge fallen weg, Komma-Einträge werden geteilt.
    assert result == ["Kommissionierung", "Warenannahme", "Stapeln", "Versand"]
    assert "Fähigkeiten" in seen["user"]
    assert "Lager" in seen["user"]


def test_synonyms_without_ai_make_no_request(tmp_path) -> None:
    def fail(*args, **kwargs):
        raise AssertionError("ohne KI darf nicht gefragt werden")

    client = AiClient(_settings(tmp_path, enabled=False), transport=fail)
    assert client.synonyms(["Lager"]) == []


def test_synonyms_accepts_a_comma_string(tmp_path) -> None:
    def send(url, payload, headers, timeout):
        return {
            "choices": [
                {"message": {"content": '{"synonyme": "Kommissionierung, Warenannahme"}'}}
            ]
        }

    client = AiClient(_settings(tmp_path), transport=send)
    assert client.synonyms(["Lager"]) == ["Kommissionierung", "Warenannahme"]


def test_synonyms_reports_connection_errors(tmp_path) -> None:
    def send(url, payload, headers, timeout):
        raise urllib.error.URLError("offline")

    client = AiClient(_settings(tmp_path), transport=send)
    with pytest.raises(ValueError) as error:
        client.synonyms(["Lager"])
    assert "Keine Verbindung" in str(error.value)


def test_synonyms_reports_unusable_answers(tmp_path) -> None:
    def send(url, payload, headers, timeout):
        return {"choices": [{"message": {"content": "keine Liste"}}]}

    client = AiClient(_settings(tmp_path), transport=send)
    with pytest.raises(ValueError):
        client.synonyms(["Lager"])


def test_contact_from_page_titles_name_from_the_lists(tmp_path) -> None:
    def send(url, payload, headers, timeout):
        return {
            "choices": [
                {
                    "message": {
                        "content": (
                            '{"ansprechperson": "Steven Müller", '
                            '"email": "hr@zuendoptics.com"}'
                        )
                    }
                }
            ]
        }

    client = AiClient(_settings(tmp_path), transport=send)
    assert client.contact_from_page("...", portal="ostjob.ch") == (
        "hr@zuendoptics.com",
        "Herr Müller",
    )


def test_contact_from_page_finds_the_name_next_to_the_address(tmp_path) -> None:
    page = (
        "Sende unserem Personalleiter, Steven Müller, gerne deine Unterlagen "
        "per E-Mail an: HR@zuendoptics.com"
    )

    def send(url, payload, headers, timeout):
        return {
            "choices": [
                {"message": {"content": '{"ansprechperson": "", "email": "HR@zuendoptics.com"}'}}
            ]
        }

    client = AiClient(_settings(tmp_path), transport=send)
    assert client.contact_from_page(page, portal="ostjob.ch") == (
        "HR@zuendoptics.com",
        "Herr Müller",
    )


def test_contact_from_page_ignores_names_from_a_previous_sentence(tmp_path) -> None:
    page = (
        "Ihr Geschäftsführer ist Hans Meier. Bewerbungen bitte an "
        "hr@firma.ch."
    )

    def send(url, payload, headers, timeout):
        return {
            "choices": [
                {"message": {"content": '{"ansprechperson": "", "email": "hr@firma.ch"}'}}
            ]
        }

    client = AiClient(_settings(tmp_path), transport=send)
    assert client.contact_from_page(page, portal="ostjob.ch") == ("hr@firma.ch", "")


def _digest_transport(person: str, email: str = "hr@firma.ch"):
    def send(url, payload, headers, timeout):
        return {
            "choices": [
                {
                    "message": {
                        "content": (
                            '{"titel": "Speditionskaufmann", '
                            '"beschreibung": "Disposition und Lager", '
                            f'"kontakt_email": "{email}", '
                            f'"ansprechperson": "{person}"}}'
                        )
                    }
                }
            ]
        }

    return send


def test_job_digest_keeps_the_full_job_title(tmp_path) -> None:
    job = _job()
    job.title = "Sachbearbeiter Innendienst mit Französischkenntnissen 100%"
    # Das Modell antwortet absichtlich nur mit der kurzen Berufsbezeichnung.
    client = AiClient(_settings(tmp_path), transport=_digest_transport(""))

    digest = client.job_digest(job)

    assert digest.title == (
        "Sachbearbeiter Innendienst mit Französischkenntnissen 100%"
    )


def test_job_digest_titles_name_from_the_lists(tmp_path) -> None:
    client = AiClient(_settings(tmp_path), transport=_digest_transport("Steven Müller"))
    digest = client.job_digest(_job())
    assert digest.contact_name == "Herr Müller"


def test_job_digest_keeps_ambiguous_names_without_title(tmp_path) -> None:
    client = AiClient(_settings(tmp_path), transport=_digest_transport("Andrea Meier"))
    digest = client.job_digest(_job())
    assert digest.contact_name == "Andrea Meier"


def _portal_transport(content: str):
    def send(url, payload, headers, timeout):
        return {"choices": [{"message": {"content": content}}]}

    return send


def test_application_portal_reads_ai_answer(tmp_path) -> None:
    yes = AiClient(
        _settings(tmp_path),
        transport=_portal_transport('{"bewerberportal": true}'),
    )
    assert yes.application_portal("Bewerbung über unser Bewerberportal") is True
    no = AiClient(
        _settings(tmp_path),
        transport=_portal_transport('{"bewerberportal": false}'),
    )
    assert no.application_portal("Bewerbung per E-Mail an hr@firma.ch") is False


def test_application_portal_without_ai_is_open(tmp_path) -> None:
    client = AiClient(
        _settings(tmp_path, enabled=False),
        transport=_portal_transport('{"bewerberportal": true}'),
    )
    assert client.application_portal("Bewerberportal") is None


def test_cover_letter_prompt_forbids_an_own_salary(tmp_path) -> None:
    # Die Lohnvorstellung setzt das Programm mit der Zahl aus dem Profil ein;
    # die KI nennt keinen eigenen Lohn.
    calls: list = []
    client = AiClient(
        _settings(tmp_path),
        transport=_answering('{"anschreiben": "Sehr geehrte Damen und Herren"}', calls),
    )

    client.cover_letter(
        {
            "vorname": "Dominik",
            "nachname": "Kung",
            "werdegang": "2014–2026: Shipping Officer, Beispiel AG",
        },
        _job(),
    )

    system = calls[0]["messages"][0]["content"]
    assert "Nenne keinen Lohn, kein Gehalt" in system
    assert "setzt das Programm mit der Zahl aus dem Profil selbst ein" in system


def test_asks_for_salary_reads_ai_answer(tmp_path) -> None:
    yes = AiClient(
        _settings(tmp_path),
        transport=_portal_transport('{"gehaltsvorstellung": true}'),
    )
    assert yes.asks_for_salary("Bitte mit Gehaltsvorstellung.") is True
    no = AiClient(
        _settings(tmp_path),
        transport=_portal_transport('{"gehaltsvorstellung": false}'),
    )
    assert no.asks_for_salary("Wir zahlen CHF 6'000 im Monat.") is False


def test_asks_for_salary_without_ai_is_open(tmp_path) -> None:
    client = AiClient(
        _settings(tmp_path, enabled=False),
        transport=_portal_transport('{"gehaltsvorstellung": true}'),
    )
    assert client.asks_for_salary("Bitte mit Gehaltsvorstellung.") is None
