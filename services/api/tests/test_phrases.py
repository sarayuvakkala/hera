import pytest

from app.phrases import PHRASES, SYSTEM_LINES, match_fixed_phrase, normalize


def key_of(text):
    phrase = match_fixed_phrase(text)
    return phrase.key if phrase else None


@pytest.mark.parametrize(
    "text, expected",
    [
        # the sentence that machine translation once got wrong
        ("यहाँ रोक दीजिए, मुझे उतरना है", "get_off"),
        ("Please stop here, I need to get off", "get_off"),
        ("I want to get off here", "get_off"),
        ("utarna hai mujhe", "get_off"),
        ("stop here please", "stop_here"),
        ("यहां रोको", "stop_here"),
        ("yahan roko bhaiya", "stop_here"),
        ("रोको!", "stop"),
        ("Stop", "stop"),
        ("आप गलत रास्ते पर जा रहे हैं", "wrong_way"),
        ("this is the wrong way", "wrong_way"),
        ("मीटर से चलिए", "meter_on"),
        ("please turn on the meter", "meter_on"),
        ("कितना होगा?", "how_much"),
        ("How much", "how_much"),
        ("बाएं मुड़िए", "left"),
        ("Turn left", "left"),
        ("दाएं मुड़ो", "right"),
        ("turn right", "right"),
        ("सीधे चलिए", "straight"),
        ("go straight", "straight"),
        ("slow down please", "slow_down"),
        ("धीरे चलिए", "slow_down"),
    ],
)
def test_critical_phrases_match(text, expected):
    assert key_of(text) == expected


@pytest.mark.parametrize(
    "text",
    [
        "turn left at the temple",  # the extra words matter: don't reduce it to "turn left"
        "बाएं मुड़िए मंदिर के पास",
        "go to the bus stop",
        "how far is it",
        "I will pay 200 rupees",
        "",
        "   ",
        "इंदिरानगर मेट्रो जाना है",
    ],
)
def test_everything_else_goes_to_machine_translation(text):
    assert key_of(text) is None


@pytest.mark.parametrize(
    "text, expected",
    [
        ("don't stop here", "dont_stop"),
        ("Do not stop the auto", "dont_stop"),
        ("यहाँ मत रोको", "dont_stop"),
        ("रुकना मत", "dont_stop"),
    ],
)
def test_negated_stop_is_never_turned_into_stop(text, expected):
    assert key_of(text) == expected


@pytest.mark.parametrize("text", ["don't turn left", "नहीं बाएं मुड़ो", "never go straight"])
def test_negation_blocks_the_other_phrases(text):
    assert key_of(text) is None


def test_get_off_beats_stop_here():
    assert key_of("stop here, I need to get off") == "get_off"


def test_left_and_right_are_never_mixed_up():
    # बाएं (left) and दाएं (right) differ by one character: only exact matches count.
    assert key_of("बाएं मुड़ो") == "left"
    assert key_of("दाएं मुड़ो") == "right"
    assert key_of("दाए मुड़ो") is None  # a misheard nasal: let machine translation handle it
    assert key_of("बाए मुड़ो") is None


def test_chandrabindu_and_anusvara_spellings_are_the_same_word():
    assert key_of("बाएँ मुड़िए") == "left"  # what Sarvam's speech-to-text actually returned
    assert key_of("दाएँ मुड़ो") == "right"


def test_a_shorter_sentence_is_not_swallowed_by_a_longer_trigger():
    assert key_of("stop") == "stop"  # not "stop here"
    assert key_of("रोको") == "stop"


def test_go_straight_is_not_confused_with_turn_right():
    assert key_of("go straight") == "straight"


def test_normalize_keeps_devanagari_vowel_signs():
    # vowel signs survive; chandrabindu is written as anusvara on purpose (यहाँ -> यहां)
    assert normalize("यहाँ रोक दीजिए, मुझे उतरना है।") == "यहां रोक दीजिए मुझे उतरना है"
    assert normalize("Don't STOP!") == "dont stop"


def test_phrase_table_is_well_formed():
    keys = [p.key for p in PHRASES]
    assert len(keys) == len(set(keys))
    for p in PHRASES:
        assert p.kannada.strip()
        assert p.triggers
        assert p.match in ("contains", "whole")
        assert not p.verified  # flip only after a native Kannada speaker has checked it


def test_system_lines_have_text():
    for key, by_lang in SYSTEM_LINES.items():
        assert by_lang, key
        assert all(text.strip() for text in by_lang.values())
