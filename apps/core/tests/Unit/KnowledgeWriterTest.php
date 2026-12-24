<?php

use App\Services\AI\KnowledgeWriter;

test('each paragraph is a passage and keeps its heading', function () {
    $text = "Customer Guide\r\n\r\nPayment\r\nWe accept cash.\r\n\r\nReturns\n\nUnworn items can be returned within 10 days.\n\nواپسی دس دن میں ممکن ہے۔\n";

    expect(KnowledgeWriter::split($text))->toBe([
        "Customer Guide\n\nPayment\r\nWe accept cash.",
        "Returns\n\nUnworn items can be returned within 10 days.",
        'واپسی دس دن میں ممکن ہے۔',
    ]);
});

test('a long paragraph is cut after a sentence and never inside a word', function () {
    $words = array_map(fn ($i) => "word{$i}".($i % 9 === 0 ? '.' : ''), range(1, 400));
    $passages = KnowledgeWriter::split(implode(' ', $words));

    expect(count($passages))->toBeGreaterThan(4)
        ->and(array_unique(array_merge(...array_map(fn ($passage) => explode(' ', $passage), $passages))))->toHaveCount(400);
    foreach ($passages as $index => $passage) {
        expect(mb_strlen($passage))->toBeLessThanOrEqual(600)
            ->and(array_diff(explode(' ', $passage), $words))->toBe([]);
        if ($index < count($passages) - 1) {
            expect($passage)->toEndWith('.');
        }
    }
});

test('text without spaces, a lone heading and nothing at all', function () {
    expect(KnowledgeWriter::split(str_repeat('x', 2000)))->toHaveCount(4)
        ->and(KnowledgeWriter::split('Short'))->toBe(['Short'])
        ->and(KnowledgeWriter::split("  \n "))->toBe([]);
});
