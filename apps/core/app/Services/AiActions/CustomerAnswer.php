<?php

namespace App\Services\AiActions;

/**
 * Reads a customer's answer to "shall I go ahead?".
 *
 * Deliberately strict: every word must be a known yes (or no) word or a
 * harmless filler. "haan lekin address change karo" is neither, so nothing is
 * committed and the AI asks again. The language model is never consulted.
 */
final class CustomerAnswer
{
    private const YES = [
        'haan', 'han', 'haa', 'hn', 'ha', 'ji', 'jee', 'yes', 'yep', 'yeah', 'yup', 'ok', 'okay', 'confirm', 'confirmed',
        'theek', 'thik', 'theak', 'bilkul', 'done', 'sahi', 'ہاں', 'جی', 'ٹھیک', 'بالکل', 'کنفرم',
    ];

    private const NO = ['nahi', 'nahin', 'nai', 'nhi', 'no', 'nope', 'cancel', 'نہیں', 'نہ', 'کینسل'];

    private const FILLER = [
        'hai', 'he', 'hy', 'h', 'kar', 'karo', 'kardo', 'kr', 'krdo', 'do', 'dein', 'den', 'dain', 'please', 'plz', 'pls',
        'bhai', 'sir', 'it', 'chahiye', 'chaiye', 'thanks', 'shukriya', 'ہے', 'کر', 'دیں', 'دو', 'چاہیے', 'شکریہ',
    ];

    /** @return 'yes'|'no'|null */
    public static function read(?string $text): ?string
    {
        // A question is never an answer.
        if ($text === null || preg_match('/[?؟]/u', $text)) {
            return null;
        }

        $words = preg_split('/[^\p{L}\p{M}\p{N}]+/u', mb_strtolower($text), -1, PREG_SPLIT_NO_EMPTY) ?: [];
        $yes = array_intersect($words, self::YES) !== [];
        $no = array_intersect($words, self::NO) !== [];
        $onlyKnownWords = array_diff($words, self::YES, self::NO, self::FILLER) === [];

        return match (true) {
            ! $onlyKnownWords, $yes === $no => null,
            // "chahiye" alone means "I want it", but a yes needs a yes word.
            default => $yes ? 'yes' : 'no',
        };
    }
}
