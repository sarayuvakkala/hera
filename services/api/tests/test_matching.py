import pytest

from app.matching import (
    addressed_to_hera,
    check_sos,
    detect_command,
    is_wake,
    matches_phrase,
    parse_yes_no,
    phonetic_key,
    phrase_score,
    same_word,
    validate_enrollment,
)

# distinctive on purpose: a natural sentence would trigger the alarm by accident
SAFE = "amma kal neeli saree dhulwa dena"
SAFE_DEV = "अम्मा कल नीली साड़ी धुलवा देना"
WAKE = "chalo meera ride shuru karo"


# --- sound key ----------------------------------------------------------------
@pytest.mark.parametrize(
    "a, b",
    [
        ("minute", "मिनट"),
        ("pahunch", "पहुँच"),
        ("jaungi", "जाऊँगी"),
        ("cancel", "कैंसल"),
        ("help", "हेल्प"),
        ("hera", "हेरा"),
        ("hera", "हीरा"),
        ("dus", "दस"),
        ("main", "मैं"),
        ("madad", "मदद"),
    ],
)
def test_the_same_word_in_two_scripts_has_the_same_sound_key(a, b):
    assert phonetic_key(a) == phonetic_key(b) != ""


def test_different_words_do_not_collapse_together():
    assert not same_word("left", "right")
    assert not same_word("stop", "go")
    assert not same_word("amma", "bhai")
    assert same_word("main", "mein")
    assert same_word("dus", "das")


def test_kannada_script_has_no_sound_key_and_only_matches_exactly():
    assert phonetic_key("ಹೌದು") == ""
    assert same_word("ಹೌದು", "ಹೌದು")
    assert not same_word("ಹೌದು", "ಸರಿ")


# --- her phrases ----------------------------------------------------------------
def test_the_exact_phrase_matches():
    assert phrase_score(SAFE, SAFE) == 100
    assert matches_phrase(SAFE, SAFE)


def test_the_phrase_matches_inside_a_longer_sentence():
    assert matches_phrase("arre amma kal neeli saree dhulwa dena aur dudh bhi le aana", SAFE)


def test_a_misheard_word_still_matches():
    assert matches_phrase("amma kal nili saree dhulva dena", SAFE)
    assert matches_phrase("amma kal neeli sari dhulwa dena", SAFE)


@pytest.mark.parametrize("utterance", [SAFE_DEV, "अम्मा कल नीली साडी धुलवा देना"])  # 2nd: nukta dropped
def test_a_devanagari_phrase_matches_english_letters(utterance):
    assert matches_phrase(utterance, SAFE)


def test_an_english_letters_phrase_matches_devanagari():
    assert matches_phrase(SAFE, SAFE_DEV)


def test_one_word_of_the_phrase_never_matches():
    # a false match raises a silent alarm: a single word must not be enough
    assert not matches_phrase("amma", SAFE)
    assert not matches_phrase("amma kal", SAFE)
    assert not matches_phrase("dhulwa", SAFE)


def test_the_words_in_the_wrong_order_do_not_match():
    assert not matches_phrase("dena dhulwa saree neeli kal amma", SAFE)


def test_the_words_scattered_through_a_long_sentence_do_not_match():
    scattered = "amma bola kal bahut der se neeli saree ka wait kar raha tha dhulwa dena"
    assert phrase_score(scattered, SAFE) < 80
    assert not matches_phrase(scattered, SAFE)


def test_unrelated_speech_does_not_match():
    assert not matches_phrase("turn left at the temple", SAFE)
    assert not matches_phrase("इंदिरानगर मेट्रो जाना है", SAFE)
    assert not matches_phrase("", SAFE)
    assert phrase_score(SAFE, "") == 0


def test_eighty_percent_of_the_words_is_enough_and_less_is_not():
    assert matches_phrase("chalo meera ride shuru", WAKE)  # 4 of 5 words = 80%
    assert not matches_phrase("chalo meera ride", WAKE)  # 3 of 5 = 60%


