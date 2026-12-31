"""Shared dataset validation for the local server, importer and analysis."""
import unicodedata
import wave

MAX_ITEMS = 10000
MAX_TEXT = 16000
MAX_MANIFEST = 8 * 1024 * 1024
MAX_WAV = 128 * 1024 * 1024


class ValidationError(ValueError):
    """Malformed study or audio data."""


def validate_id(value):
    """Stable nonblank identifier; the importer can restrict filename stems further."""
    if (not isinstance(value, str) or not 1 <= len(value) <= 120 or
            not value.strip() or not all(c.isprintable() for c in value)):
        raise ValidationError("Item ID must be nonblank printable text (1..120 characters).")
    return value


def validate_span(text, start, end, *, allow_split_combining=False):
    """An exact Unicode code-point span; do not normalize or guess word boundaries."""
    if not isinstance(text, str) or not 1 <= len(text) <= MAX_TEXT:
        raise ValidationError("Sentence length must be 1..16000 Unicode codepoints.")
    try:
        text.encode("utf-8")
    except UnicodeEncodeError:
        raise ValidationError("Sentence contains an invalid Unicode surrogate.") from None
    if (type(start) is not int or type(end) is not int or
            not 0 <= start < end <= len(text) or not text[start:end].strip()):
        raise ValidationError("Invalid nonempty target codepoint span (end excluded).")
    if not allow_split_combining and ((start and unicodedata.category(text[start]).startswith("M")) or
            (end < len(text) and unicodedata.category(text[end]).startswith("M"))):
        raise ValidationError("Target splits a combining mark from its base character.")
    return start, end


def validate_pcm_file(file):
    """Validate a seekable WAV from its start, including all declared PCM frames."""
    try:
        file.seek(0, 2)
        size = file.tell()
        if not 44 <= size <= MAX_WAV:
            raise ValidationError("WAV must be between 44 bytes and 128 MiB.")
        file.seek(0)
        with wave.open(file, "rb") as wav:
            channels = wav.getnchannels()
            width = channels * wav.getsampwidth()
            frames = wav.getnframes()
            if (wav.getcomptype() != "NONE" or channels < 1 or
                    wav.getsampwidth() not in (1, 2, 3, 4) or wav.getframerate() < 1 or
                    frames < 1 or frames * width > size):
                raise ValidationError("Expected complete nonempty uncompressed PCM WAV.")
            while frames:
                count = min(frames, max(1, 65536 // width))
                if len(wav.readframes(count)) != count * width:
                    raise ValidationError("WAV has truncated PCM data.")
                frames -= count
    except (wave.Error, EOFError, OverflowError) as err:
        raise ValidationError("Invalid PCM WAV: " + str(err)) from None
    finally:
        file.seek(0)
