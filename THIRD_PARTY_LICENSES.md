# Third-party Licences

What RAVISN is built with, and under which licence. The licence texts come with each package (`vendor/`, `node_modules/`, Python `site-packages`).

The Laravel application started from **zeromsg** by megoxv (MIT). Its notice is kept in [apps/core/LICENSE](apps/core/LICENSE).

## AI models

| Model | Use | Licence |
| :--- | :--- | :--- |
| [BAAI/bge-reranker-base](https://huggingface.co/BAAI/bge-reranker-base) | Re-ranks search results on our own server | MIT |
| [BAAI/bge-reranker-v2-m3](https://huggingface.co/BAAI/bge-reranker-v2-m3) | Optional multilingual re-ranker | Apache-2.0 |
| [Qwen/Qwen2.5-0.5B-Instruct](https://huggingface.co/Qwen/Qwen2.5-0.5B-Instruct) | Starting point of the team's intent model | Apache-2.0 |
| [intfloat/multilingual-e5-small](https://huggingface.co/intfloat/multilingual-e5-small) | Starting point of our own small intent model in `apps/agent/src/data/intent-model` | MIT |

### Data our own model was trained on

The data itself is not in this repository; `training/public_data.py` downloads it. Changes made: labels were mapped to ours, look-alikes removed, and some English messages rewritten in Roman Urdu by Gemini.

| Dataset | Licence |
| :--- | :--- |
| [Bitext customer support](https://huggingface.co/datasets/bitext/Bitext-customer-support-llm-chatbot-training-dataset) (Bitext Innovations; also on Kaggle) | CDLA-Sharing-1.0 |
| [CLINC150 out-of-scope](https://huggingface.co/datasets/clinc/clinc_oos) (Larson et al., 2019) | CC-BY-3.0 |
| [Hinglish retail intent](https://huggingface.co/datasets/Hari5115/hinglish-retail-intent-dataset) (Hari5115) | MIT |
| [Hinglish support intents India](https://huggingface.co/datasets/Sachin-099/hinglish-support-intents-india) (Sachin-099) | CC-BY-4.0 |
| [Pak Roman Urdu sentiment](https://huggingface.co/datasets/junaid008/pak_roman_urdu_sentiment) (junaid008; contains the UCI Roman Urdu set that is also on Kaggle) | CC-BY-4.0 |
| [Roman Urdu hate speech, RUHSOLD](https://huggingface.co/datasets/community-datasets/roman_urdu_hate_speech) (Rizwan, Shakeel and Karim, 2020) | MIT |
| [Roman Urdu Toxic Corpus](https://huggingface.co/datasets/hafiz-hassaan-saeed/Roman-Urdu-Toxic-Corpus) (Hafiz Hassaan Saeed) | CC-BY-4.0 |

Groq, Google Gemini, xAI and OpenAI are used as online services under their own terms; none of their models is part of this repository.

## Services in docker-compose.yml

| Software | Licence |
| :--- | :--- |
| PostgreSQL 16, pgvector | PostgreSQL License |
| Redis 7.2 | BSD-3-Clause (Redis 7.4 and later use other licences) |
| nginx | BSD-2-Clause |
| PHP 8.3 | PHP License 3.01 |
| Python 3.11 | PSF-2.0 |
| Ollama (optional) | MIT |

## Worth knowing

- `smalot/pdfparser` and `psycopg2-binary` are LGPL, and `lightningcss`, `certifi`, `tqdm` and `orjson` are (partly) MPL-2.0. They are used unchanged as separate libraries, which these licences allow. Changes to their own code would have to be published.
- `caniuse-lite` is CC-BY-4.0 data and is used only while building the website.

## PHP libraries (126)

| Library | Version | Licence |
| :--- | :--- | :--- |
| bacon/bacon-qr-code | v3.1.1 | BSD-2-Clause |
| brick/math | 1.0.0 | MIT |
| carbonphp/carbon-doctrine-types | 3.2.1 | MIT |
| clue/redis-protocol | v0.3.2 | MIT |
| clue/redis-react | v2.8.0 | MIT |
| dasprid/enum | 1.0.7 | BSD-2-Clause |
| dflydev/dot-access-data | v3.0.3 | MIT |
| doctrine/deprecations | 1.1.6 | MIT |
| doctrine/inflector | 2.1.0 | MIT |
| doctrine/lexer | 3.0.3 | MIT |
| dragonmantank/cron-expression | v3.6.0 | MIT |
| egulias/email-validator | 4.0.4 | MIT |
| evenement/evenement | v3.0.2 | MIT |
| firebase/php-jwt | v7.2.1 | BSD-3-Clause |
| fruitcake/php-cors | v1.4.0 | MIT |
| graham-campbell/result-type | v1.2.0 | MIT |
| guzzlehttp/guzzle | 7.15.5 | MIT |
| guzzlehttp/promises | 2.5.3 | MIT |
| guzzlehttp/psr7 | 2.13.1 | MIT |
| guzzlehttp/uri-template | v2.0.1 | MIT |
| inertiajs/inertia-laravel | v3.1.0 | MIT |
| jean85/pretty-package-versions | 2.1.1 | MIT |
| laravel/chisel | v0.1.1 | MIT |
| laravel/fortify | v1.37.2 | MIT |
| laravel/framework | v13.34.0 | MIT |
| laravel/passkeys | v0.2.1 | MIT |
| laravel/prompts | v0.3.24 | MIT |
| laravel/reverb | v1.11.1 | MIT |
| laravel/serializable-closure | v2.1.0 | MIT |
| laravel/socialite | v5.31.0 | MIT |
| laravel/tinker | v3.0.2 | MIT |
| laravel/wayfinder | v0.1.20 | MIT |
| league/commonmark | 2.10.3 | BSD-3-Clause |
| league/config | v1.2.0 | BSD-3-Clause |
| league/flysystem | 3.36.0 | MIT |
| league/flysystem-local | 3.35.3 | MIT |
| league/mime-type-detection | 1.17.0 | MIT |
| league/oauth1-client | v1.12.0 | MIT |
| league/uri | 7.8.1 | MIT |
| league/uri-interfaces | 7.8.1 | MIT |
| monolog/monolog | 3.12.1 | MIT |
| nesbot/carbon | 3.14.2 | MIT |
| nette/schema | v1.3.6 | BSD-3-Clause or GPL-2.0-only or GPL-3.0-only |
| nette/utils | v4.1.5 | BSD-3-Clause or GPL-2.0-only or GPL-3.0-only |
| nikic/php-parser | v5.7.0 | BSD-3-Clause |
| nunomaduro/termwind | v2.4.0 | MIT |
| nyholm/psr7 | 1.8.2 | MIT |
| paragonie/constant_time_encoding | v3.1.3 | MIT |
| phpdocumentor/reflection-common | 2.2.1 | MIT |
| phpdocumentor/reflection-docblock | 6.0.3 | MIT |
| phpdocumentor/type-resolver | 2.1.0 | MIT |
| phpoption/phpoption | 1.10.0 | Apache-2.0 |
| phpseclib/phpseclib | 4.0.1 | MIT |
| phpstan/phpdoc-parser | 2.3.6 | MIT |
| pragmarx/google2fa | v9.0.0 | MIT |
| psr/clock | 1.0.0 | MIT |
| psr/container | 2.0.2 | MIT |
| psr/event-dispatcher | 1.0.0 | MIT |
| psr/http-client | 1.0.3 | MIT |
| psr/http-factory | 1.1.0 | MIT |
| psr/http-message | 2.0 | MIT |
| psr/log | 3.0.2 | MIT |
| psr/simple-cache | 3.0.0 | MIT |
| psy/psysh | v0.12.23 | MIT |
| pusher/pusher-php-server | 7.3.0 | MIT |
| ralouphie/getallheaders | 3.0.3 | MIT |
| ramsey/collection | 2.1.1 | MIT |
| ramsey/uuid | 4.9.4 | MIT |
| ratchet/rfc6455 | v0.4.1 | MIT |
| react/cache | v1.2.0 | MIT |
| react/dns | v1.14.0 | MIT |
| react/event-loop | v1.6.0 | MIT |
| react/promise | v3.3.0 | MIT |
| react/promise-timer | v1.11.0 | MIT |
| react/socket | v1.17.0 | MIT |
| react/stream | v1.4.0 | MIT |
| sentry/sentry | 4.32.0 | MIT |
| sentry/sentry-laravel | 4.28.0 | MIT |
| smalot/pdfparser | v2.12.5 | LGPL-3.0 |
| spomky-labs/cbor-php | 3.4.2 | MIT |
| spomky-labs/pki-framework | 1.6.3 | MIT |
| symfony/clock | v7.4.8 | MIT |
| symfony/console | v7.4.20 | MIT |
| symfony/css-selector | v7.4.18 | MIT |
| symfony/deprecation-contracts | v3.7.1 | MIT |
| symfony/error-handler | v7.4.20 | MIT |
| symfony/event-dispatcher | v7.4.17 | MIT |
| symfony/event-dispatcher-contracts | v3.7.1 | MIT |
| symfony/finder | v7.4.20 | MIT |
| symfony/http-foundation | v7.4.20 | MIT |
| symfony/http-kernel | v7.4.20 | MIT |
| symfony/mailer | v7.4.19 | MIT |
| symfony/mime | v7.4.19 | MIT |
| symfony/options-resolver | v7.4.8 | MIT |
| symfony/polyfill-ctype | v1.37.0 | MIT |
| symfony/polyfill-intl-grapheme | v1.43.0 | MIT |
| symfony/polyfill-intl-idn | v1.43.0 | MIT |
| symfony/polyfill-intl-normalizer | v1.43.0 | MIT |
| symfony/polyfill-mbstring | v1.43.0 | MIT |
| symfony/polyfill-php80 | v1.43.0 | MIT |
| symfony/polyfill-php81 | v1.38.1 | MIT |
| symfony/polyfill-php82 | v1.43.0 | MIT |
| symfony/polyfill-php83 | v1.43.0 | MIT |
| symfony/polyfill-php84 | v1.43.0 | MIT |
| symfony/polyfill-php85 | v1.43.0 | MIT |
| symfony/polyfill-php86 | v1.43.0 | MIT |
| symfony/polyfill-uuid | v1.43.0 | MIT |
| symfony/process | v7.4.19 | MIT |
| symfony/property-access | v7.4.16 | MIT |
| symfony/property-info | v7.4.20 | MIT |
| symfony/psr-http-message-bridge | v7.4.8 | MIT |
| symfony/routing | v7.4.20 | MIT |
| symfony/serializer | v7.4.20 | MIT |
| symfony/service-contracts | v3.7.3 | MIT |
| symfony/string | v7.4.19 | MIT |
| symfony/translation | v7.4.17 | MIT |
| symfony/translation-contracts | v3.7.1 | MIT |
| symfony/type-info | v7.4.20 | MIT |
| symfony/uid | v7.4.20 | MIT |
| symfony/var-dumper | v7.4.18 | MIT |
| tijsverkoyen/css-to-inline-styles | v2.4.0 | BSD-3-Clause |
| vlucas/phpdotenv | v5.7.0 | BSD-3-Clause |
| voku/portable-ascii | 2.1.1 | MIT |
| web-auth/cose-lib | 4.8.2 | MIT |
| web-auth/webauthn-lib | 5.3.9 | MIT |
| webmozart/assert | 2.4.1 | MIT |

## JavaScript libraries (265)

| Library | Version | Licence |
| :--- | :--- | :--- |
| @babel/code-frame | 7.29.7 | MIT |
| @babel/compat-data | 7.29.7 | MIT |
| @babel/core | 7.29.7 | MIT |
| @babel/generator | 7.29.7 | MIT |
| @babel/helper-compilation-targets | 7.29.7 | MIT |
| @babel/helper-globals | 7.29.7 | MIT |
| @babel/helper-module-imports | 7.29.7 | MIT |
| @babel/helper-module-transforms | 7.29.7 | MIT |
| @babel/helper-plugin-utils | 7.29.7 | MIT |
| @babel/helper-string-parser | 7.29.7 | MIT |
| @babel/helper-validator-identifier | 7.29.7 | MIT |
| @babel/helper-validator-option | 7.29.7 | MIT |
| @babel/helpers | 7.29.7 | MIT |
| @babel/parser | 7.29.7 | MIT |
| @babel/plugin-transform-react-jsx-self | 7.29.7 | MIT |
| @babel/plugin-transform-react-jsx-source | 7.29.7 | MIT |
| @babel/template | 7.29.7 | MIT |
| @babel/traverse | 7.29.7 | MIT |
| @babel/types | 7.29.7 | MIT |
| @emnapi/core | 1.11.3 | MIT |
| @emnapi/core | 1.10.0 | MIT |
| @emnapi/runtime | 1.10.0 | MIT |
| @emnapi/runtime | 1.11.3 | MIT |
| @emnapi/wasi-threads | 1.2.3 | MIT |
| @emnapi/wasi-threads | 1.2.1 | MIT |
| @floating-ui/core | 1.7.5 | MIT |
| @floating-ui/dom | 1.7.6 | MIT |
| @floating-ui/react | 0.26.28 | MIT |
| @floating-ui/react-dom | 2.1.8 | MIT |
| @floating-ui/utils | 0.2.11 | MIT |
| @headlessui/react | 2.2.10 | MIT |
| @inertiajs/core | 3.2.0 | MIT |
| @inertiajs/react | 3.2.0 | MIT |
| @inertiajs/vite | 3.2.0 | MIT |
| @internationalized/date | 3.12.1 | Apache-2.0 |
| @internationalized/number | 3.6.6 | Apache-2.0 |
| @internationalized/string | 3.2.8 | Apache-2.0 |
| @jridgewell/gen-mapping | 0.3.13 | MIT |
| @jridgewell/remapping | 2.3.5 | MIT |
| @jridgewell/resolve-uri | 3.1.2 | MIT |
| @jridgewell/sourcemap-codec | 1.5.5 | MIT |
| @jridgewell/trace-mapping | 0.3.31 | MIT |
| @laravel/passkeys | 0.2.0 | MIT |
| @napi-rs/wasm-runtime | 1.1.4 | MIT |
| @oxc-project/types | 0.132.0 | MIT |
| @radix-ui/number | 1.1.1 | MIT |
| @radix-ui/primitive | 1.1.3 | MIT |
| @radix-ui/react-arrow | 1.1.7 | MIT |
| @radix-ui/react-avatar | 1.1.11 | MIT |
| @radix-ui/react-checkbox | 1.3.3 | MIT |
| @radix-ui/react-collapsible | 1.1.12 | MIT |
| @radix-ui/react-collection | 1.1.7 | MIT |
| @radix-ui/react-compose-refs | 1.1.2 | MIT |
| @radix-ui/react-context | 1.1.3 | MIT |
| @radix-ui/react-context | 1.1.2 | MIT |
| @radix-ui/react-dialog | 1.1.15 | MIT |
| @radix-ui/react-direction | 1.1.1 | MIT |
| @radix-ui/react-dismissable-layer | 1.1.11 | MIT |
| @radix-ui/react-dropdown-menu | 2.1.16 | MIT |
| @radix-ui/react-focus-guards | 1.1.3 | MIT |
| @radix-ui/react-focus-scope | 1.1.7 | MIT |
| @radix-ui/react-id | 1.1.1 | MIT |
| @radix-ui/react-label | 2.1.8 | MIT |
| @radix-ui/react-menu | 2.1.16 | MIT |
| @radix-ui/react-navigation-menu | 1.2.14 | MIT |
| @radix-ui/react-popper | 1.2.8 | MIT |
| @radix-ui/react-portal | 1.1.9 | MIT |
| @radix-ui/react-presence | 1.1.5 | MIT |
| @radix-ui/react-primitive | 2.1.3 | MIT |
| @radix-ui/react-primitive | 2.1.4 | MIT |
| @radix-ui/react-roving-focus | 1.1.11 | MIT |
| @radix-ui/react-select | 2.2.6 | MIT |
| @radix-ui/react-separator | 1.1.8 | MIT |
| @radix-ui/react-slot | 1.2.4 | MIT |
| @radix-ui/react-slot | 1.2.3 | MIT |
| @radix-ui/react-toggle | 1.1.10 | MIT |
| @radix-ui/react-toggle-group | 1.1.11 | MIT |
| @radix-ui/react-tooltip | 1.2.8 | MIT |
| @radix-ui/react-use-callback-ref | 1.1.1 | MIT |
| @radix-ui/react-use-controllable-state | 1.2.2 | MIT |
| @radix-ui/react-use-effect-event | 0.0.2 | MIT |
| @radix-ui/react-use-escape-keydown | 1.1.1 | MIT |
| @radix-ui/react-use-is-hydrated | 0.1.0 | MIT |
| @radix-ui/react-use-layout-effect | 1.1.1 | MIT |
| @radix-ui/react-use-previous | 1.1.1 | MIT |
| @radix-ui/react-use-rect | 1.1.1 | MIT |
| @radix-ui/react-use-size | 1.1.1 | MIT |
| @radix-ui/react-visually-hidden | 1.2.3 | MIT |
| @radix-ui/rect | 1.1.1 | MIT |
| @react-aria/focus | 3.22.0 | Apache-2.0 |
| @react-aria/interactions | 3.28.0 | Apache-2.0 |
| @react-types/shared | 3.34.0 | Apache-2.0 |
| @rolldown/binding-android-arm64 | 1.0.2 | MIT |
| @rolldown/binding-darwin-arm64 | 1.0.2 | MIT |
| @rolldown/binding-darwin-x64 | 1.0.2 | MIT |
| @rolldown/binding-freebsd-x64 | 1.0.2 | MIT |
| @rolldown/binding-linux-arm-gnueabihf | 1.0.2 | MIT |
| @rolldown/binding-linux-arm64-gnu | 1.0.2 | MIT |
| @rolldown/binding-linux-arm64-musl | 1.0.2 | MIT |
| @rolldown/binding-linux-ppc64-gnu | 1.0.2 | MIT |
| @rolldown/binding-linux-s390x-gnu | 1.0.2 | MIT |
| @rolldown/binding-linux-x64-gnu | 1.0.2 | MIT |
| @rolldown/binding-linux-x64-musl | 1.2.7 | MIT |
| @rolldown/binding-linux-x64-musl | 1.0.2 | MIT |
| @rolldown/binding-openharmony-arm64 | 1.0.2 | MIT |
| @rolldown/binding-wasm32-wasi | 1.0.2 | MIT |
| @rolldown/binding-win32-arm64-msvc | 1.0.2 | MIT |
| @rolldown/binding-win32-x64-msvc | 1.0.2 | MIT |
| @rolldown/binding-win32-x64-msvc | 1.2.7 | MIT |
| @rolldown/pluginutils | 1.0.0-rc.3 | MIT |
| @rolldown/pluginutils | 1.0.1 | MIT |
| @rollup/rollup-linux-x64-gnu | 4.9.5 | MIT |
| @rollup/rollup-win32-x64-msvc | 4.9.5 | MIT |
| @simplewebauthn/browser | 13.3.0 | MIT |
| @swc/helpers | 0.5.22 | Apache-2.0 |
| @tailwindcss/node | 4.3.0 | MIT |
| @tailwindcss/oxide | 4.3.0 | MIT |
| @tailwindcss/oxide-android-arm64 | 4.3.0 | MIT |
| @tailwindcss/oxide-darwin-arm64 | 4.3.0 | MIT |
| @tailwindcss/oxide-darwin-x64 | 4.3.0 | MIT |
| @tailwindcss/oxide-freebsd-x64 | 4.3.0 | MIT |
| @tailwindcss/oxide-linux-arm-gnueabihf | 4.3.0 | MIT |
| @tailwindcss/oxide-linux-arm64-gnu | 4.3.0 | MIT |
| @tailwindcss/oxide-linux-arm64-musl | 4.3.0 | MIT |
| @tailwindcss/oxide-linux-x64-gnu | 4.3.0 | MIT |
| @tailwindcss/oxide-linux-x64-musl | 4.3.0 | MIT |
| @tailwindcss/oxide-wasm32-wasi | 4.3.0 | MIT |
| @tailwindcss/oxide-win32-arm64-msvc | 4.3.0 | MIT |
| @tailwindcss/oxide-win32-x64-msvc | 4.3.0 | MIT |
| @tailwindcss/vite | 4.3.0 | MIT |
| @tanstack/react-virtual | 3.13.26 | MIT |
| @tanstack/virtual-core | 3.16.0 | MIT |
| @tybys/wasm-util | 0.10.2 | MIT |
| @types/babel__core | 7.20.5 | MIT |
| @types/babel__generator | 7.27.0 | MIT |
| @types/babel__template | 7.4.4 | MIT |
| @types/babel__traverse | 7.28.0 | MIT |
| @types/d3-color | 3.1.3 | MIT |
| @types/d3-drag | 3.0.7 | MIT |
| @types/d3-interpolate | 3.0.4 | MIT |
| @types/d3-selection | 3.0.11 | MIT |
| @types/d3-transition | 3.0.9 | MIT |
| @types/d3-zoom | 3.0.8 | MIT |
| @types/node | 22.19.19 | MIT |
| @types/react | 19.2.15 | MIT |
| @types/react-dom | 19.2.3 | MIT |
| @vitejs/plugin-react | 5.2.0 | MIT |
| @xyflow/react | 12.10.2 | MIT |
| @xyflow/system | 0.0.76 | MIT |
| ansi-regex | 5.0.1 | MIT |
| ansi-styles | 4.3.0 | MIT |
| aria-hidden | 1.2.6 | MIT |
| baseline-browser-mapping | 2.10.32 | Apache-2.0 |
| browserslist | 4.28.2 | MIT |
| caniuse-lite | 1.0.30001793 | CC-BY-4.0 |
| chalk | 4.1.2 | MIT |
| class-variance-authority | 0.7.1 | Apache-2.0 |
| classcat | 5.0.5 | MIT |
| cliui | 8.0.1 | ISC |
| clsx | 2.1.1 | MIT |
| color-convert | 2.0.1 | MIT |
| color-name | 1.1.4 | MIT |
| concurrently | 9.2.1 | MIT |
| convert-source-map | 2.0.0 | MIT |
| csstype | 3.2.3 | MIT |
| d3-color | 3.1.0 | ISC |
| d3-dispatch | 3.0.1 | ISC |
| d3-drag | 3.0.0 | ISC |
| d3-ease | 3.0.1 | BSD-3-Clause |
| d3-interpolate | 3.0.1 | ISC |
| d3-selection | 3.0.0 | ISC |
| d3-timer | 3.0.1 | ISC |
| d3-transition | 3.0.1 | ISC |
| d3-zoom | 3.0.0 | ISC |
| debug | 4.4.3 | MIT |
| detect-libc | 2.1.2 | Apache-2.0 |
| detect-node-es | 1.1.0 | MIT |
| electron-to-chromium | 1.5.361 | ISC |
| emoji-regex | 8.0.0 | MIT |
| enhanced-resolve | 5.22.0 | MIT |
| es-toolkit | 1.47.0 | MIT |
| escalade | 3.2.0 | MIT |
| fdir | 6.5.0 | MIT |
| fsevents | 2.3.3 | MIT |
| gensync | 1.0.0-beta.2 | MIT |
| get-caller-file | 2.0.5 | ISC |
| get-nonce | 1.0.1 | MIT |
| globals | 15.15.0 | MIT |
| graceful-fs | 4.2.11 | ISC |
| has-flag | 4.0.0 | MIT |
| input-otp | 1.4.2 | MIT |
| is-fullwidth-code-point | 3.0.0 | MIT |
| jiti | 2.7.0 | MIT |
| js-tokens | 4.0.0 | MIT |
| jsesc | 3.1.0 | MIT |
| json5 | 2.2.3 | MIT |
| laravel-echo | 2.5.0 | MIT |
| laravel-precognition | 2.0.0 | MIT |
| laravel-vite-plugin | 3.1.0 | MIT |
| lightningcss | 1.32.0 | MPL-2.0 |
| lightningcss-android-arm64 | 1.32.0 | MPL-2.0 |
| lightningcss-darwin-arm64 | 1.32.0 | MPL-2.0 |
| lightningcss-darwin-x64 | 1.32.0 | MPL-2.0 |
| lightningcss-freebsd-x64 | 1.32.0 | MPL-2.0 |
| lightningcss-linux-arm-gnueabihf | 1.32.0 | MPL-2.0 |
| lightningcss-linux-arm64-gnu | 1.32.0 | MPL-2.0 |
| lightningcss-linux-arm64-musl | 1.32.0 | MPL-2.0 |
| lightningcss-linux-x64-gnu | 1.32.0 | MPL-2.0 |
| lightningcss-linux-x64-musl | 1.32.0 | MPL-2.0 |
| lightningcss-win32-arm64-msvc | 1.32.0 | MPL-2.0 |
| lightningcss-win32-x64-msvc | 1.32.0 | MPL-2.0 |
| lru-cache | 5.1.1 | ISC |
| lucide-react | 0.475.0 | ISC |
| magic-string | 0.30.21 | MIT |
| ms | 2.1.3 | MIT |
| nanoid | 3.3.12 | MIT |
| node-releases | 2.0.46 | MIT |
| picocolors | 1.1.1 | ISC |
| picomatch | 4.0.4 | MIT |
| picomatch | 2.3.2 | MIT |
| postcss | 8.5.15 | MIT |
| pusher-js | 8.6.0 | MIT |
| react | 19.2.6 | MIT |
| react-aria | 3.48.0 | Apache-2.0 |
| react-dom | 19.2.6 | MIT |
| react-refresh | 0.18.0 | MIT |
| react-remove-scroll | 2.7.2 | MIT |
| react-remove-scroll-bar | 2.3.8 | MIT |
| react-stately | 3.46.0 | Apache-2.0 |
| react-style-singleton | 2.2.3 | MIT |
| require-directory | 2.1.1 | MIT |
| rolldown | 1.0.2 | MIT |
| rxjs | 7.8.2 | Apache-2.0 |
| scheduler | 0.27.0 | MIT |
| semver | 6.3.1 | ISC |
| shell-quote | 1.8.3 | MIT |
| sonner | 2.0.7 | MIT |
| source-map-js | 1.2.1 | BSD-3-Clause |
| string-width | 4.2.3 | MIT |
| strip-ansi | 6.0.1 | MIT |
| supports-color | 7.2.0 | MIT |
| supports-color | 8.1.1 | MIT |
| tabbable | 6.4.0 | MIT |
| tailwind-merge | 3.6.0 | MIT |
| tailwindcss | 4.3.0 | MIT |
| tapable | 2.3.3 | MIT |
| tinyglobby | 0.2.16 | MIT |
| tree-kill | 1.2.2 | MIT |
| tslib | 2.8.1 | 0BSD |
| tw-animate-css | 1.4.0 | MIT |
| tweetnacl | 1.0.3 | Unlicense |
| typescript | 5.9.3 | Apache-2.0 |
| undici-types | 6.21.0 | MIT |
| update-browserslist-db | 1.2.3 | MIT |
| use-callback-ref | 1.3.3 | MIT |
| use-sidecar | 1.1.3 | MIT |
| use-sync-external-store | 1.6.0 | MIT |
| vite | 8.0.14 | MIT |
| vite-plugin-full-reload | 1.2.0 | MIT |
| wrap-ansi | 7.0.0 | MIT |
| y18n | 5.0.8 | ISC |
| yallist | 3.1.1 | ISC |
| yargs | 17.7.2 | MIT |
| yargs-parser | 21.1.1 | ISC |
| zustand | 4.5.7 | MIT |

## Python libraries (99)

| Library | Version | Licence |
| :--- | :--- | :--- |
| annotated-doc | 0.0.5 | MIT |
| annotated-types | 0.8.0 | MIT |
| anyio | 4.15.1 | MIT |
| asyncpg | 0.31.0 | Apache-2.0 |
| attrs | 26.1.0 | MIT |
| bcrypt | 5.0.0 | Apache-2.0 |
| certifi | 2026.7.22 | MPL-2.0 |
| cffi | 2.1.1 | MIT-0 |
| charset-normalizer | 3.5.2 | MIT |
| click | 8.5.0 | BSD-3-Clause |
| cryptography | 50.0.2 | Apache-2.0 OR BSD-3-Clause |
| defusedxml | 0.7.1 | PSF-2.0 |
| distro | 1.9.0 | Apache-2.0 |
| fastapi | 0.142.2 | MIT |
| fastembed | 0.10.0 | Apache-2.0 |
| filelock | 4.7.0 | MIT |
| flatbuffers | 26.12.11 | Apache-2.0 |
| fsspec | 2026.9.0 | BSD-3-Clause |
| google-auth | 2.59.1 | Apache-2.0 |
| greenlet | 3.5.6 | MIT AND PSF-2.0 |
| groq | 1.7.0 | Apache-2.0 |
| h11 | 0.16.0 | MIT |
| hf-xet | 1.8.2 | Apache-2.0 |
| httpcore | 1.0.9 | BSD-3-Clause |
| httpcore2 | 2.13.1 | BSD-3-Clause |
| httptools | 0.8.0 | MIT |
| httpx | 0.28.1 | BSD |
| httpx2 | 2.13.1 | BSD-3-Clause |
| huggingface-hub | 2.8.0 | Apache-2.0 |
| idna | 3.20 | BSD-3-Clause |
| iniconfig | 2.3.0 | MIT |
| jiter | 0.17.0 | MIT |
| jsonpatch | 1.33 | BSD |
| jsonpointer | 3.1.1 | BSD |
| jsonschema | 4.26.0 | MIT |
| jsonschema-specifications | 2025.9.1 | MIT |
| langchain | 1.4.3 | MIT |
| langchain-core | 1.6.6 | MIT |
| langchain-protocol | 0.0.19 | MIT |
| langchain-text-splitters | 1.1.3 | MIT |
| langgraph | 1.2.12 | MIT |
| langgraph-checkpoint | 4.2.0 | MIT |
| langgraph-prebuilt | 1.1.0 | MIT |
| langgraph-sdk | 0.4.5 | MIT |
| langsmith | 0.14.4 | MIT |
| loguru | 0.8.0 | MIT |
| lxml | 6.1.3 | BSD-3-Clause |
| mmh3 | 5.3.2 | MIT |
| numpy | 2.4.6 | BSD-3-Clause AND 0BSD AND MIT AND Zlib AND CC0-1.0 |
| onnxruntime | 1.32.0 | MIT |
| openai | 3.24.0 | Apache-2.0 |
| opentelemetry-api | 1.45.0 | Apache-2.0 |
| orjson | 3.12.0 | MPL-2.0 AND (Apache-2.0 OR MIT) |
| ormsgpack | 1.12.2 | Apache-2.0 OR MIT |
| packaging | 26.4 | Apache-2.0 OR BSD-2-Clause |
| pgvector | 0.5.0 | MIT |
| pillow | 13.0.0 | MIT-CMU |
| pluggy | 1.6.0 | MIT |
| protobuf | 7.37.1 | BSD-3-Clause |
| psycopg2-binary | 2.9.13 | LGPL-3.0 with exceptions |
| py-rust-stemmers | 0.1.8 | MIT |
| pyasn1 | 0.6.4 | BSD-2-Clause |
| pyasn1-modules | 0.4.2 | BSD |
| pycparser | 3.0 | BSD-3-Clause |
| pydantic | 2.13.5 | MIT |
| pydantic-core | 2.46.5 | MIT |
| pydantic-settings | 2.15.0 | MIT |
| pygments | 2.21.0 | BSD-2-Clause |
| pypdf | 6.19.0 | BSD-3-Clause |
| pytest | 9.1.1 | MIT |
| pytest-asyncio | 1.4.0 | Apache-2.0 |
| python-docx | 1.2.0 | MIT |
| python-dotenv | 1.2.4 | BSD-3-Clause |
| python-multipart | 0.0.32 | Apache-2.0 |
| pyyaml | 6.0.3 | MIT |
| redis | 8.1.0 | MIT |
| referencing | 0.37.0 | MIT |
| requests | 2.34.2 | Apache-2.0 |
| requests-toolbelt | 1.0.0 | Apache-2.0 |
| rpds-py | 2026.9.1 | MIT |
| sentry-sdk | 2.71.0 | MIT |
| sniffio | 1.3.1 | MIT or Apache-2.0 |
| sqlalchemy | 2.1.3 | MIT |
| starlette | 1.7.0 | BSD-3-Clause |
| tenacity | 9.1.4 | Apache-2.0 |
| tokenizers | 0.23.3 | Apache-2.0 |
| tqdm | 4.70.2 | MPL-2.0 AND MIT |
| truststore | 0.10.4 | MIT |
| typing-extensions | 4.16.0 | PSF-2.0 |
| typing-inspection | 0.4.4 | MIT |
| urllib3 | 2.8.0 | MIT |
| uuid-utils | 0.17.1 | BSD-3-Clause |
| uvicorn | 0.54.0 | BSD-3-Clause |
| uvloop | 0.23.0 | Apache-2.0 or MIT |
| watchfiles | 1.3.0 | MIT |
| webrtcvad-wheels | 2.0.14 | MIT |
| websockets | 16.1.1 | BSD-3-Clause |
| xxhash | 4.0.1 | BSD-2-Clause |
| zstandard | 0.25.0 | BSD-3-Clause |

## Updating this file

After changing dependencies: `composer licenses --no-dev` and `npx license-checker --production` in `apps/core`, and `pip-licenses` in `apps/agent`. Only packages that the running platform uses are listed, not test tools.