def test_a_phrase_under_three_words_never_matches():
    assert not matches_phrase("chalo meera", "chalo meera")
    assert not matches_phrase("hera", "hera")


def test_wake_phrase_helper():
    assert is_wake("chalo mera ride shuru karo", WAKE)
    assert not is_wake("amma main dus minute mein pahunch jaungi", WAKE)


EVERYDAY_RIDE_TALK = [
    "इंदिरानगर मेट्रो जाना है", "यहाँ रोक दीजिए, मुझे उतरना है", "बाएं मुड़िए", "सीधे चलिए", "कितना होगा",
    "मीटर से चलिए", "आप गलत रास्ते पर जा रहे हैं", "मुझे अगले सिग्नल के पास छोड़ दीजिए",
    "turn left at the temple", "stop here please", "how much will it be", "go straight", "please use the meter",
    "main das minute mein pahunch jaungi", "chalo chalte hain", "ride shuru karo bhaiya", "amma ko phone karna hai",
    "mera stop aa gaya", "minute ruko", "meera ko call karo", "bas aur dus minute", "main yahin utar jaungi",
    "traffic bahut hai", "kal main office jaungi", "mujhe station jaana hai", "dus rupaye chhut hai kya",
    "can you drop me at the metro", "I will pay by cash", "ಇಲ್ಲಿ ನಿಲ್ಲಿಸಿ", "ಎಷ್ಟು ಆಗುತ್ತದೆ",
]


@pytest.mark.parametrize("text", EVERYDAY_RIDE_TALK)
def test_ordinary_ride_talk_never_triggers_anything(text):
    assert not matches_phrase(text, SAFE)
    assert not matches_phrase(text, SAFE_DEV)
    assert not matches_phrase(text, WAKE)
    assert check_sos(text, SAFE) is None
    assert detect_command(text) is None


# --- Hera help / Hera cancel -------------------------------------------------------
@pytest.mark.parametrize(
    "text",
    ["Hera help", "hera, help!", "हेरा मदद", "हेरा हेल्प", "Hera help me please", "hey hera help",
     "help hera", "हीरा मदद", "hira help", "Hera sahayata", "Hera bachao", "Hera no help",
     "Hera help cancel"],
)
def test_hera_help(text):
    assert detect_command(text) == "help"


@pytest.mark.parametrize(
    "text",
    ["Hera cancel", "hera, cancel!", "हेरा कैंसल", "हेरा रद्द", "hera cancel karo", "hey Hera cancel that",
     "Hera radd karo"],
)
def test_hera_cancel(text):
    assert detect_command(text) == "cancel"


@pytest.mark.parametrize(
    "text",
    ["help", "cancel", "Hera", "", "मदद", "the helpful hera", "Hera turn left", "stop here please"],
)
def test_the_command_word_must_come_with_hera(text):
    assert detect_command(text) is None


@pytest.mark.parametrize("text", ["Hera don't cancel", "Hera, do not cancel", "हेरा cancel मत करो", "never Hera cancel"])
def test_a_negated_cancel_never_cancels(text):
    assert detect_command(text) is None


def test_help_is_never_blocked_by_a_negation():
    assert detect_command("Hera, I don't know, help") == "help"


def test_the_silent_alarm_is_help_or_the_safe_phrase():
    assert check_sos("Hera help", SAFE) == "help"
    assert check_sos("amma kal neeli saree dhulwa dena", SAFE) == "safe_phrase"
    assert check_sos("अम्मा कल नीली साड़ी धुलवा देना", SAFE) == "safe_phrase"
    assert check_sos("Hera cancel", SAFE) is None
    assert check_sos("turn left here", SAFE) is None
    assert check_sos("amma kal", SAFE) is None


def test_a_too_short_safe_phrase_cannot_trigger_the_alarm():
    assert check_sos("amma ok", "amma ok") is None


