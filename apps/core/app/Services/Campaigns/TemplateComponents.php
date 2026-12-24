<?php

namespace App\Services\Campaigns;

use App\Models\MessageTemplate;

/** Fills a template the way Meta wants it: header image, text and link buttons. */
final class TemplateComponents
{
    /**
     * @param  list<string|null>  $variables  values for {{1}}, {{2}}, …
     * @return list<array<string, mixed>>
     */
    public static function for(MessageTemplate $template, array $variables, ?string $headerImage): array
    {
        $templateComponents = is_string($template->components)
            ? json_decode($template->components, true)
            : ($template->components ?? []);

        $bodyText = '';
        $hasImageHeader = false;

        foreach ($templateComponents ?: [] as $comp) {
            $type = strtoupper($comp['type'] ?? '');
            if ($type === 'BODY') {
                $bodyText = $comp['text'] ?? '';
            } elseif ($type === 'HEADER' && strtoupper($comp['format'] ?? '') === 'IMAGE') {
                $hasImageHeader = true;
            }
        }

        // Count matches of {{...}} in body text
        preg_match_all('/\{\{([^}]+)\}\}/', $bodyText, $matches);
        $expectedBodyParamCount = count($matches[0] ?? []);

        $slicedVars = array_slice($variables, 0, $expectedBodyParamCount);

        $bodyParameters = [];
        foreach ($slicedVars as $index => $var) {
            $param = [
                'type' => 'text',
                'text' => (string) $var,
            ];
            $placeholderName = trim($matches[1][$index] ?? '');
            if (! empty($placeholderName) && ! ctype_digit($placeholderName)) {
                $param['parameter_name'] = $placeholderName;
            }
            $bodyParameters[] = $param;
        }

        $components = [];

        // 1. Header Image (if template has IMAGE header and URL exists)
        if ($hasImageHeader && ! empty($headerImage)) {
            $components[] = [
                'type' => 'header',
                'parameters' => [
                    [
                        'type' => 'image',
                        'image' => [
                            'link' => $headerImage,
                        ],
                    ],
                ],
            ];
        }

        // 2. Body Parameters (only add if template expects > 0 body params)
        if ($expectedBodyParamCount > 0 && ! empty($bodyParameters)) {
            $components[] = [
                'type' => 'body',
                'parameters' => $bodyParameters,
            ];
        }

        // 3. Button Parameters (URL buttons with {{1}} placeholders)
        foreach ($templateComponents ?: [] as $component) {
            $type = strtoupper($component['type'] ?? '');
            if ($type !== 'BUTTONS' || empty($component['buttons'])) {
                continue;
            }

            foreach ($component['buttons'] as $buttonIndex => $button) {
                $buttonType = strtoupper($button['type'] ?? '');
                if ($buttonType !== 'URL') {
                    continue;
                }

                $url = $button['url'] ?? '';
                preg_match_all('/\{\{\s*([^}]+)\s*\}\}/', $url, $urlMatches);

                if (empty($urlMatches[1])) {
                    continue;
                }

                $buttonParams = [];
                foreach ($urlMatches[1] as $urlParamIndex => $paramName) {
                    $buttonVarIndex = $expectedBodyParamCount + $urlParamIndex;
                    if (isset($variables[$buttonVarIndex])) {
                        $buttonParams[] = [
                            'type' => 'text',
                            'text' => (string) $variables[$buttonVarIndex],
                        ];
                    }
                }

                if (! empty($buttonParams)) {
                    $components[] = [
                        'type' => 'button',
                        'sub_type' => 'url',
                        'index' => (string) $buttonIndex,
                        'parameters' => $buttonParams,
                    ];
                }
            }
        }

        return $components;
    }
}
