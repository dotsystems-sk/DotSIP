# Language pack JSON

A language pack is one JSON file. An administrator uploads it in **Settings → Languages**. The program validates it and stores it in SQLite. The interface language menu then lists it.

The file is UTF-8 JSON. No comments. No trailing commas.

## Top level

| Field | Required | Meaning |
| --- | --- | --- |
| `format` | yes | Always the string `dotsip.language`. |
| `format_version` | yes | Integer. This document is version `1`. |
| `language` | yes | Identity of the language. |
| `ui` | yes | Strings for the web interface. |
| `voice` | no | Spoken language. Omitted means the voice stays English. |

Unknown top-level fields are rejected.

## `language`

| Field | Required | Rules |
| --- | --- | --- |
| `code` | yes | BCP 47 language tag, lowercase. Primary tag is 2 or 3 letters. One optional region: `cs`, `sk`, `en`, `de`, `fr`, `pt-br`. |
| `name` | yes | English name, shown in administration. 1–64 characters. |
| `native_name` | yes | Name in that language, shown in the interface dropdown. 1–64 characters. |

`code` is the identity. Uploading the same code again replaces that pack.

## `ui`

A flat object. Each key is a dotted string. Each value is a string.

Keys use lowercase ASCII segments separated by dots: `nav.calls`, `login.submit`. A value may contain `{name}` placeholders. The program fills those. The pack does not invent new placeholder names for a key that already exists in English.

Missing keys fall back to English. Extra keys are stored and ignored until the interface uses them.

The English pack is the catalog of keys. A custom pack does not have to repeat every key.

## `voice`

| Field | Required | Rules |
| --- | --- | --- |
| `language` | yes, if `voice` is present | Same shape as `language.code`. This is the language the agent speaks and listens in. |
| `greeting` | no | First sentence the agent says. Empty or omitted uses the English greeting. |

The interface dropdown does not change the voice. Voice language is a separate setting and defaults to English.

## Built-in languages

These five codes are created with the database and cannot be removed:

| Code | Dropdown label |
| --- | --- |
| `cs` | Čeština |
| `sk` | Slovenčina |
| `en` | English |
| `de` | Deutsch |
| `fr` | Français |

Uploading one of these codes replaces its strings. It does not add a second entry and it cannot delete the language. Any other accepted code is an imported language. Imported languages can be removed in administration. Removing one drops it from the menu.

## Example

```json
{
  "format": "dotsip.language",
  "format_version": 1,
  "language": {
    "code": "sk",
    "name": "Slovak",
    "native_name": "Slovenčina"
  },
  "ui": {
    "nav.overview": "Prehľad",
    "nav.calls": "História hovorov",
    "nav.languages": "Jazyky",
    "login.title": "Prihlásenie",
    "login.submit": "Prihlásiť sa",
    "login.username": "Používateľské meno",
    "login.password": "Heslo",
    "setup.title": "Nastavte aplikáciu",
    "setup.body": "Dokončite nastavenie v konzole.",
    "lang.choose": "Jazyk",
    "toast.saved": "Uložené",
    "toast.error": "Uloženie zlyhalo"
  },
  "voice": {
    "language": "sk",
    "greeting": "Dobrý deň. Ako vám môžem pomôcť?"
  }
}
```

A pack that only translates the interface omits `voice`:

```json
{
  "format": "dotsip.language",
  "format_version": 1,
  "language": {
    "code": "pl",
    "name": "Polish",
    "native_name": "Polski"
  },
  "ui": {
    "login.title": "Logowanie",
    "login.submit": "Zaloguj się"
  }
}
```

## Reject

The upload is refused, and nothing is written, when:

- the file is not JSON, or it is larger than 1 MB
- `format` or `format_version` does not match
- `language.code` is not a tag as defined above
- `name` or `native_name` is empty or longer than 64 characters
- `ui` is missing, is not an object, or any value is not a string
- a key is not a dotted lowercase ASCII key
- `voice` is present and `voice.language` is missing or invalid
- `voice.greeting` is present and is not a string