# --- yes / no ----------------------------------------------------------------------
@pytest.mark.parametrize(
    "text",
    ["haan", "हाँ", "हां", "ha", "Yes", "yes please", "OK!", "okay", "ok", "haudu", "ಹೌदು".replace("द", "ದ"),
     "sari", "ಸರಿ", "theek hai", "sab theek hai", "ठीक है", "सब ठीक है", "ji haan", "bilkul sahi hai",
     "no problem", "koi baat nahi", "कोई बात नहीं", "sure", "yeah", "aayitu", "ಆಯಿತು"],
)
def test_yes(text):
    assert parse_yes_no(text) == "yes"


@pytest.mark.parametrize(
    "text",
    ["nahi", "नहीं", "नही", "no", "nope", "illa", "ಇಲ್ಲ", "beda", "ಬೇಡ", "galat", "गलत", "theek nahi",
     "ठीक नहीं", "not okay", "not ok", "sari illa", "ಸರಿ ಇಲ್ಲ", "safe nahi", "ok nahi", "nahin"],
)
def test_no(text):
    assert parse_yes_no(text) == "no"


@pytest.mark.parametrize(
    "text",
    ["", "   ", "maybe", "haan nahi", "no yes", "nahi theek hai", "turn left", "kitna hoga",
     "I think we should turn left at the next signal please okay"],
)
def test_unclear_answers_are_not_guessed(text):
    assert parse_yes_no(text) is None


# --- recording her phrases ----------------------------------------------------------
def three(text):
    return [text, text, text]


def test_good_recordings_are_accepted_and_the_middle_one_is_stored():
    result = validate_enrollment(
        ["chalo meera ride shuru karo", "chalo meera ride shuru karo", "chalo mera ride shuru karo"],
        three(SAFE),
    )
    assert result.accepted
    assert result.wake_text == "chalo meera ride shuru karo"
    assert result.safe_text == SAFE
    assert result.reason is None


def test_devanagari_recordings_are_accepted():
    result = validate_enrollment(three("चलो मीरा राइड शुरू करो"), three(SAFE_DEV))
    assert result.accepted
    assert result.safe_text == SAFE_DEV


def test_stored_phrases_match_later_speech_in_either_script():
    result = validate_enrollment(three("चलो मीरा राइड शुरू करो"), three(SAFE_DEV))
    assert matches_phrase("chalo meera ride shuru karo", result.wake_text)
    assert matches_phrase(SAFE, result.safe_text)


@pytest.mark.parametrize("wake", [three("chalo meera"), three("hera"), three("ride shuru")])
def test_a_phrase_under_three_words_is_rejected(wake):
    result = validate_enrollment(wake, three(SAFE))
    assert not result.accepted
    assert result.reason == "too_short"
    assert result.detail.startswith("wake")


def test_a_short_safe_phrase_is_rejected_too():
    result = validate_enrollment(three(WAKE), three("amma ok"))
    assert (result.accepted, result.reason) == (False, "too_short")
    assert result.detail.startswith("safe")


def test_recordings_that_disagree_are_rejected():
    result = validate_enrollment(
        ["chalo meera ride shuru karo", "amma kal neeli saree", "turn left at the temple"],
        three(SAFE),
    )
    assert (result.accepted, result.reason) == (False, "not_consistent")


def test_one_bad_recording_out_of_three_is_tolerated_and_the_two_that_agree_win():
    result = validate_enrollment(
        three(SAFE)[:2] + ["haan theek hai chalo"],
        three(WAKE),
    )
    assert result.accepted and result.wake_text == SAFE


def test_three_recordings_that_all_differ_are_rejected():
    result = validate_enrollment(
        [SAFE, "mausam bahut accha hai aaj", "kal office jaana hai mujhe"],
        three(WAKE),
    )
    assert (result.accepted, result.reason, result.field) == (False, "not_consistent", "wake")


@pytest.mark.parametrize("wake", [[], [WAKE, WAKE], [WAKE] * 4])
def test_the_wrong_number_of_recordings_is_rejected(wake):
    result = validate_enrollment(wake, three(SAFE))
    assert (result.accepted, result.reason) == (False, "not_consistent")


@pytest.mark.parametrize("wake", [[WAKE, "", WAKE], [WAKE, "   ", WAKE]])
def test_one_empty_recording_is_tolerated(wake):
    assert validate_enrollment(wake, three(SAFE)).accepted


@pytest.mark.parametrize("wake", [["", "", WAKE], [WAKE, "  ", ""], ["", "", ""]])
def test_two_or_more_empty_recordings_are_rejected(wake):
    result = validate_enrollment(wake, three(SAFE))
    assert (result.accepted, result.reason, result.field) == (False, "not_consistent", "wake")


def test_a_rejection_says_which_phrase_and_why_in_a_fixed_sentence():
    result = validate_enrollment(three(WAKE), three("main das minute mein pahunch jaungi"))
    assert (result.accepted, result.field, result.cause) == (False, "safe", "everyday")
    assert "safe phrase" in result.message and "everyday" in result.message
    assert "pahunch" not in result.message  # never what she said
    wake_safe = validate_enrollment(three("amma kal neeli saree"), three(SAFE))
    assert (wake_safe.field, wake_safe.cause) == ("safe", "alike_wake_safe")
    assert "wake phrase and safe phrase" in wake_safe.message


def test_a_wake_phrase_too_like_the_safe_phrase_is_rejected():
    result = validate_enrollment(three("amma kal neeli saree"), three(SAFE))
    assert (result.accepted, result.reason) == (False, "too_similar")
    assert "alike" in result.detail


def test_the_same_phrase_for_both_is_rejected():
    assert validate_enrollment(three(WAKE), three(WAKE)).reason == "too_similar"


@pytest.mark.parametrize("phrase", ["hera help me please", "hera cancel kar do ji", "haan theek hai ok"])
def test_a_phrase_that_clashes_with_a_built_in_command_is_rejected(phrase):
    result = validate_enrollment(three(phrase), three(SAFE))
    assert (result.accepted, result.reason) == (False, "too_similar")
    assert "built-in" in result.detail


def test_the_reasons_are_exactly_the_ones_in_the_api_contract():
    from app.models import PhrasesResponse

    allowed = set(PhrasesResponse.model_fields["reason"].annotation.__args__[0].__args__)
    for case in (
        validate_enrollment(three("chalo meera"), three(SAFE)),
        validate_enrollment([], three(SAFE)),
        validate_enrollment(three("amma main dus minute mein"), three(SAFE)),
    ):
        assert case.reason in allowed


# --- a safe phrase must not be everyday speech ------------------------------------
def test_the_old_example_safe_phrase_is_rejected_as_everyday_speech():
    # "I'll be there in ten minutes" is something she says anyway: it would raise a silent alarm
    result = validate_enrollment(three(WAKE), three("amma main dus minute mein pahunch jaungi"))
    assert (result.accepted, result.reason) == (False, "too_similar")
    assert "everyday" in result.detail


def test_saying_the_everyday_version_of_a_phrase_would_have_triggered_the_alarm():
    # documents why the rule exists: 6 of the 7 words is already enough for the 80% rule
    old = "amma main dus minute mein pahunch jaungi"
    assert matches_phrase("main das minute mein pahunch jaungi", old)


def test_every_everyday_sentence_is_rejected_as_a_safe_phrase():
    from app.matching import EVERYDAY_PHRASES

    for sentence in EVERYDAY_PHRASES:
        if len(sentence.split()) < 3:
            continue
        result = validate_enrollment(three(WAKE), three(sentence))
        assert not result.accepted, sentence


def test_a_distinctive_phrase_in_either_script_is_not_everyday_speech():
    assert validate_enrollment(three(WAKE), three(SAFE)).accepted
    assert validate_enrollment(three("चलो मीरा राइड शुरू करो"), three(SAFE_DEV)).accepted


# --- strict yes/no: answering a question Hera just asked --------------------------------
@pytest.mark.parametrize(
    "text, answer",
    [("haan", "yes"), ("haan ji", "yes"), ("yes please", "yes"), ("हां जी", "yes"), ("sab theek hai", "yes"),
     ("OK sir", "yes"), ("bilkul sahi hai", "yes"), ("no problem", "yes"), ("nahi", "no"),
     ("nahi bhaiya", "no"), ("theek nahi hai", "no"), ("not okay", "no"), ("ಬೇಡ ಸರ್", "no"), ("ಹೌದು", "yes")],
)
def test_strict_accepts_real_answers(text, answer):
    assert parse_yes_no(text, strict=True) == answer


@pytest.mark.parametrize(
    "text",
    ["ಟ್ರಾಫಿಕ್ ಇಲ್ಲ", "traffic nahi", "no traffic", "haan bhaiya left lo", "yes the road is blocked",
     "pani nahi hai", "meter nahi chalu", "haan nahi"],
)
def test_strict_ignores_sentences_that_only_contain_a_yes_or_no_word(text):
    assert parse_yes_no(text, strict=True) is None


def test_the_loose_mode_is_unchanged():
    assert parse_yes_no("traffic nahi") == "no"
    assert parse_yes_no("ಟ್ರಾಫಿಕ್ ಇಲ್ಲ") == "no"


# --- speech addressed to Hera is never for the driver ------------------------------------
@pytest.mark.parametrize(
    "text", ["Hera help", "Hera cancel", "Hera don't cancel", "हेरा मदद", "Hera, I don't know, help", "never Hera cancel"]
)
def test_speech_addressed_to_hera(text):
    assert addressed_to_hera(text)


@pytest.mark.parametrize("text", ["turn left here", "cancel the order", "I need help finding it", "Hera", "", "सीधे चलिए"])
def test_ordinary_speech_is_not_addressed_to_hera(text):
    assert not addressed_to_hera(text)


# --- matching by sound: real speech is misheard word by word -------------------------------------
from app.matching import sound_score  # noqa: E402

MISHEARD = [  # what the speech-to-text really returns for one spoken "Amma main start hui"
    "अम्मा मैं स्टार्ट हुई", "Amma main start hui", "मॉम एंड स्टार्ट हुई", "Amen start hui", "Amma mein starthui",
]


@pytest.mark.parametrize("heard", MISHEARD)
def test_a_misheard_take_of_a_short_phrase_still_matches_by_sound(heard):
    assert matches_phrase(heard, "Amma mein start hui") is True


def test_takes_misheard_word_by_word_are_accepted_as_one_phrase_at_setup():
    result = validate_enrollment(
        ["अम्मा मैं स्टार्ट हुई", "मॉम एंड स्टार्ट हुई", "Amma mein starthui"],
        three(SAFE),
    )
    assert result.accepted, result.detail


@pytest.mark.parametrize("sentence", [
    "main das minute mein pahunch jaungi", "mujhe indiranagar metro jaana hai", "bhaiya meter se chalo",
    "kitna hua bhaiya", "amma main aa rahi hoon", "start the ride please", "मौसम आज बहुत अच्छा है", "ಟ್ರಾಫಿಕ್ ಇಲ್ಲ",
])
def test_unrelated_sentences_never_match_a_phrase_by_sound(sentence):
    for phrase in ("chalo meera ride shuru karo", "amma kal neeli saree dhulwa dena", "Amma mein start hui", "shaam ko chai peene chalenge"):
        assert matches_phrase(sentence, phrase) is False, (sentence, phrase, sound_score(sentence, phrase))


def test_a_short_skeleton_or_a_script_with_no_sound_key_never_matches_by_sound():
    assert sound_score("aa oo ee", "aa oo ee") == 0.0  # no consonants to compare
    assert sound_score("ಇಲ್ಲಿ ನಿಲ್ಲಿಸಿ ಬೇಗ", "ಇಲ್ಲಿ ನಿಲ್ಲಿಸಿ ಬೇಗ") == 0.0  # Kannada script: exact word matching only


def test_two_different_phrases_do_not_agree_by_sound():
    from app import config
    from app.matching import _agree

    assert _agree("chalo meera ride shuru karo", "amma kal neeli saree dhulwa dena") < config.PHRASE_MATCH_MIN
